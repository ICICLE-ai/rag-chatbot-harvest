import asyncio
import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from websocket_service.model_client import get_model_response, MODELS, DEFAULT_MODEL
from websocket_service.schemas import (
    ChatMessage,
    IncomingChatMessage,
    ServerAckEvent,
    StateEvent,
    BotResponseEvent,
    ErrorEvent,
)
from pydantic import ValidationError
from websocket_service.api.health import router as health_router
from httpx import HTTPStatusError
from websocket_service.api_client import (
    save_chat_message,
    ensure_chat_id,
    get_chat,
    update_chat_title,
    resolve_user_id,
    retrieve_rag_chunks,  
)
from websocket_service.websocket_auth import verify_token
from websocket_service.jwt_utils import username_from_token
from websocket_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
    record_error,
    record_disconnect,
    metrics_snapshot,
)

import time

SERVICE_NAME = "websocket-service"

app = FastAPI(title="Extension Bot Websocket Service")
app.include_router(health_router)

DEFAULT_CHAT_TITLE = "New Chat"
SYSTEM_PROMPT = "You are a helpful agricultural extension chatbot."



@app.get("/metrics-lite")
def metrics_lite():
    return metrics_snapshot()

# /model endpoint
@app.get("/models")
def list_models():
    return {
        "default_model": DEFAULT_MODEL,
        "models": {
            key: {
                "display_name": config["display_name"],
                "adapter": config["adapter"],
                "enabled": config["enabled"],
            }
            for key, config in MODELS.items()
        },
    }


async def generate_title(user_message: str, model_key: str) -> str:
    try:
        title_output = await get_model_response(
            chat_id=None,
            current_message=f"Generate a title for a conversation that starts with this message:\n{user_message}",
            model_key=model_key,
            request_id=str(uuid.uuid4()),
            max_new_tokens=20,
            temperature=0.7,
            system_prompt="You generate short chat titles. Reply with only the title — 4 to 6 words, no punctuation, no quotes.",
        )
        if title_output.status == "success":
            title = title_output.text.strip().split("\n")[0].strip('"\'').strip()
            return title[:60]
    except Exception as e:
        print(f"[TITLE ERROR] {e}")
    return user_message[:40]


async def maybe_generate_title(
    chat_id: int,
    user_message: str,
    model_key: str,
) -> str | None:
    try:
        chat = await get_chat(chat_id)
    except HTTPStatusError as e:
        print(f"[TITLE] Could not fetch chat {chat_id} to check title: {e}")
        return None

    if chat.get("title") != DEFAULT_CHAT_TITLE:
        return None

    print("[TITLE] Generating title from first message...")
    generated_title = await generate_title(
        user_message=user_message,
        model_key=model_key,
    )
    print(f"[TITLE] Generated: {generated_title}")

    try:
        await update_chat_title(chat_id=chat_id, title=generated_title)
    except Exception as e:
        print(f"[TITLE ERROR] Failed to update title: {e}")
        return None

    return generated_title

