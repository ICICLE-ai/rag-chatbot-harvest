from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import (
    get_user,
    get_user_preference,
    create_user_preference,
    update_user_preference,
)
from api_service.schemas import UserPreferenceRead, UserPreferenceUpdate

router = APIRouter(prefix="/users", tags=["preferences"])


@router.get("/{user_id}/preferences", response_model=UserPreferenceRead)
def get_user_preference_route(
    user_id: int,
    session: Session = Depends(get_session),
):
    user = get_user(session, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    preference = get_user_preference(session, user_id)

    if preference is None:
        preference = create_user_preference(session, user_id)

    return preference


@router.put("/{user_id}/preferences", response_model=UserPreferenceRead)
def update_user_preference_route(
    user_id: int,
    payload: UserPreferenceUpdate,
    session: Session = Depends(get_session),
):
    user = get_user(session, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    return update_user_preference(
        session=session,
        user_id=user_id,
        theme=payload.theme,
        font_size=payload.font_size,
        high_contrast=payload.high_contrast,
        reduced_motion=payload.reduced_motion,
        screen_reader_mode=payload.screen_reader_mode,
        language=payload.language,
    )