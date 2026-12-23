import asyncio
import json
from pathlib import Path

from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_openai import ChatOpenAI
from ragas import EvaluationDataset, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)
from ragas.run_config import RunConfig
from sqlalchemy import text

from app.connectors.sync import tenant_db
from app.core.config import settings
from app.db.session import Session
from app.rag import llm, retrieval


async def load():
    async with Session() as s:
        tenant_id = await s.scalar(text("SELECT id FROM tenants WHERE name = 'acme'"))
    async with tenant_db(tenant_id) as conn:
        chunks = await retrieval.load_chunks(conn, "user")
    names = {p.name for p in Path("data/sample_files").iterdir()}
    return tenant_id, [c for c in chunks if c["filename"] in names]


def main():
    tenant_id, chunks = asyncio.run(load())
    golden = [json.loads(line) for line in Path("data/golden.jsonl").read_text().splitlines()]
    judge = LangchainLLMWrapper(
        ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
        )
    )
    embeddings = LangchainEmbeddingsWrapper(FastEmbedEmbeddings())
    metrics = [
        Faithfulness(),
        ResponseRelevancy(strictness=1),
        LLMContextRecall(),
        LLMContextPrecisionWithReference(),
    ]
    report = ["# RAGAS comparison", ""]
    for variant in retrieval.VARIANTS:
        rows = []
        for item in golden:
            top = retrieval.retrieve(chunks, tenant_id, item["question"], variant)
            rows.append(
                {
                    "user_input": item["question"],
                    "retrieved_contexts": [c["content"] for c in top],
                    "response": llm.generate(item["question"], top).answer,
                    "reference": item["reference"],
                }
            )
        result = evaluate(
            EvaluationDataset.from_list(rows),
            metrics=metrics,
            llm=judge,
            embeddings=embeddings,
            run_config=RunConfig(max_workers=1),
        )
        means = result.to_pandas().mean(numeric_only=True)
        report += [f"## {variant}", *[f"- {name}: {value:.3f}" for name, value in means.items()], ""]
        Path("docs/ragas_report.md").write_text("\n".join(report))
        print(report[-6:])


main()