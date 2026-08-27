from typing import List
import httpx
from . import config

def _icicle_headers(tapis_token: str = "") -> dict:
    token = tapis_token or config.TAPIS_JWT
    return {
        "X-Tapis-Token": token,
        "Content-Type": "application/json",
    }
async def embed_texts(
    texts: List[str],
    input_type: str = "document",
    tapis_token: str = "",
) -> List[List[float]]:
    
    payload = {
        "input": texts,
        "input_type": input_type,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            config.ICICLE_EMBEDDING_URL,
            headers=_icicle_headers(tapis_token),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

    return [item["embedding"] for item in data.get("data", [])]