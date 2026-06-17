from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from backend.llm import get_model_response

app = FastAPI()

# WebSocket endpoint
@app.websocket("/ws/chat") 

# Runs whenever client connects 
async def chat_websocket(websocket: WebSocket):
    await websocket.accept() # accept connection

    # Get message, model, type and send response when user sends message
    try:
        while True:
            data = await websocket.receive_json()

            user_message = data.get("message", "")
            model = data.get("model", "llama-3.2-1b")

            try: 
                answer = await get_model_response(user_message)
                response = {
                    "type": "bot_response",
                    "message": answer,
                    "status": "success"
                }
            except Exception as e:
                response = {
                    "type": "bot_response",
                    "message": f'Model error: {str(e)}',
                    "status": "failed"
                }

            await websocket.send_json(response) # convert to JSON before sending it to WebSocket

    except WebSocketDisconnect:
        print("Client disconnected")