import os
from typing import List, Dict, Any, Optional

import httpx

RAG_SERVICE_URL = os.getenv("RAG_SERVICE_URL", "http://localhost:8003")


async def index_document(
    text: str,
    user_id: int,
    doc_id: int,
    state: Optional[str] = None,
    tapis_token: str = "",
) -> Dict[str, Any]:
    """..."""
    payload = {
        "text": text,
        "user_id": user_id,
        "doc_id": doc_id,
        "state": state,
    }
    url = f"{RAG_SERVICE_URL}/index"

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            url,
            json=payload,
            headers={"X-Tapis-Token": tapis_token},
        )
        response.raise_for_status()
        return response.json()

async def retrieve_chunks(
    query: str,
    user_id: int,
    state: Optional[str] = None,
    top_k: Optional[int] = None,
    tapis_token: str = "",
) -> List[Dict[str, Any]]:

    payload = {
        "query": query,
        "user_id": user_id,
        "state": state,
        "top_k": top_k,
    }

    url = f"{RAG_SERVICE_URL}/retrieve"

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            url,
            json=payload,
            headers={"X-Tapis-Token": tapis_token},
        )
        response.raise_for_status()
        data = response.json()


    return data.get("chunks", [])

async def delete_collection(collection: str) -> Dict[str, Any]:
    """
    Wipe an entire collection from the vector DB.
    Used for testing/cleanup, not part of normal user flows.
    """
    url = f"{RAG_SERVICE_URL}/collections/{collection}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.delete(url)
        response.raise_for_status()
        return response.json()