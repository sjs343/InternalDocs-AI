from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_owned_conversation, get_owned_knowledge_base
from app.db.models import Conversation, KnowledgeBase, Message
from app.db.session import get_db
from app.services.rag import answer_question

router = APIRouter(tags=["conversations"])

# How many most-recent messages to feed back in when condensing a follow-up
# question. Bounded so a very long chat doesn't blow up the condensing
# prompt's size or cost — recent turns are what pronouns/omissions usually
# refer to anyway.
MAX_HISTORY_MESSAGES = 12


class ConversationRead(BaseModel):
    id: int
    knowledge_base_id: int


class ConversationSummary(BaseModel):
    id: int
    created_at: datetime
    message_count: int
    preview: str | None


class MessageRead(BaseModel):
    id: int
    role: str
    content: str
    sources: list[dict] | None


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    conversation_id: int
    answer: str
    sources: list[dict]


@router.post("/knowledge-bases/{kb_id}/conversations", response_model=ConversationRead, status_code=201)
def create_conversation(kb: KnowledgeBase = Depends(get_owned_knowledge_base), db: Session = Depends(get_db)):
    conversation = Conversation(knowledge_base_id=kb.id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/knowledge-bases/{kb_id}/conversations", response_model=list[ConversationSummary])
def list_conversations(kb: KnowledgeBase = Depends(get_owned_knowledge_base), db: Session = Depends(get_db)):
    conversations = (
        db.execute(
            select(Conversation)
            .where(Conversation.knowledge_base_id == kb.id)
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.created_at.desc())
        )
        .scalars()
        .all()
    )

    summaries = []
    for conversation in conversations:
        first_user_message = next((m for m in conversation.messages if m.role == "user"), None)
        summaries.append(
            ConversationSummary(
                id=conversation.id,
                created_at=conversation.created_at,
                message_count=len(conversation.messages),
                preview=first_user_message.content[:80] if first_user_message else None,
            )
        )
    return summaries


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead])
def get_messages(conversation: Conversation = Depends(get_owned_conversation)):
    return conversation.messages


@router.post("/conversations/{conversation_id}/ask", response_model=AskResponse)
def ask_in_conversation(
    request: AskRequest,
    conversation: Conversation = Depends(get_owned_conversation),
    db: Session = Depends(get_db),
):
    history = [(m.role, m.content) for m in conversation.messages[-MAX_HISTORY_MESSAGES:]]

    answer, sources = answer_question(db, conversation.knowledge_base_id, request.question, history)

    db.add(Message(conversation_id=conversation.id, role="user", content=request.question))
    db.add(Message(conversation_id=conversation.id, role="assistant", content=answer, sources=sources))
    db.commit()

    return AskResponse(conversation_id=conversation.id, answer=answer, sources=sources)
