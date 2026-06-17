import asyncio
import websockets
import json

async def test_chat():

    async with websockets.connect(
        "ws://127.0.0.1:8000/ws/chat"
    ) as ws:

        await ws.send(
            json.dumps({
                "type": "user_message",
                "message": "What's the best pH level for my soil?",
                "model": "Gemma 2"
            })
        )

        response = await ws.recv()

        print(response)

asyncio.run(test_chat())