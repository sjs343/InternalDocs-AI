from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_owned_document, get_owned_knowledge_base
from app.db.models import Document, DocumentVersion, DocumentStatus, KnowledgeBase
from app.db.session import get_db
from app.services.ingestion import ingest_document_version
from app.services.loaders import SUPPORTED_EXTENSIONS, extension_of

router = APIRouter(tags=["documents"])


def _validate_extension(filename: str | None) -> str:
    ext = extension_of(filename or "")
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
        )
    return ext


@router.post("/knowledge-bases/{kb_id}/documents/upload", status_code=202)
async def upload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    kb: KnowledgeBase = Depends(get_owned_knowledge_base),
    db: Session = Depends(get_db),
):
    """Returns immediately with status="processing" — actual parsing/chunking/
    embedding happens in a background task so the client isn't blocked on a
    potentially slow operation for large files."""
    ext = _validate_extension(file.filename)
    raw_bytes = await file.read()

    document = Document(
        knowledge_base_id=kb.id,
        filename=file.filename,
        format=ext.lstrip("."),
        status=DocumentStatus.processing.value,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    background_tasks.add_task(ingest_document_version, document.id, document.filename, raw_bytes)

    return {"document_id": document.id, "filename": document.filename, "status": document.status}


@router.post("/documents/{document_id}/reupload", status_code=202)
async def reupload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
):
    """Re-indexes a document as a new version (e.g. "Leave Policy v2"). The
    previous version's chunks stop being retrieved as soon as ingestion
    succeeds, but are kept (soft-deactivated) rather than deleted."""
    ext = _validate_extension(file.filename)
    raw_bytes = await file.read()

    document.status = DocumentStatus.processing.value
    document.status_message = None
    document.filename = file.filename
    document.format = ext.lstrip(".")
    db.commit()

    background_tasks.add_task(ingest_document_version, document.id, document.filename, raw_bytes)

    return {"document_id": document.id, "filename": document.filename, "status": document.status}


@router.get("/knowledge-bases/{kb_id}/documents")
def list_documents(kb: KnowledgeBase = Depends(get_owned_knowledge_base), db: Session = Depends(get_db)):
    documents = (
        db.execute(
            select(Document)
            .where(Document.knowledge_base_id == kb.id)
            .options(selectinload(Document.versions).selectinload(DocumentVersion.chunks))
            .order_by(Document.created_at.desc())
        )
        .scalars()
        .all()
    )

    result = []
    for doc in documents:
        active_version = doc.active_version
        result.append(
            {
                "document_id": doc.id,
                "filename": doc.filename,
                "format": doc.format,
                "status": doc.status,
                "status_message": doc.status_message,
                "version_number": active_version.version_number if active_version else None,
                "chunk_count": len(active_version.chunks) if active_version else 0,
                "created_at": doc.created_at,
            }
        )
    return result


@router.get("/documents/{document_id}")
def get_document(document: Document = Depends(get_owned_document)):
    active_version = document.active_version
    return {
        "document_id": document.id,
        "filename": document.filename,
        "format": document.format,
        "status": document.status,
        "status_message": document.status_message,
        "version_number": active_version.version_number if active_version else None,
        "chunk_count": len(active_version.chunks) if active_version else 0,
        "created_at": document.created_at,
    }


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    db.delete(document)
    db.commit()
