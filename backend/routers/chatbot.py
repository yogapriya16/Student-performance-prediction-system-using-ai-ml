"""Smart Academic Assistant Chatbot API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.chatbot import handle_chat_query
from backend.database import get_db
from backend.models import ChatHistory, User
from backend.security import get_current_user

router = APIRouter(prefix="/api/chatbot", tags=["Smart Academic Assistant"])


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    session_id: str | None = None


@router.get("/history")
def get_chat_history(
    session_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id)
    if session_id:
        q = q.filter(ChatHistory.session_id == session_id)
    rows = q.order_by(ChatHistory.id.asc()).limit(100).all()
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "sender": r.sender,
            "message": r.message,
            "intent": r.intent,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/message")
def send_chat_message(
    req: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return handle_chat_query(db, current_user, req.message, session_id=req.session_id)


@router.delete("/history")
def clear_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id).delete()
    db.commit()
    return {"message": f"Cleared {deleted} chat message(s)."}
