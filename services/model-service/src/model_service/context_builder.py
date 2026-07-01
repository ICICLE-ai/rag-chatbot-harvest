from typing import Optional
from transformers import AutoTokenizer
import httpx
import os

from model_service.schemas import ChatMessage
from model_service.llm import MODELS

API_SERVICE_URL = os.getenv("API_SERVICE_URL", "http://127.0.0.1:8000")

_tokenizers = {}


def get_tokenizer(model_key: str):
    if model_key in _tokenizers:
        return _tokenizers[model_key]

    model_id = MODELS[model_key]["model_id"]
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    _tokenizers[model_key] = tokenizer
    return tokenizer


def count_tokens(text: str, model_key: str) -> int:
    tokenizer = get_tokenizer(model_key)
    return len(tokenizer.encode(text))


async def fetch_chat_history(chat_id: int, limit: int = 50) -> Optional[list[dict]]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{API_SERVICE_URL}/chats/{chat_id}/messages",
                params={"limit": limit},
            )
            response.raise_for_status()
            data = response.json()
            print(f"[CONTEXT] Fetched {len(data)} messages for chat {chat_id}")
            return data[:-1] if data else []
    except httpx.TimeoutException:
        print(f"[CONTEXT ERROR] Timed out fetching history for chat {chat_id}")
        return None
    except httpx.HTTPStatusError as e:
        print(f"[CONTEXT ERROR] HTTP {e.response.status_code} fetching history for chat {chat_id}")
        return None
    except Exception as e:
        print(f"[CONTEXT ERROR] Unexpected error fetching history for chat {chat_id}: {e}")
        return None


def build_messages_within_budget(
    history: list[dict],
    current_message: str,
    model_key: str,
    system_prompt: str,
    token_budget: int = 2000,
) -> list[ChatMessage]:
    system_message = ChatMessage(role="system", content=system_prompt)
    current_user_message = ChatMessage(role="user", content=current_message)

    used_tokens = count_tokens(system_prompt, model_key) + count_tokens(current_message, model_key)

    selected_messages = []

    for msg in history:
        msg_tokens = count_tokens(msg["content"], model_key)
        if used_tokens + msg_tokens > token_budget:
            continue

        role = "user" if msg["role"] == "user" else "assistant"
        selected_messages.insert(0, ChatMessage(role=role, content=msg["content"]))
        used_tokens += msg_tokens

    print(f"[CONTEXT] Built {len(selected_messages)} messages within budget ({used_tokens} tokens used)")
    return [system_message] + selected_messages + [current_user_message]


async def build_context(
    chat_id: Optional[int],
    current_message: str,
    model_key: str,
    system_prompt: str = "You are a helpful assistant for OSU Extension Agents.",
    token_budget: int = 2000,
) -> list[ChatMessage]:
    if chat_id is None:
        print("[CONTEXT] No chat_id, sending without history")
        return [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=current_message),
        ]

    history = await fetch_chat_history(chat_id)

    if not history:
        reason = "History fetch failed" if history is None else "Empty history"
        print(f"[CONTEXT] {reason}, sending without history")
        return [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=current_message),
        ]

    return build_messages_within_budget(
        history=history,
        current_message=current_message,
        model_key=model_key,
        system_prompt=system_prompt,
        token_budget=token_budget,
    )