import os
import httpx
from dotenv import load_dotenv

load_dotenv()

TAPIS_BASE_URL = os.getenv("TAPIS_BASE_URL", "https://icicleai.tapis.io")


async def verify_token(access_token: str) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            f"{TAPIS_BASE_URL}/v3/oauth2/userinfo",
            headers={"X-Tapis-Token": access_token},
        )
    if response.status_code != 200:
        raise ValueError("Invalid or expired token")
    data = response.json()
    return data.get("result", data)