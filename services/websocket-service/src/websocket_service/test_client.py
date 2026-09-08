import asyncio
import websockets
import json

async def test_chat():

    async with websockets.connect(
        "ws://127.0.0.1:18001/ws/chat",
        open_timeout=60,
        ping_interval=None
    ) as ws:

        await ws.send(json.dumps({
            "type": "user_message",
            "request_id": "demo-001",
            "chat_id": None,
            "model_key": "llama-3.2-3b",
            "message": "What is a pH level?",
            "max_new_tokens": 40,
            "temperature": 0.7
        }))
        
    
        while True:
            response = await ws.recv()
            data = json.loads(response)

            print(json.dumps(data, indent=2))

            if data.get("type") == "bot_response":
                break

asyncio.run(test_chat())
