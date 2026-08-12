import uuid

from sqlalchemy.orm import sessionmaker

import app.services.ingestion as ingestion_module
from app.db.models import Document, DocumentStatus, KnowledgeBase, User


def _make_owner(real_session) -> User:
    # real_session commits for real (see conftest.py), persisting across the
    # whole pytest run — a unique email per call avoids a UNIQUE constraint
    # collision between this test and other tests using the same fixture.
    user = User(email=f"owner-{uuid.uuid4()}@example.com", hashed_password="not-a-real-hash")
    real_session.add(user)
    real_session.commit()
    return user


def test_reingesting_deactivates_the_previous_version(real_session, monkeypatch):
    # ingest_document_version normally opens its own SessionLocal() (it runs
    # as a background task, outside any request's session). Point it at a
    # sessionmaker bound to the same engine as `real_session`, so both see
    # genuinely committed data on their own independent connections — just
    # like a background task and an API request do in production.
    monkeypatch.setattr(ingestion_module, "SessionLocal", sessionmaker(bind=real_session.get_bind()))

    owner = _make_owner(real_session)
    kb = KnowledgeBase(owner_id=owner.id, name="TestVersioningKB")
    real_session.add(kb)
    real_session.flush()

    document = Document(
        knowledge_base_id=kb.id,
        filename="policy.txt",
        format="txt",
        status=DocumentStatus.processing.value,
    )
    real_session.add(document)
    real_session.commit()
    document_id = document.id

    ingestion_module.ingest_document_version(document_id, "policy.txt", b"Version one leave policy.")
    real_session.expire_all()  # pick up rows committed by ingest's own session
    document = real_session.get(Document, document_id)
    assert document.status == DocumentStatus.ready.value

    first_version = document.active_version
    assert first_version is not None
    assert first_version.version_number == 1
    assert len(first_version.chunks) == 1
    assert all(chunk.is_active for chunk in first_version.chunks)
    first_version_id = first_version.id

    ingestion_module.ingest_document_version(
        document_id, "policy.txt", b"Version two, updated leave policy with new sick-leave rules."
    )
    real_session.expire_all()  # pick up rows committed by ingest's own session
    document = real_session.get(Document, document_id)

    second_version = document.active_version
    assert second_version is not None
    assert second_version.id != first_version_id
    assert second_version.version_number == 2

    # Old version is deactivated, not deleted — history stays auditable.
    old_version = next(v for v in document.versions if v.id == first_version_id)
    assert old_version.is_active is False
    assert all(chunk.is_active is False for chunk in old_version.chunks)
    assert all(chunk.is_active for chunk in second_version.chunks)


def test_failed_ingestion_marks_document_failed_with_reason(real_session, monkeypatch):
    monkeypatch.setattr(ingestion_module, "SessionLocal", sessionmaker(bind=real_session.get_bind()))

    owner = _make_owner(real_session)
    kb = KnowledgeBase(owner_id=owner.id, name="TestFailureKB")
    real_session.add(kb)
    real_session.flush()

    document = Document(
        knowledge_base_id=kb.id,
        filename="empty.txt",
        format="txt",
        status=DocumentStatus.processing.value,
    )
    real_session.add(document)
    real_session.commit()
    document_id = document.id

    # An empty file has no extractable text — ingest_document_version raises
    # ValueError itself when load_document() comes back with no blocks.
    ingestion_module.ingest_document_version(document_id, "empty.txt", b"")
    real_session.expire_all()
    document = real_session.get(Document, document_id)

    assert document.status == DocumentStatus.failed.value
    assert document.status_message
    assert document.active_version is None
