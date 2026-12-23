import re
from functools import lru_cache

from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi
from sqlalchemy import text

from app.core.config import settings

COLLECTION = "chunks"
VARIANTS = ("vector", "hybrid", "hybrid_rerank")


@lru_cache
def embedder():
    return TextEmbedding("BAAI/bge-small-en-v1.5")


@lru_cache
def reranker():
    return TextCrossEncoder("Xenova/ms-marco-MiniLM-L-6-v2")


def embed(texts: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in embedder().embed(texts)]


async def load_chunks(conn, role: str) -> list[dict]:
    """RLS limits rows to the tenant; this query limits them by role."""
    rows = await conn.execute(
        text(
            "SELECT c.id, c.content, c.location, d.filename FROM chunks c "
            "JOIN documents d ON d.id = c.document_id WHERE d.status = 'done' "
            "AND (d.allowed_role IN ('all', :role) OR :role = 'admin')"
        ),
        {"role": role},
    )
    return [dict(row) for row in rows.mappings()]


def index_missing(client, chunks, tenant_id):
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
        )
    ids = [c["id"] for c in chunks]
    have = {p.id for p in client.retrieve(COLLECTION, ids, with_payload=False)}
    new = [c for c in chunks if c["id"] not in have]
    if new:
        vectors = embed([c["content"] for c in new])
        client.upsert(
            COLLECTION,
            [
                models.PointStruct(id=c["id"], vector=v, payload={"tenant_id": tenant_id})
                for c, v in zip(new, vectors)
            ],
        )


def tokens(value: str) -> list[str]:
    return re.findall(r"\w+", value.lower())


def retrieve(chunks, tenant_id: int, question: str, variant: str, k: int = 3) -> list[dict]:
    if not chunks:
        return []
    client = QdrantClient(url=settings.qdrant_url)
    index_missing(client, chunks, tenant_id)
    by_id = {c["id"]: c for c in chunks}
    allowed = models.Filter(
        must=[
            models.HasIdCondition(has_id=list(by_id)),
            models.FieldCondition(key="tenant_id", match=models.MatchValue(value=tenant_id)),
        ]
    )
    found = client.query_points(
        COLLECTION, query=embed([question])[0], query_filter=allowed, limit=20
    )
    vector_ids = [p.id for p in found.points]
    if variant == "vector":
        return [by_id[i] for i in vector_ids[:k]]

    words = set(tokens(question))
    scores = BM25Okapi([tokens(c["content"]) or [""] for c in chunks]).get_scores(tokens(question))
    ranked = sorted(zip(scores, chunks), key=lambda x: x[0], reverse=True)
    keyword_ids = [c["id"] for _, c in ranked if words & set(tokens(c["content"]))][:20]

    fused: dict[int, float] = {}
    for ids in (vector_ids, keyword_ids):  # reciprocal rank fusion
        for rank, i in enumerate(ids):
            fused[i] = fused.get(i, 0) + 1 / (60 + rank)
    best = [by_id[i] for i in sorted(fused, key=fused.get, reverse=True)][:20]
    if variant == "hybrid":
        return best[:k]

    scores = list(reranker().rerank(question, [c["content"] for c in best]))
    order = sorted(range(len(best)), key=lambda i: scores[i], reverse=True)
    return [best[i] for i in order[:k]]