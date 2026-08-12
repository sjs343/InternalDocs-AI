from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_knowledge_base
from app.db.models import KnowledgeBase, User
from app.db.session import get_db

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge-bases"])


class KnowledgeBaseCreate(BaseModel):
    name: str
    description: str | None = None


class KnowledgeBaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None


@router.post("", response_model=KnowledgeBaseRead, status_code=201)
def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kb = KnowledgeBase(owner_id=current_user.id, name=payload.name, description=payload.description)
    db.add(kb)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already have a Knowledge Base with this name.")
    db.refresh(kb)
    return kb


@router.get("", response_model=list[KnowledgeBaseRead])
def list_knowledge_bases(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.owner_id == current_user.id)
            .order_by(KnowledgeBase.created_at)
        )
        .scalars()
        .all()
    )


@router.get("/{kb_id}", response_model=KnowledgeBaseRead)
def get_knowledge_base(kb: KnowledgeBase = Depends(get_owned_knowledge_base)):
    return kb


@router.delete("/{kb_id}", status_code=204)
def delete_knowledge_base(kb: KnowledgeBase = Depends(get_owned_knowledge_base), db: Session = Depends(get_db)):
    db.delete(kb)
    db.commit()
