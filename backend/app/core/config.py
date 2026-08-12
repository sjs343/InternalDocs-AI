from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central app configuration, loaded from environment variables / .env file.

    Using pydantic-settings instead of raw os.environ gives us validation
    and type coercion for free, and a single place to see every config value
    the app depends on.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://raguser:ragpassword@localhost:5432/ragdb"

    # LLM (Groq free-tier hosted inference — see https://console.groq.com/docs/models
    # for the current list of available models; free-tier model names change over time)
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"

    # Local, offline embedding model (sentence-transformers). 384-dim output —
    # must match EMBEDDING_DIM in app/db/models.py if you ever change this.
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    # Chunking (word-based approximation of ~500 tokens with ~50 token overlap)
    chunk_size_words: int = 350
    chunk_overlap_words: int = 50

    # Retrieval
    top_k: int = 4

    # Comma-separated list of allowed frontend origins for CORS.
    cors_origins: str = "http://localhost:5173"

    # Auth. The default secret is fine for local dev only — set a real
    # random value (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`)
    # via JWT_SECRET_KEY before deploying, or every token becomes forgeable.
    jwt_secret_key: str = "dev-insecure-secret-change-before-deploying"
    access_token_expire_hours: int = 24 * 7


settings = Settings()
