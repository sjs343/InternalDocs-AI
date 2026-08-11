import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.models import Conversation, Document, KnowledgeBase, User
from app.db.session import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = decode_access_token(token)
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.get(User, user_id)
    if user is None:
        raise credentials_exception
    return user


def get_owned_knowledge_base(
    kb_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> KnowledgeBase:
    """404 (not 403) on a KB that exists but belongs to someone else — same
    response as a KB that doesn't exist at all, so an attacker can't use the
    status code to enumerate which KB ids are in use.
    """
    kb = db.get(KnowledgeBase, kb_id)
    if kb is None or kb.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Knowledge Base not found.")
    return kb


def get_owned_document(
    document_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Document:
    document = db.get(Document, document_id)
    if document is None or document.knowledge_base.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


def get_owned_conversation(
    conversation_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.knowledge_base.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation
