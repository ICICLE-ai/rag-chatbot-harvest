from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import get_chat_session, get_chat_usage_summary
from api_service.schemas import ChatUsageRead

router = APIRouter(prefix="/chats", tags=["usage"])


@router.get("/{chat_id}/usage", response_model=ChatUsageRead)
def get_chat_usage_route(
    chat_id: int,
    session: Session = Depends(get_session),
):
    chat = get_chat_session(session, chat_id)

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    return get_chat_usage_summary(session, chat_id)