from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import auth, conversations, documents, knowledge_bases
from app.core.config import settings
from app.db.session import get_db
from app.services.embeddings import get_embedding_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the embedding model once, on the main thread, at startup — rather
    # than lazily on the first upload's background-task thread. Besides
    # avoiding a thread-boundary loading quirk, it also means the (~130MB)
    # model download/load latency happens once at boot, not on a user request.
    get_embedding_model()
    yield


# Schema is now managed by Alembic migrations (see backend/alembic/), applied
# via "alembic upgrade head" in the container's start command — not by
# create_all() anymore, now that the schema spans multiple related tables
# and will keep evolving.
app = FastAPI(title="InternalDocs AI", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(knowledge_bases.router)
app.include_router(documents.router)
app.include_router(conversations.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    """Verifies the API process is up AND can reach the database.

    A health check that only returns a static "ok" hides real failures
    (e.g. the DB container isn't ready yet) behind a green status.
    """
    db.execute(text("SELECT 1"))
    return {"status": "ok", "environment": settings.app_env, "database": "connected"}
