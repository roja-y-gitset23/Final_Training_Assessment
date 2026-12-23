import json
from pathlib import Path

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from app.core.config import settings

PROMPT = Path("config/prompts/rag_v1.txt")


class RagAnswer(BaseModel):
    answer: str
    sources: list[int]
    found: bool


def client() -> OpenAI:
    return OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)


def ask_json(system: str, user: str, schema: type[BaseModel], retries: int = 3):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for _ in range(retries):
        reply = client().chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            response_format={"type": "json_object"},
        )
        content = reply.choices[0].message.content or ""
        try:
            return schema.model_validate_json(content)
        except ValidationError as error:
            messages += [
                {"role": "assistant", "content": content},
                {"role": "user", "content": f"Fix this JSON error: {error}"},
            ]
    raise RuntimeError("The model did not return valid JSON")


def generate(question: str, chunks: list[dict]) -> RagAnswer:
    context = [{"id": c["id"], "text": c["content"]} for c in chunks]
    user = json.dumps({"CONTEXT": context, "QUESTION": question})
    result = ask_json(PROMPT.read_text(), user, RagAnswer)
    valid = {c["id"] for c in chunks}
    result.sources = [i for i in result.sources if i in valid]
    return result