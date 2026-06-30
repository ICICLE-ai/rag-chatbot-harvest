import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from websocket_service.llm import get_model_response, MODELS, DEFAULT_MODEL
from websocket_service.websocket_auth import verify_token

from websocket_service.schemas import (
    ModelInput,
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
from websocket_service.api_client import save_chat_message, ensure_chat_id

app = FastAPI(title="Extension Bot Websocket Service")
app.include_router(health_router)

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
    
# chat endpoint
@app.websocket("/ws/chat") 

# Runs whenever client connects 
async def chat_websocket(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="No token provided")
        return
    try:
        verify_token(token)
    except ValueError as e:
        await websocket.close(code=1008, reason=str(e))
        return

    await websocket.accept() # accept connection

    # Get message, model, type and send response when user sends message
    try:
        while True:
            data = await websocket.receive_json()
            
            try:
                incoming = IncomingChatMessage(**data)
                chat_id = incoming.chat_id
                request_id = incoming.request_id or str(uuid.uuid4())
                model_key = incoming.model_key or DEFAULT_MODEL
                
                print("Received model_key:", model_key)
                print("Type of model_key:", type(model_key))
            
                if not incoming.message.strip():
                    event = ErrorEvent(
                            request_id=request_id,
                            message="Empty user message.",
                            model_key=model_key,
                            error="Message cannot be empty.",)
                    
                    await websocket.send_json(
                        event.model_dump())
                    continue
                
                user_message_record = None

                chat_id = await ensure_chat_id(
                chat_id=incoming.chat_id,
                user_id=incoming.user_id,
                selected_model=incoming.model_key,
                first_message=incoming.message,
                )
                
                try:
                    user_message_record = await save_chat_message(
                    chat_id=chat_id,
                    role="user",
                    content=incoming.message,
                    model_key=model_key,
                    request_id=request_id,
                    )
                
                except HTTPStatusError as e:
                    event = ErrorEvent(
                        request_id=request_id,
                        message="Failed to save user message.",
                        model_key=model_key,
                        chat_id=chat_id,
                        error=f"API service returned {e.response.status_code}: {e.response.text}",
                    )
                    await websocket.send_json(event.model_dump())
                    continue
    
                ack_event = ServerAckEvent(
                    request_id=request_id,
                    message="Message received."
                )
                await websocket.send_json(ack_event.model_dump())
                
                loading_event = StateEvent(
                    request_id=request_id,
                    state = "loading_model",
                    message="Loading model..."
                )
                await websocket.send_json(loading_event.model_dump())
                
                model_input = ModelInput(
                    model_key=model_key,
                    messages=[
                        ChatMessage(
                            role="system",
                            content="You are a helpful agricultural extension chatbot.",
                        ),
                        ChatMessage(
                            role="user",
                            content=incoming.message,
                        ),
                    ],
                    max_new_tokens=incoming.max_new_tokens,
                    temperature=incoming.temperature,
                    request_id=request_id,
                )
                
                thinking_event = StateEvent(
                    request_id=request_id,
                    state="thinking",
                    message="Thinking...",
                )
                
                await websocket.send_json(thinking_event.model_dump())
                
                model_output = await get_model_response(model_input)
                
                if model_output.status == "success":
                    assistant_message_record = None
                    if chat_id is not None:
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
                            event = ErrorEvent(
                                request_id=request_id,
                                message="Model generated a response, but failed to save assistant message.",
                                model_key=model_output.model_key,
                                latency_ms=model_output.latency_ms,
                                chat_id=chat_id,
                                error=f"API service returned {e.response.status_code}: {e.response.text}",
                            )
                            await websocket.send_json(event.model_dump())
                            continue
                    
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
                    )
                    
                    await websocket.send_json(response_event.model_dump())
                
                else:
                    await websocket.send_json({
                        "type": "error",
                        "request_id": request_id,
                        "status": model_output.status,
                        "message": "Model generation failed.",
                        "model_key": model_output.model_key,
                        "latency_ms": model_output.latency_ms,
                        "error": model_output.error,
                    })
            
            except ValidationError as e:
                request_id = data.get("request_id", str(uuid.uuid4()))

                event = ErrorEvent(
                    request_id=request_id,
                    message="Invalid WebSocket request format.",
                    error=str(e),
                )
                await websocket.send_json(event.model_dump())

            except Exception as e:
                request_id = data.get("request_id", str(uuid.uuid4()))

                event = ErrorEvent(
                    request_id=request_id,
                    message="Unexpected backend error.",
                    error=str(e),
                )
                await websocket.send_json(event.model_dump())

            
    except WebSocketDisconnect:
        print("Client disconnected")