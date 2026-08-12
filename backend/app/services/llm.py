from functools import lru_cache

from groq import Groq

from app.core.config import settings

SYSTEM_PROMPT = (
    "You are an internal company assistant. Answer the user's question using ONLY "
    "the provided context. If the context does not contain the answer, say you "
    "don't have that information — do not guess or use outside knowledge. "
    "Keep answers concise and reference the source labels (e.g. [handbook.pdf p.3]) "
    "that support your answer."
)


@lru_cache(maxsize=1)
def get_groq_client() -> Groq:
    if not settings.groq_api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it to backend/.env (see backend/.env.example)."
        )
    return Groq(api_key=settings.groq_api_key)


def generate_answer(question: str, context_blocks: list[str]) -> str:
    context = "\n\n".join(context_blocks) if context_blocks else "(no relevant context found)"
    user_prompt = f"Context:\n{context}\n\nQuestion: {question}"

    client = get_groq_client()
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content


CONDENSE_SYSTEM_PROMPT = (
    "Rewrite the user's follow-up question as a standalone question that makes "
    "sense without the chat history, using the history only to resolve pronouns "
    "or omitted context (e.g. 'What about sick leave?' after a question about "
    "annual leave becomes 'What is the sick leave policy?'). If the follow-up "
    "is already standalone, return it unchanged. Reply with ONLY the rewritten "
    "question, nothing else."
)


def condense_question(question: str, history: list[tuple[str, str]]) -> str:
    """Rewrites a follow-up question into a standalone one before retrieval.

    Without this, embedding a bare follow-up like "What about sick leave?" in
    isolation retrieves whatever's semantically closest to those four words —
    which may have nothing to do with the leave policy the user was just
    asking about a turn ago.
    """
    history_text = "\n".join(f"{role}: {content}" for role, content in history)
    client = get_groq_client()
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": CONDENSE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Chat history:\n{history_text}\n\nFollow-up question: {question}",
            },
        ],
        temperature=0.0,
    )
    return response.choices[0].message.content.strip()
