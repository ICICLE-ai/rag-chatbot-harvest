from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_chat_session, get_chat_session, get_user
from api_service.schemas import ChatSessionCreate, ChatSessionRead


router = APIRouter(prefix="/chats", tags=["chats"])


@router.post("", response_model=ChatSessionRead)
def create_chat_route(
    payload: ChatSessionCreate,
    session: Session = Depends(get_session),
):
    user = get_user(session, payload.user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )
        
    return create_chat_session(
        session=session,
        user_id=payload.user_id,
        selected_model=payload.selected_model,
        title=payload.title,
    )
    
@router.get("/{chat_id}", response_model=ChatSessionRead)
def get_chat_route(
    chat_id: int,
    session: Session = Depends(get_session),
):
    chat = get_chat_session(session, chat_id)

    if chat is None:
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    return chat