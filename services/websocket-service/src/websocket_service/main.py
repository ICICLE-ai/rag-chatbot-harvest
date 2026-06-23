import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from websocket_service.llm import get_model_response, MODELS, DEFAULT_MODEL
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
    await websocket.accept() # accept connection

    # Get message, model, type and send response when user sends message
    try:
        while True:
            data = await websocket.receive_json()
            
            try:
                incoming = IncomingChatMessage(**data)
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
                    await websocket.send_json({
                        "type": "bot_response",
                        "request_id": request_id,
                        "status": model_output.status,
                        "message": model_output.text,
                        "model_key": model_output.model_key,
                        "input_tokens": model_output.input_tokens,
                        "output_tokens": model_output.output_tokens,
                        "latency_ms": model_output.latency_ms,
                        "error": model_output.error,
                    })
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