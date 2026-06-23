import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from backend.llm import get_model_response, MODELS
from backend.llm import get_model_response, MODELS, DEFAULT_MODEL
from backend.schemas import ModelInput, ChatMessage

app = FastAPI()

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
            request_id = data.get("request_id", str(uuid.uuid4()))
            model_key = data.get("model_key", data.get("model", DEFAULT_MODEL))
            user_message = data.get("message", "")

            if not user_message.strip():
                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "status": "error",
                    "message": "Empty user message.",
                })
                continue
            
            await websocket.send_json({
                "type": "state",
                "request_id": request_id,
                "state":"loading_model",
                "message": "Loading model...",
            })
            
            model_input = ModelInput(
                model_key=model_key,
                messages=[
                    ChatMessage(
                        role="system",
                        content="You are a helpful agricultural extension chatbot.",
                    ),
                    ChatMessage(
                        role="user",
                        content=user_message,
                    ),
                ],
                max_new_tokens=data.get("max_new_tokens", 40),
                temperature=data.get("temperature", 0.7),
                request_id=request_id,
            )
            
            await websocket.send_json({
                "type": "state",
                "request_id": request_id,
                "state": "thinking",
                "message": "Thinking...",
            })
            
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

            
    except WebSocketDisconnect:
        print("Client disconnected")