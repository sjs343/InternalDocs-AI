from app.core.config import settings
from app.db.models import Chunk, Document, DocumentStatus, DocumentVersion
from app.db.session import SessionLocal
from app.services.chunking import chunk_text
from app.services.embeddings import embed_texts
from app.services.loaders import load_document


def ingest_document_version(document_id: int, filename: str, raw_bytes: bytes) -> None:
    """Runs as a FastAPI BackgroundTask, after the upload response has already
    been sent — hence its own DB session rather than the request's.

    On success: creates a new active DocumentVersion + Chunks, and deactivates
    whatever version was previously active (soft-deactivate, not delete, so
    past chat answers stay auditable against the version they actually saw).
    On failure: marks the Document "failed" with a reason, leaving any
    previously active version untouched and still queryable.
    """
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document is None:
            return

        try:
            blocks = load_document(filename, raw_bytes)
            if not blocks:
                raise ValueError("No extractable text found in this file.")

            chunk_texts: list[str] = []
            chunk_meta: list[tuple[str | None, int]] = []
            for location, block_text in blocks:
                pieces = chunk_text(block_text, settings.chunk_size_words, settings.chunk_overlap_words)
                for chunk_index, piece in enumerate(pieces):
                    chunk_texts.append(piece)
                    chunk_meta.append((location, chunk_index))

            embeddings = embed_texts(chunk_texts)

            previously_active = [v for v in document.versions if v.is_active]
            next_version_number = max((v.version_number for v in document.versions), default=0) + 1

            new_version = DocumentVersion(
                document_id=document.id,
                version_number=next_version_number,
                is_active=True,
                raw_file=raw_bytes,
            )
            db.add(new_version)
            db.flush()  # assign new_version.id for the chunks below

            for (location, chunk_index), text, embedding in zip(chunk_meta, chunk_texts, embeddings):
                db.add(
                    Chunk(
                        document_version_id=new_version.id,
                        knowledge_base_id=document.knowledge_base_id,
                        location=location,
                        chunk_index=chunk_index,
                        content=text,
                        embedding=embedding,
                        is_active=True,
                    )
                )

            for old_version in previously_active:
                old_version.is_active = False
                for chunk in old_version.chunks:
                    chunk.is_active = False

            document.status = DocumentStatus.ready.value
            document.status_message = None
            db.commit()

        except Exception as exc:
            db.rollback()
            document = db.get(Document, document_id)
            if document is not None:
                document.status = DocumentStatus.failed.value
                document.status_message = str(exc)[:500]
                db.commit()
    finally:
        db.close()
