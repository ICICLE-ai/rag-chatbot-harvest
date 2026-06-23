from fastapi import APIRouter, Depends
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_user

router = APIRouter(prefix="/users", tags=["users"])


@router.post("")
def create_user_route(
    username: str,
    session: Session = Depends(get_session),
):
    return create_user(session, username)