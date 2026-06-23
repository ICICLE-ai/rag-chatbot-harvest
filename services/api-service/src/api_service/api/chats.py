from fastapi import APIRouter, Depends
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_chat_session
from api_service.schemas import ChatSessionCreate, ChatSessionRead


router = APIRouter(prefix="/chats", tags=["chats"])


@router.post("", response_model=ChatSessionRead)
def create_chat_route(
    payload: ChatSessionCreate,
    session: Session = Depends(get_session),
):
    return create_chat_session(
        session=session,
        user_id=payload.user_id,
        selected_model=payload.selected_model,
        title=payload.title,
    )