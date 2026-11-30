# services/model-service/src/model_service/token_budget.py

import math
import os
from typing import Optional

import httpx

from model_service.schemas import ChatMessage
from model_service.llm import MODELS

API_SERVICE_URL = os.getenv("API_SERVICE_URL", "http://127.0.0.1:8000")

# Defaults for older local models that have no context settings in MODELS.
DEFAULT_CONTEXT_WINDOW = 4096
DEFAULT_HISTORY_BUDGET = 2000

# NRP models have no local tokenizer, so tokens are estimated from text length.
# 3.5 characters per token is deliberately conservative for English.
CHARS_PER_TOKEN = 3.5
PER_MESSAGE_OVERHEAD = 4  # role markers and separators
SAFETY_MARGIN = 0.10  # never plan to fill more than 90% of the window

_tokenizers = {}


def _uses_estimate(model_key: str) -> bool:
    config = MODELS.get(model_key, {})
    return config.get("adapter") == "openai_compatible"


def get_tokenizer(model_key: str):
    # Imported here so NRP-only deployments never need transformers or the
    # Hugging Face Hub.
    from transformers import AutoTokenizer

    if model_key in _tokenizers:
        return _tokenizers[model_key]

    model_id = MODELS[model_key]["model_id"]
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    _tokenizers[model_key] = tokenizer
    return tokenizer


def count_tokens(text: str, model_key: str) -> int:
    if _uses_estimate(model_key):
        return math.ceil(len(text) / CHARS_PER_TOKEN)

    tokenizer = get_tokenizer(model_key)
    return len(tokenizer.encode(text))


def compute_token_budget(model_key: str, max_new_tokens: Optional[int] = None) -> int:
    """How many INPUT tokens (system prompt + history + current message) to send.

    The smaller of:
      - the model's history_token_budget (a practical cap), and
      - the context window minus a safety margin minus room for the reply.
    """
    config = MODELS.get(model_key, {})
    window = config.get("context_window", DEFAULT_CONTEXT_WINDOW)
    wanted = config.get("history_token_budget", DEFAULT_HISTORY_BUDGET)

    reserve = max(max_new_tokens or 0, config.get("min_output_tokens", 0))
    usable = int(window * (1 - SAFETY_MARGIN)) - reserve

    return max(256, min(wanted, usable))


async def fetch_raw_context(chat_id: int, limit: int = 50) -> Optional[dict]:
    """
    Fetches everything api-service has gathered for this chat - just
    message history for now, but this call doesn't need to change
    even when api-service starts including preferences or RAG results,
    since it's requesting the whole context object, not just messages.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{API_SERVICE_URL}/chats/{chat_id}/context",
                params={"limit": limit},
            )
            response.raise_for_status()
            data = response.json()
            print(f"[CONTEXT] Fetched raw context for chat {chat_id}: {len(data.get('messages', []))} messages")
            return data
    except httpx.TimeoutException:
        print(f"[CONTEXT ERROR] Timed out fetching context for chat {chat_id}")
        return None
    except httpx.HTTPStatusError as e:
        print(f"[CONTEXT ERROR] HTTP {e.response.status_code} fetching context for chat {chat_id}")
        return None
    except Exception as e:
        print(f"[CONTEXT ERROR] Unexpected error fetching context for chat {chat_id}: {e}")
        return None


def _oldest_first(history: list[dict]) -> list[dict]:
    """Return history in chronological order, whatever order the API used."""
    if history and all(isinstance(m.get("id"), int) for m in history):
        return sorted(history, key=lambda m: m["id"])
    if history and all(isinstance(m.get("created_at"), str) for m in history):
        return sorted(history, key=lambda m: m["created_at"])
    return list(history)


def build_messages_within_budget(
    history: list[dict],
    current_message: str,
    model_key: str,
    system_prompt: str,
    token_budget: int = DEFAULT_HISTORY_BUDGET,
) -> list[ChatMessage]:
    system_message = ChatMessage(role="system", content=system_prompt)
    current_user_message = ChatMessage(role="user", content=current_message)

    used_tokens = (
        count_tokens(system_prompt, model_key)
        + count_tokens(current_message, model_key)
        + 2 * PER_MESSAGE_OVERHEAD
    )

    ordered = _oldest_first(history)

    # The websocket-service saves the user's message before calling us, so the
    # newest stored message is usually the current one. Drop it so it is not
    # sent twice.
    if (
        ordered
        and ordered[-1].get("role") == "user"
        and ordered[-1].get("content") == current_message
    ):
        ordered = ordered[:-1]

    # Walk from newest to oldest and keep the most recent messages that fit.
    # Stop at the first one that does not fit so the kept history stays
    # contiguous.
    kept: list[ChatMessage] = []
    for msg in reversed(ordered):
        content = msg.get("content") or ""
        if not content.strip():
            continue

        msg_tokens = count_tokens(content, model_key) + PER_MESSAGE_OVERHEAD
        if used_tokens + msg_tokens > token_budget:
            break

        role = "user" if msg.get("role") == "user" else "assistant"
        kept.append(ChatMessage(role=role, content=content))
        used_tokens += msg_tokens

    kept.reverse()

    print(
        f"[CONTEXT] Built {len(kept)} history messages for {model_key} "
        f"({used_tokens} of {token_budget} tokens used)"
    )
    return [system_message] + kept + [current_user_message]


async def build_context(
    chat_id: Optional[int],
    current_message: str,
    model_key: str,
    system_prompt: str = "You are a helpful assistant for OSU Extension Agents.",
    token_budget: Optional[int] = None,
    max_new_tokens: Optional[int] = None,
) -> list[ChatMessage]:
    if token_budget is None:
        token_budget = compute_token_budget(model_key, max_new_tokens)

    if chat_id is None:
        print("[CONTEXT] No chat_id, sending without history")
        return [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=current_message),
        ]

    raw_context = await fetch_raw_context(chat_id)

    if not raw_context or not raw_context.get("messages"):
        reason = "Context fetch failed" if raw_context is None else "Empty history"
        print(f"[CONTEXT] {reason}, sending without history")
        return [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=current_message),
        ]

    return build_messages_within_budget(
        history=raw_context["messages"],
        current_message=current_message,
        model_key=model_key,
        system_prompt=system_prompt,
        token_budget=token_budget,
    )