@app.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket):
    await websocket.accept()

    current_stage = "connecting"
    generation_task = None
    request_start_time = None
    request_id = None
    model_key = None
    chat_id = None

    # --- AUTH CHECK ---
    token = websocket.query_params.get("token")

    if not token:
        log_event(
            None,
            "auth",
            "No token provided, closing connection",
            error_code="AUTH_REQUIRED",
        )
        record_error("auth", "AUTH_REQUIRED")
        incr(
            "chat_request_error_count",
            service=SERVICE_NAME,
            stage="auth",
            error_type="AUTH_REQUIRED",
        )

        error_event = ErrorEvent(
            request_id=str(uuid.uuid4()),
            message="Authentication required.",
            error="No token provided.",
            error_code="AUTH_REQUIRED",
        )
        await websocket.send_json(error_event.model_dump())
        await websocket.close()
        return

    try:
        await verify_token(token)

    except ValueError as e:
        log_event(
            None,
            "auth",
            f"Token verification failed: {e}",
            error_code="AUTH_INVALID",
        )
        record_error("auth", "AUTH_INVALID")
        incr(
            "chat_request_error_count",
            service=SERVICE_NAME,
            stage="auth",
            error_type=type(e).__name__,
        )

        error_event = ErrorEvent(
            request_id=str(uuid.uuid4()),
            message="Invalid or expired session. Please log in again.",
            error=str(e),
            error_code="AUTH_INVALID",
        )
        await websocket.send_json(error_event.model_dump())
        await websocket.close()
        return

    username = username_from_token(token)
    log_event(None, "auth", f"Verified token for username: {username}")

    try:
        user_id = await resolve_user_id(username)
        log_event(None, "auth", f"Resolved user_id: {user_id}")

    except Exception as e:
        log_event(
            None,
            "auth",
            f"Failed to resolve user_id: {e}",
            error_code="INVALID_USERNAME",
        )
        record_error("auth", "INVALID_USERNAME")
        incr(
            "chat_request_error_count",
            service=SERVICE_NAME,
            stage="auth",
            error_type=type(e).__name__,
        )

        error_event = ErrorEvent(
            request_id=str(uuid.uuid4()),
            message="Unable to verify the current user.",
            error=str(e),
            error_code="INVALID_USERNAME",
        )
        await websocket.send_json(error_event.model_dump())
        await websocket.close()
        return

    # --- END AUTH CHECK ---
    current_stage = "waiting_for_message"
    generation_task = None

    try:
        while True:
            request_start_time = time.perf_counter()
            request_id = None
            model_key = None
            chat_id = None
            data = {}

            try:
                current_stage = "receiving_message"
                data = await websocket.receive_json()

                incoming = IncomingChatMessage(**data)
                chat_id = incoming.chat_id
                request_id = incoming.request_id or str(uuid.uuid4())
                model_key = incoming.model_key or DEFAULT_MODEL

                log_event(
                    request_id,
                    "received",
                    f"Received model_key: {model_key}",
                    chat_id=chat_id,
                    model_key=model_key,
                )

                log_event(
                    "chat_request_received",
                    service=SERVICE_NAME,
                    request_id=request_id,
                    chat_id=chat_id,
                    model_key=model_key,
                    status="info",
                )

                if not incoming.message.strip():
                    end_to_end_ms = elapsed_ms(request_start_time)

                    log_event(
                        request_id,
                        "validation",
                        "Empty user message",
                        error_code="EMPTY_MESSAGE",
                        chat_id=chat_id,
                        model_key=model_key,
                        latency_ms=end_to_end_ms,
                    )
                    record_error("validation", "EMPTY_MESSAGE")
                    incr(
                        "chat_request_error_count",
                        service=SERVICE_NAME,
                        stage="validation",
                        error_type="EMPTY_MESSAGE",
                    )

                    event = ErrorEvent(
                        request_id=request_id,
                        message="Empty user message.",
                        model_key=model_key,
                        error="Message cannot be empty.",
                        error_code="EMPTY_MESSAGE",
                        latency_ms=end_to_end_ms,
                    )
                    await websocket.send_json(event.model_dump())
                    continue

                current_stage = "ensuring_chat"
                chat_id = await ensure_chat_id(
                    chat_id=incoming.chat_id,
                    user_id=user_id,
                    selected_model=model_key,
                    first_message=incoming.message,
                )

                current_stage = "saving_user_message"
                user_message_record = None

                try:
                    user_message_record = await save_chat_message(
                        chat_id=chat_id,
                        role="user",
                        content=incoming.message,
                        model_key=model_key,
                        request_id=request_id,
                    )

                except HTTPStatusError as e:
                    end_to_end_ms = elapsed_ms(request_start_time)

                    log_event(
                        request_id,
                        "saving_user_message",
                        f"Failed to save user message: {e}",
                        error_code="USER_SAVE_FAILED",
                        chat_id=chat_id,
                        model_key=model_key,
                        latency_ms=end_to_end_ms,
                    )
                    record_error("saving_user_message", "USER_SAVE_FAILED")
                    incr(
                        "chat_request_error_count",
                        service=SERVICE_NAME,
                        stage="saving_user_message",
                        error_type=type(e).__name__,
                    )

                    event = ErrorEvent(
                        request_id=request_id,
                        message="Failed to save user message.",
                        model_key=model_key,
                        chat_id=chat_id,
                        latency_ms=end_to_end_ms,
                        error=f"API service returned {e.response.status_code}: {e.response.text}",
                        error_code="USER_SAVE_FAILED",
                    )
                    await websocket.send_json(event.model_dump())
                    current_stage = "waiting_for_message"
                    continue

                current_stage = "retrieving_rag"
                rag_chunks = await retrieve_rag_chunks(
                    user_id=user_id,
                    query=incoming.message,
                    top_k=3,
                    tapis_token=token,
                )

                ack_event = ServerAckEvent(
                    request_id=request_id,
                    message="Message received.",
                )
                await websocket.send_json(ack_event.model_dump())

                loading_event = StateEvent(
                    request_id=request_id,
                    state="loading_model",
                    message="Loading model...",
                )
                await websocket.send_json(loading_event.model_dump())

                thinking_event = StateEvent(
                    request_id=request_id,
                    state="thinking",
                    message="Thinking...",
                )
                await websocket.send_json(thinking_event.model_dump())

                current_stage = "generating"
                generation_task = asyncio.create_task(
                    get_model_response(
                        chat_id=chat_id,
                        current_message=incoming.message,
                        model_key=model_key,
                        request_id=request_id,
                        max_new_tokens=incoming.max_new_tokens,
                        temperature=incoming.temperature,
                        system_prompt=SYSTEM_PROMPT,
                        rag_chunks=rag_chunks,
                    )
                )

                try:
                    model_output = await generation_task

                except asyncio.CancelledError:
                    log_event(
                        request_id,
                        "generating",
                        "Generation cancelled, client disconnected mid-generation",
                        chat_id=chat_id,
                        model_key=model_key,
                    )
                    generation_task = None
                    continue

                generation_task = None

                if model_output.status == "success":
                    current_stage = "saving_assistant_message"
                    assistant_message_record = None

                    try:
                        assistant_message_record = await save_chat_message(
                            chat_id=chat_id,
                            role="assistant",
                            content=model_output.text,
                            model_key=model_output.model_key,
                            request_id=request_id,
                            input_tokens=model_output.input_tokens,
                            output_tokens=model_output.output_tokens,
                            latency_ms=model_output.latency_ms,
                        )

                    except HTTPStatusError as e:
                        end_to_end_ms = elapsed_ms(request_start_time)

                        log_event(
                            request_id,
                            "saving_assistant_message",
                            f"Failed to save assistant message: {e}",
                            error_code="ASSISTANT_SAVE_FAILED",
                            chat_id=chat_id,
                            model_key=model_key,
                            latency_ms=end_to_end_ms,
                        )
                        record_error(
                            "saving_assistant_message",
                            "ASSISTANT_SAVE_FAILED",
                        )
                        incr(
                            "chat_request_error_count",
                            service=SERVICE_NAME,
                            stage="saving_assistant_message",
                            error_type=type(e).__name__,
                        )

                        event = ErrorEvent(
                            request_id=request_id,
                            message="Model generated a response, but failed to save assistant message.",
                            model_key=model_output.model_key,
                            latency_ms=model_output.latency_ms,
                            chat_id=chat_id,
                            error=f"API service returned {e.response.status_code}: {e.response.text}",
                            error_code="ASSISTANT_SAVE_FAILED",
                        )
                        await websocket.send_json(event.model_dump())
                        current_stage = "waiting_for_message"
                        continue

                    generated_title = await maybe_generate_title(
                        chat_id=chat_id,
                        user_message=incoming.message,
                        model_key=model_key,
                    )

                    end_to_end_ms = elapsed_ms(request_start_time)

                    observe_latency(
                        "end_to_end_latency_ms",
                        end_to_end_ms,
                        service=SERVICE_NAME,
                        model_key=model_key,
                        result="success",
                    )

                    log_event(
                        request_id,
                        "complete",
                        "Response generated and saved successfully",
                        chat_id=chat_id,
                        model_key=model_key,
                        extra={
                            "latency_ms": model_output.latency_ms,
                            "end_to_end_ms": end_to_end_ms,
                        },
                    )

                    log_event(
                        "chat_request_completed",
                        service=SERVICE_NAME,
                        request_id=request_id,
                        chat_id=chat_id,
                        model_key=model_key,
                        status="success",
                        latency_ms=end_to_end_ms,
                    )

                    response_event = BotResponseEvent(
                        request_id=request_id,
                        status="success",
                        message=model_output.text,
                        model_key=model_output.model_key,
                        input_tokens=model_output.input_tokens,
                        output_tokens=model_output.output_tokens,
                        latency_ms=model_output.latency_ms,
                        error=model_output.error,
                        chat_id=chat_id,
                        user_message_id=user_message_record["id"] if user_message_record else None,
                        assistant_message_id=assistant_message_record["id"] if assistant_message_record else None,
                        title=generated_title,
                    )
                    await websocket.send_json(response_event.model_dump())

                else:
                    end_to_end_ms = elapsed_ms(request_start_time)

                    observe_latency(
                        "end_to_end_latency_ms",
                        end_to_end_ms,
                        service=SERVICE_NAME,
                        model_key=model_key,
                        result="error",
                    )

                    log_event(
                        request_id,
                        "generating",
                        "Model generation failed",
                        error_code="GENERATION_FAILED",
                        chat_id=chat_id,
                        model_key=model_key,
                        latency_ms=end_to_end_ms,
                    )
                    record_error("generating", "GENERATION_FAILED")
                    incr(
                        "chat_request_error_count",
                        service=SERVICE_NAME,
                        stage="generating",
                        error_type="GENERATION_FAILED",
                    )

                    await websocket.send_json(
                        {
                            "type": "error",
                            "request_id": request_id,
                            "status": model_output.status,
                            "message": "Model generation failed.",
                            "model_key": model_output.model_key,
                            "latency_ms": model_output.latency_ms,
                            "chat_id": chat_id,
                            "error": model_output.error,
                            "error_code": "GENERATION_FAILED",
                        }
                    )

                current_stage = "waiting_for_message"

            except ValidationError as e:
                request_id = data.get("request_id", str(uuid.uuid4()))
                end_to_end_ms = elapsed_ms(request_start_time)

                observe_latency(
                    "end_to_end_latency_ms",
                    end_to_end_ms,
                    service=SERVICE_NAME,
                    model_key=model_key or "unknown",
                    result="error",
                )

                log_event(
                    request_id,
                    "validation",
                    f"Invalid WebSocket request format: {e}",
                    error_code="INVALID_REQUEST",
                    chat_id=chat_id,
                    model_key=model_key,
                    latency_ms=end_to_end_ms,
                )
                record_error("validation", "INVALID_REQUEST")
                incr(
                    "chat_request_error_count",
                    service=SERVICE_NAME,
                    stage="validation",
                    error_type=type(e).__name__,
                )

                event = ErrorEvent(
                    request_id=request_id,
                    message="Invalid WebSocket request format.",
                    error=str(e),
                    error_code="INVALID_REQUEST",
                    latency_ms=end_to_end_ms,
                )
                await websocket.send_json(event.model_dump())

            except Exception as e:
                request_id = data.get("request_id", str(uuid.uuid4()))
                end_to_end_ms = elapsed_ms(request_start_time)

                observe_latency(
                    "end_to_end_latency_ms",
                    end_to_end_ms,
                    service=SERVICE_NAME,
                    model_key=model_key or "unknown",
                    result="error",
                )

                log_event(
                    request_id,
                    current_stage,
                    f"Unexpected backend error: {e}",
                    error_code="INTERNAL_ERROR",
                    chat_id=chat_id,
                    model_key=model_key,
                    latency_ms=end_to_end_ms,
                )
                record_error(current_stage, "INTERNAL_ERROR")
                incr(
                    "chat_request_error_count",
                    service=SERVICE_NAME,
                    stage=current_stage,
                    error_type=type(e).__name__,
                )

                event = ErrorEvent(
                    request_id=request_id,
                    message="Unexpected backend error.",
                    error=str(e),
                    error_code="INTERNAL_ERROR",
                    latency_ms=end_to_end_ms,
                    chat_id=chat_id,
                    model_key=model_key,
                )
                await websocket.send_json(event.model_dump())

    except WebSocketDisconnect:
        record_disconnect(current_stage)
        incr(
            "websocket_disconnect_count",
            service=SERVICE_NAME,
            stage=current_stage,
        )

        log_event(
            None,
            current_stage,
            f"Client disconnected during stage: {current_stage}",
            chat_id=chat_id,
            model_key=model_key,
        )

        log_event(
            "websocket_disconnected",
            service=SERVICE_NAME,
            request_id=request_id,
            chat_id=chat_id,
            model_key=model_key,
            status="error",
            error_type="client_disconnected",
        )

        if generation_task and not generation_task.done():
            generation_task.cancel()
            log_event(
                None,
                "generating",
                "Cancelled in-progress generation task due to disconnect",
                chat_id=chat_id,
                model_key=model_key,
            )