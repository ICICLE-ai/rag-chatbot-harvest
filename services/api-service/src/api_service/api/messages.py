from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import create_message, get_messages, get_chat_session
from api_service.schemas import MessageCreate, MessageRead
from api_service.instrumentation import log_event, record_error


router = APIRouter(prefix="/chats", tags=["messages"])


@router.post("/{chat_id}/messages", response_model=MessageRead)
def create_message_route(
    chat_id: int,
    payload: MessageCreate,
    session: Session = Depends(get_session),
):
    chat = get_chat_session(session, chat_id)

    if chat is None:
        log_event(payload.request_id, "saving_message", f"Chat {chat_id} not found", error_code="CHAT_NOT_FOUND")
        record_error("saving_message", "CHAT_NOT_FOUND")
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    log_event(payload.request_id, "saving_message", f"Saving {payload.role} message to chat {chat_id}")

    return create_message(
        session=session,
        chat_id=chat_id,
        role=payload.role,
        content=payload.content,
        model_key=payload.model_key,
        request_id=payload.request_id,
        status=payload.status,
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
        latency_ms=payload.latency_ms,
    )


@router.get("/{chat_id}/messages", response_model=list[MessageRead])
def get_messages_route(
    chat_id: int,
    limit: int = 50,
    before_sequence: Optional[int] = None,
    after_sequence: Optional[int] = None,
    session: Session = Depends(get_session),
):

    chat = get_chat_session(session, chat_id)

    if chat is None:
        log_event(None, "fetching_messages", f"Chat {chat_id} not found", error_code="CHAT_NOT_FOUND")
        record_error("fetching_messages", "CHAT_NOT_FOUND")
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    if before_sequence is not None and after_sequence is not None:
        raise HTTPException(
            status_code=400,
            detail="Use either before_sequence or after_sequence, not both.",
        )

    return get_messages(
        session=session,
        chat_id=chat_id,
        limit=limit,
        before_sequence=before_sequence,
        after_sequence=after_sequence,
    )