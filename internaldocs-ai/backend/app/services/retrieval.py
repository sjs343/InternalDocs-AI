from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, DocumentVersion

# How many candidates each individual search (vector, full-text) contributes
# before fusion — deliberately wider than the final top_k so a chunk that
# ranks decently on *either* signal has a chance to surface.
CANDIDATE_POOL_SIZE = 20

# Standard constant for Reciprocal Rank Fusion; 60 is the value used in the
# original RRF paper and most hybrid-search implementations that cite it.
RRF_K = 60


def hybrid_search(
    db: Session, kb_id: int, query_text: str, query_embedding: list[float], top_k: int
) -> list[tuple[Chunk, Document]]:
    """Combines pgvector cosine similarity with Postgres full-text search via
    Reciprocal Rank Fusion: each chunk's score is 1/(k+rank) summed across
    whichever candidate list(s) it appears in.

    Why RRF instead of averaging raw scores: cosine distance and ts_rank live
    on completely different, incomparable scales, so there's no principled
    way to weight-and-add them directly. RRF sidesteps that by only using
    each list's *rank position*, not its raw score — a chunk ranked #1 in
    either list contributes the same amount regardless of the underlying
    metric's scale.

    A pure keyword match ("leave policy") and a pure semantic match ("time
    off rules") can both surface a relevant chunk that the other search
    alone would rank low or miss entirely — that's the point of doing both.
    """
    vector_candidate_ids = (
        db.execute(
            select(Chunk.id)
            .where(Chunk.knowledge_base_id == kb_id, Chunk.is_active.is_(True))
            .order_by(Chunk.embedding.cosine_distance(query_embedding))
            .limit(CANDIDATE_POOL_SIZE)
        )
        .scalars()
        .all()
    )

    tsquery = func.websearch_to_tsquery("english", query_text)
    text_candidate_ids = (
        db.execute(
            select(Chunk.id)
            .where(
                Chunk.knowledge_base_id == kb_id,
                Chunk.is_active.is_(True),
                Chunk.content_tsv.op("@@")(tsquery),
            )
            .order_by(func.ts_rank(Chunk.content_tsv, tsquery).desc())
            .limit(CANDIDATE_POOL_SIZE)
        )
        .scalars()
        .all()
    )

    scores: dict[int, float] = {}
    for rank, chunk_id in enumerate(vector_candidate_ids):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    for rank, chunk_id in enumerate(text_candidate_ids):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)

    if not scores:
        return []

    top_ids = sorted(scores, key=scores.get, reverse=True)[:top_k]

    rows = db.execute(
        select(Chunk, Document)
        .join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id)
        .join(Document, DocumentVersion.document_id == Document.id)
        .where(Chunk.id.in_(top_ids))
    ).all()

    rows_by_chunk_id = {chunk.id: (chunk, document) for chunk, document in rows}
    return [rows_by_chunk_id[chunk_id] for chunk_id in top_ids if chunk_id in rows_by_chunk_id]
