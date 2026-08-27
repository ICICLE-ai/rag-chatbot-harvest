from typing import List
import asyncio
import httpx
from . import config

BATCH_SIZE = 20
TIMEOUT = 120.0


def _icicle_headers(tapis_token: str = "") -> dict:
    token = tapis_token or config.TAPIS_JWT
    return {
        "X-Tapis-Token": token,
        "Content-Type": "application/json",
    }


async def _embed_batch(
    client: httpx.AsyncClient,
    batch: List[str],
    input_type: str,
    tapis_token: str,
) -> List[List[float]]:
    payload = {
        "input": batch,
        "input_type": input_type,
    }
    response = await client.post(
        config.ICICLE_EMBEDDING_URL,
        headers=_icicle_headers(tapis_token),
        json=payload,
    )
    response.raise_for_status()
    data = response.json()
    return [item["embedding"] for item in data.get("data", [])]


async def embed_texts(
    texts: List[str],
    input_type: str = "document",
    tapis_token: str = "",
) -> List[List[float]]:
    if not texts:
        return []

    embeddings: List[List[float]] = []

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i:i + BATCH_SIZE]
            batch_embeddings = await _embed_batch(
                client, batch, input_type, tapis_token
            )
            embeddings.extend(batch_embeddings)

    return embeddings