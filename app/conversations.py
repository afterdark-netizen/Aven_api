"""Authenticated, per-user cloud conversation storage for AVEN."""
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.auth import Base, User, current_user, get_db

router = APIRouter(prefix="/v1/conversations", tags=["conversations"])


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="New conversation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), index=True, nullable=False)
    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ConversationMessage.created_at"
    )


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=160)


class MessageCreate(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


def _owned_conversation(db: Session, user: User, conversation_id: str) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."})
    return conversation


def _conversation_summary(item: Conversation) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "message_count": len(item.messages),
    }


@router.get("")
def list_conversations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    items = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(100)
    ).all()
    return {"data": [_conversation_summary(item) for item in items]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = Conversation(user_id=user.id, title=payload.title.strip() or "New conversation")
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"data": _conversation_summary(item)}


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = _owned_conversation(db, user, conversation_id)
    return {
        "data": _conversation_summary(item),
        "messages": [
            {"id": message.id, "role": message.role, "content": message.content, "created_at": message.created_at}
            for message in item.messages
        ],
    }


@router.post("/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
def add_message(conversation_id: str, payload: MessageCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = _owned_conversation(db, user, conversation_id)
    message = ConversationMessage(conversation_id=item.id, role=payload.role, content=payload.content)
    item.updated_at = func.now()
    if payload.role == "user" and item.title == "New conversation":
        item.title = payload.content[:157] + ("…" if len(payload.content) > 157 else "")
    db.add(message)
    db.commit()
    db.refresh(message)
    return {"data": {"id": message.id, "role": message.role, "content": message.content, "created_at": message.created_at}}


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    item = _owned_conversation(db, user, conversation_id)
    db.delete(item)
    db.commit()
    return None
