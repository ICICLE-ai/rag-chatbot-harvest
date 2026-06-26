import os
from typing import Any, Optional

import httpx

API_SERVICE_URL = os.getenv("API_SERVICE_URL", "http://127.0.0.1:8000")


async def create_chat_session(
    user_id: int,
    selected_model: str,
    first_message: Optional[str] = None,
    title: Optional[str] = None,
) -> dict[str, Any]:
    chat_title = title

    if chat_title is None:
        chat_title = (first_message or "New chat").strip()[:80] or "New chat"

    payload = {
        "user_id": user_id,
        "selected_model": selected_model,
        "title": chat_title,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"{API_SERVICE_URL}/chats",
            json=payload,
        )

    response.raise_for_status()
    return response.json()


async def ensure_chat_id(
    chat_id: Optional[int],
    user_id: int,
    selected_model: str,
    first_message: str,
) -> int:
    if chat_id is not None:
        return chat_id

    created_chat = await create_chat_session(
        user_id=user_id,
        selected_model=selected_model,
        first_message=first_message,
    )

    new_chat_id = created_chat.get("chat_id") or created_chat.get("id")

    if new_chat_id is None:
        raise RuntimeError(f"API did not return a chat_id: {created_chat}")

    return int(new_chat_id)


async def save_chat_message(
    chat_id: int,
    role: str,
    content: str,
    model_key: Optional[str] = None,
    request_id: Optional[str] = None,
    status: str = "complete",
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    latency_ms: Optional[float] = None,
) -> dict[str, Any]:
    payload = {
        "role": role,
        "content": content,
        "status": status,
        "model_key": model_key,
        "request_id": request_id,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": latency_ms,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"{API_SERVICE_URL}/chats/{chat_id}/messages",
            json=payload,
        )

    response.raise_for_status()
    return response.json()