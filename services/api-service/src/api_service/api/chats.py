from fastapi import APIRouter, Depends
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_chat_session

router = APIRouter(prefix="/chats", tags=["chats"])


@router.post("")
def create_chat_route(
    user_id: int,
    selected_model: str = "qwen-2.5-1.5b",
    title: str = "New Chat",
    session: Session = Depends(get_session),
):
    return create_chat_session(
        session=session,
        user_id=user_id,
        selected_model=selected_model,
        title=title,
    )