from typing import List, Dict, Any, Optional
import httpx
from . import config

DEFAULT_COLLECTION = "rag_documents"
UPSERT_BATCH_SIZE = 20
TIMEOUT = 120.0


def _headers(tapis_token: str = "") -> dict:
    token = tapis_token or config.TAPIS_JWT
    return {
        "X-Tapis-Token": token,
        "Content-Type": "application/json",
    }


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT)


async def ensure_collection(
    tapis_token: str = "",
    collection: str = DEFAULT_COLLECTION,
    vector_size: int = 1024,
    distance: str = "Cosine",
) -> Dict[str, Any]:
    payload = {
        "collection": collection,
        "vector_size": vector_size,
        "distance": distance,
        "embedding_model": config.EMBEDDING_MODEL,
    }
    async with _client() as client:
        response = await client.post(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/collections",
            headers=_headers(tapis_token),
            json=payload,
        )
        if response.status_code in (200, 201, 409):
            try:
                return response.json()
            except Exception:
                return {"status": "ok", "code": response.status_code}
        response.raise_for_status()
        return response.json()


async def upsert_points(
    points: List[Dict[str, Any]],
    tapis_token: str = "",
    collection: str = DEFAULT_COLLECTION,
) -> Dict[str, Any]:
    if not points:
        return {"upserted": 0}

    total_upserted = 0
    last_response: Dict[str, Any] = {}

    async with _client() as client:
        for i in range(0, len(points), UPSERT_BATCH_SIZE):
            batch = points[i:i + UPSERT_BATCH_SIZE]
            payload = {
                "collection": collection,
                "points": batch,
                "embedding_model": config.EMBEDDING_MODEL,
            }
            response = await client.post(
                f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}/points/upsert",
                headers=_headers(tapis_token),
                json=payload,
            )
            response.raise_for_status()
            last_response = response.json() if response.content else {}
            total_upserted += len(batch)

    last_response["upserted"] = total_upserted
    return last_response


async def search_points(
    query_embedding: List[float],
    top_k: int = 5,
    filter: Optional[Dict[str, Any]] = None,
    tapis_token: str = "",
    collection: str = DEFAULT_COLLECTION,
) -> List[Dict[str, Any]]:
    payload: Dict[str, Any] = {
        "collection": collection,
        "query_embedding": query_embedding,
        "top_k": top_k,
        "embedding_model": config.EMBEDDING_MODEL,
    }
    if filter:
        payload["filter"] = filter

    async with _client() as client:
        response = await client.post(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}/points/search",
            headers=_headers(tapis_token),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("results", data.get("points", []))