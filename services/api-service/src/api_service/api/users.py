from fastapi import APIRouter, Depends
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_user
from api_service.schemas import UserCreate, UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRead)
def create_user_route(
    payload: UserCreate,
    session: Session = Depends(get_session),
):
    return create_user(session, payload.username)