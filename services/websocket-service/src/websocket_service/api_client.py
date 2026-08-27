import os
from typing import Any, Optional

import httpx
from dotenv import load_dotenv

from websocket_service.instrumentation import incr

load_dotenv()

API_SERVICE_URL = os.getenv("API_SERVICE_URL", "http://127.0.0.1:8000")


async def _request_api(method: str, path: str, **kwargs: Any) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            return await client.request(method, f"{API_SERVICE_URL}{path}", **kwargs)
    except httpx.TimeoutException:
        incr("api_service_timeout_count")
        raise


async def resolve_user_id(username: str) -> int:
    """
    Resolves a verified TAPIS username into an internal user_id,
    creating the user in api-service if they don't exist yet.
    This is the trusted source for user_id in the websocket flow,
    rather than accepting whatever user_id the client sends.
    """
    response = await _request_api(
        "POST",
        "/users/ensure",
        json={"username": username},
    )
    response.raise_for_status()
    data = response.json()
    return int(data["id"])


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

    response = await _request_api(
        "POST",
        "/chats",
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

    response = await _request_api(
        "POST",
        f"/chats/{chat_id}/messages",
        json=payload,
    )

    response.raise_for_status()
    return response.json()


async def update_chat_title(chat_id: int, title: str) -> dict[str, Any]:
    response = await _request_api(
        "PATCH",
        f"/chats/{chat_id}",
        json={"title": title},
    )
    response.raise_for_status()
    return response.json()


async def get_chat(chat_id: int) -> dict[str, Any]:
    response = await _request_api(
        "GET",
        f"/chats/{chat_id}",
    )
    response.raise_for_status()
    return response.json()

async def retrieve_rag_chunks(
    user_id: int,
    query: str,
    state: Optional[str] = None,
    top_k: int = 3,
    tapis_token: str = "",
) -> list[dict[str, Any]]:
    """
    Retrieve relevant document chunks from RAG service via api-service.
    Returns empty list if no chunks found or if retrieval fails.
    """
    payload = {
        "user_id": user_id,
        "query": query,
        "top_k": top_k,
    }
    
    if state:
        payload["state"] = state

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{API_SERVICE_URL}/rag/retrieve",
                json=payload,
                headers={"X-Tapis-Token": tapis_token},
            )
        response.raise_for_status()
        data = response.json()
        return data.get("chunks", [])
    except Exception as e:
        # Log error but don't crash — missing RAG just means no doc grounding
        print(f"RAG retrieval failed: {e}")
        return []
