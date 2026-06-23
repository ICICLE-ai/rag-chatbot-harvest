from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_message, get_messages

router = APIRouter(prefix="/chats", tags=["messages"])


@router.post("/{chat_id}/messages")
def create_message_route(
    chat_id: int,
    role: str,
    content: str,
    session: Session = Depends(get_session),
):
    return create_message(
        session=session,
        chat_id=chat_id,
        role=role,
        content=content,
    )


@router.get("/{chat_id}/messages")
def get_messages_route(
    chat_id: int,
    limit: int = 50,
    before_sequence: Optional[int] = None,
    after_sequence: Optional[int] = None,
    session: Session = Depends(get_session),
):
    return get_messages(
        session=session,
        chat_id=chat_id,
        limit=limit,
        before_sequence=before_sequence,
        after_sequence=after_sequence,
    )