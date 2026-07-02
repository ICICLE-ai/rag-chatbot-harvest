from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import (
    create_user,
    get_user,
    get_user_by_username,
    get_user_chat_sessions,
    ensure_user,
)
from api_service.schemas import UserCreate, UserRead, ChatSessionRead

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRead)
def create_user_route(
    payload: UserCreate,
    session: Session = Depends(get_session),
):
    return create_user(session, payload.username)


@router.get("/{user_id}", response_model=UserRead)
def get_user_route(
    user_id: int,
    session: Session = Depends(get_session),
):
    user = get_user(session, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    return user


@router.get("/{user_id}/chats", response_model=list[ChatSessionRead])
def get_user_chats_route(
    user_id: int,
    session: Session = Depends(get_session),
):
    user = get_user(session, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    return get_user_chat_sessions(session, user_id)


@router.post("/ensure", response_model=UserRead)
def ensure_user_route(
    payload: UserCreate,
    session: Session = Depends(get_session),
):
   
    return ensure_user(session, payload.username)


@router.get("", response_model=UserRead)
def get_user_by_username_route(
    username: str,
    session: Session = Depends(get_session),
):
    
    user = get_user_by_username(session, username)
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )
    return user