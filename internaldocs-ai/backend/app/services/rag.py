from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.embeddings import embed_query
from app.services.llm import condense_question, generate_answer
from app.services.retrieval import hybrid_search


def answer_question(
    db: Session, kb_id: int, question: str, history: list[tuple[str, str]]
) -> tuple[str, list[dict]]:
    """The full per-turn RAG flow: condense -> embed -> hybrid retrieve ->
    generate. `history` is empty for the first turn in a conversation, so
    condensing (and its extra LLM call) is skipped when there's nothing to
    condense against.
    """
    standalone_question = condense_question(question, history) if history else question

    query_embedding = embed_query(standalone_question)
    results = hybrid_search(db, kb_id, standalone_question, query_embedding, settings.top_k)

    context_blocks: list[str] = []
    sources: list[dict] = []
    for chunk, document in results:
        label = f"[{document.filename}" + (f" {chunk.location}]" if chunk.location else "]")
        context_blocks.append(f"{label}\n{chunk.content}")
        sources.append(
            {
                "document_id": document.id,
                "filename": document.filename,
                "location": chunk.location,
                "snippet": chunk.content[:200],
            }
        )

    answer = generate_answer(question=standalone_question, context_blocks=context_blocks)
    return answer, sources
