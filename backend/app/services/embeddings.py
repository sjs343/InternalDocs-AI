from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Loaded once per process and cached — reloading a transformer model per
    request would dominate request latency.

    low_cpu_mem_usage=False forces the underlying transformers model to fully
    materialize its weights immediately instead of the newer default
    lazy "meta tensor" init path, which doesn't reliably survive being first
    triggered from a background-task worker thread rather than the main
    thread (surfaces as "Cannot copy out of meta tensor; no data!").
    """
    return SentenceTransformer(
        settings.embedding_model, device="cpu", model_kwargs={"low_cpu_mem_usage": False}
    )


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_embedding_model()
    # normalize_embeddings=True makes cosine similarity and dot-product
    # equivalent, and is the convention bge-* models are tuned for.
    embeddings = model.encode(texts, normalize_embeddings=True)
    return embeddings.tolist()


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
