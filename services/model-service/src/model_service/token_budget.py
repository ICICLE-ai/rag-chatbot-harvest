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


def build_messages_within_budget(
    history: list[dict],
    current_message: str,
    model_key: str,
    system_prompt: str,
    rag_chunks: Optional[list[dict]] = None,
    token_budget: int = 2000,
) -> list[ChatMessage]:
    system_message = ChatMessage(role="system", content=system_prompt)
    messages = [system_message]
    
    if rag_chunks:
        chunks_text = "\n".join([f"- {chunk.get('text', '')}" for chunk in rag_chunks])
        context_msg = ChatMessage(
            role="system", 
            content=f"The user has uploaded documents. When answering their question, use the following retrieved content. Always start your answer with 'According to the document you uploaded, ...' and reference the source:\n\n{chunks_text}"
        )
        messages.append(context_msg)

    current_user_message = ChatMessage(role="user", content=current_message)

    used_tokens = count_tokens(system_prompt, model_key) + count_tokens(current_message, model_key)

    selected_messages = []

    # Exclude the current message if it's the last one already saved
    trimmable_history = history[:-1] if history else []

    for msg in trimmable_history:
        msg_tokens = count_tokens(msg["content"], model_key)
        if used_tokens + msg_tokens > token_budget:
            continue

        role = "user" if msg["role"] == "user" else "assistant"
        selected_messages.insert(0, ChatMessage(role=role, content=msg["content"]))
        used_tokens += msg_tokens

    print(f"[CONTEXT] Built {len(selected_messages)} messages within budget ({used_tokens} tokens used)")
    return messages + selected_messages + [current_user_message]


async def build_context(
    chat_id: Optional[int],
    current_message: str,
    model_key: str,
    system_prompt: str = "You are a helpful assistant for OSU Extension Agents.",
    rag_chunks: Optional[list[dict]] = None,
    token_budget: int = 2000,
) -> list[ChatMessage]:
    if chat_id is None:
        print("[CONTEXT] No chat_id, sending without history")
        messages = [ChatMessage(role="system", content=system_prompt)]
        
        if rag_chunks:
            chunks_text = "\n".join([f"- {chunk.get('text', '')}" for chunk in rag_chunks])
            context_msg = ChatMessage(
                role="system", 
                content=f"The user has uploaded documents. When answering their question, use the following retrieved content. Always start your answer with 'According to the document you uploaded, ...' and reference the source:\n\n{chunks_text}"
            )
            messages.append(context_msg)
        
        messages.append(ChatMessage(role="user", content=current_message))
        return messages

    raw_context = await fetch_raw_context(chat_id)

    if not raw_context or not raw_context.get("messages"):
        reason = "Context fetch failed" if raw_context is None else "Empty history"
        print(f"[CONTEXT] {reason}, sending without history")
        messages = [ChatMessage(role="system", content=system_prompt)]
        
        if rag_chunks:
            chunks_text = "\n".join([f"- {chunk.get('text', '')}" for chunk in rag_chunks])
            context_msg = ChatMessage(
                role="system", 
                content=f"The user has uploaded documents. When answering their question, use the following retrieved content. Always start your answer with 'According to the document you uploaded, ...' and reference the source:\n\n{chunks_text}"
            )
            messages.append(context_msg)
        
        messages.append(ChatMessage(role="user", content=current_message))
        return messages

    return build_messages_within_budget(
        history=raw_context["messages"],
        current_message=current_message,
        model_key=model_key,
        system_prompt=system_prompt,
         rag_chunks=rag_chunks,
        token_budget=token_budget,
    )