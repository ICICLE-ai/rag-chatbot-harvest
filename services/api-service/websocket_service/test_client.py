import asyncio
import websockets
import json

async def test_chat():

    async with websockets.connect(
        "ws://127.0.0.1:8000/ws/chat",
        open_timeout=60,
        ping_interval=None
    ) as ws:

        await ws.send(json.dumps({
            "type": "user_message",
            "request_id": "test-001",
            "model_key": "gemma-3-4b",
            "message": "What crops grow well in Ohio?",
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