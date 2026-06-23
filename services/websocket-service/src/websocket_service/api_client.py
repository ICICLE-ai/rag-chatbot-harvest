import os
from typing import Any, Optional

import httpx

API_SERVICE_URL = os.getenv("API_SERVICE_URL", "http://127.0.0.1:8001")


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