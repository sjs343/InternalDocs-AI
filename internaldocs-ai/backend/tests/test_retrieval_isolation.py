from app.db.models import Chunk, Document, DocumentVersion, KnowledgeBase, User
from app.services.embeddings import embed_texts
from app.services.retrieval import hybrid_search


def _make_kb_with_chunk(db_session, owner: User, kb_name: str, content: str) -> KnowledgeBase:
    kb = KnowledgeBase(owner_id=owner.id, name=kb_name)
    db_session.add(kb)
    db_session.flush()

    document = Document(knowledge_base_id=kb.id, filename=f"{kb_name}.txt", format="txt", status="ready")
    db_session.add(document)
    db_session.flush()

    version = DocumentVersion(document_id=document.id, version_number=1, is_active=True)
    db_session.add(version)
    db_session.flush()

    [embedding] = embed_texts([content])
    db_session.add(
        Chunk(
            document_version_id=version.id,
            knowledge_base_id=kb.id,
            location=None,
            chunk_index=0,
            content=content,
            embedding=embedding,
            is_active=True,
        )
    )
    db_session.commit()
    return kb


def test_hybrid_search_never_crosses_knowledge_bases(db_session, test_user):
    """The knowledge_base_id filter denormalized onto Chunk (see
    app/db/models.py) is what guarantees isolation. This test exists because
    that property is load-bearing for the entire product: a leak here means
    one department's confidential documents answering another's questions.
    """
    hr_kb = _make_kb_with_chunk(
        db_session, test_user, "TestHR", "Employees get 20 days of annual leave per year."
    )
    it_kb = _make_kb_with_chunk(
        db_session, test_user, "TestIT", "Reset your VPN password at the IT self-service portal."
    )

    # Deliberately ask the leave-policy question against the IT Knowledge
    # Base — semantically, the HR chunk is the better match, but it must
    # never be returned because it doesn't belong to this KB.
    query_embedding = embed_texts(["How many annual leave days do I get?"])[0]

    hr_results = hybrid_search(db_session, hr_kb.id, "annual leave days", query_embedding, top_k=4)
    it_results = hybrid_search(db_session, it_kb.id, "annual leave days", query_embedding, top_k=4)

    assert len(hr_results) == 1
    assert hr_results[0][1].filename == "TestHR.txt"

    assert all(document.filename != "TestHR.txt" for _, document in it_results)


def test_hybrid_search_excludes_inactive_chunks(db_session, test_user):
    kb = _make_kb_with_chunk(
        db_session, test_user, "TestVersioned", "The office closes at 6pm on weekdays."
    )
    chunk = db_session.query(Chunk).filter(Chunk.knowledge_base_id == kb.id).one()
    chunk.is_active = False
    db_session.commit()

    query_embedding = embed_texts(["What time does the office close?"])[0]
    results = hybrid_search(db_session, kb.id, "office closing time", query_embedding, top_k=4)

    assert results == []
