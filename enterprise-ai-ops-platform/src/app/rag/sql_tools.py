import json

from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import settings
from app.rag import llm


class NoArgs(BaseModel):
    pass


class SearchArgs(BaseModel):
    name: str


TOOLS = {
    "count_records_by_source": (
        "Count records for each source system",
        NoArgs,
        "WITH s AS (SELECT split_part(external_id, ':', 1) AS source FROM records) "
        "SELECT source, count(*) AS total FROM s GROUP BY source ORDER BY total DESC",
    ),
    "latest_record_per_source": (
        "Show the newest record of each source",
        NoArgs,
        "SELECT external_id, name FROM (SELECT external_id, name, row_number() OVER "
        "(PARTITION BY split_part(external_id, ':', 1) ORDER BY id DESC) AS n "
        "FROM records) r WHERE n = 1",
    ),
    "search_records": (
        "Find records by part of a name",
        SearchArgs,
        "SELECT external_id, name FROM records WHERE name ILIKE '%' || :name || '%' LIMIT 20",
    ),
}


def choose_tool(question: str) -> tuple[str, dict]:
    specs = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": args.model_json_schema(),
            },
        }
        for name, (description, args, _) in TOOLS.items()
    ]
    reply = llm.client().chat.completions.create(
        model=settings.llm_model,
        messages=[{"role": "user", "content": question}],
        tools=specs,
    )
    calls = reply.choices[0].message.tool_calls
    if not calls:
        raise ValueError("No matching query for this question")
    return calls[0].function.name, json.loads(calls[0].function.arguments or "{}")


async def run_tool(session, name: str, arguments: dict) -> list[dict]:
    if name not in TOOLS:
        raise ValueError("Unknown tool")
    _, args, sql = TOOLS[name]
    params = args.model_validate(arguments).model_dump()
    await session.execute(text("SET TRANSACTION READ ONLY"))
    rows = await session.execute(text(sql), params)
    return [dict(row) for row in rows.mappings()]