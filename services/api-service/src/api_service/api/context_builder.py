from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api_service.db.database import get_session
from api_service.db.crud import get_messages, get_chat_session, get_user_preference

router = APIRouter(prefix="/chats", tags=["context"])


@router.get("/{chat_id}/context")
def get_chat_context(
    chat_id: int,
    limit: int = 50,
    session: Session = Depends(get_session),
):
   
    chat = get_chat_session(session, chat_id)
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")

    messages = get_messages(session, chat_id, limit=limit)
    preference = get_user_preference(session, chat.user_id)

    return {
        "chat_id": chat_id,
        "messages": [
            {"role": m.role, "content": m.content} for m in messages
        ],
        "preferences": {
            "language": preference.language if preference else "en",
        } if preference else None,
        # Future: "retrieved_documents": [...] for RAG
    }