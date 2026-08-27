from typing import List, Dict, Any, Optional
import httpx
from . import config
from . import embedding

DEFAULT_COLLECTION = config.DEFAULT_COLLECTION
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
) -> None:
    payload = {
        "collection": collection,
        "vector_size": vector_size,
        "distance": distance,
        "embedding_model": config.EMBEDDING_MODEL_NAME,
    }
    async with _client() as client:
        response = await client.post(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/collections",
            headers=_headers(tapis_token),
            json=payload,
        )
        if response.status_code not in (200, 201, 409):
            response.raise_for_status()
async def store_chunks(
    chunks: List[str],
    user_id: str,
    doc_id: str,
    topic: Optional[str] = None,
    tapis_token: str = "",
    collection: str = DEFAULT_COLLECTION,
) -> Dict[str, Any]:
    if not chunks:
        return {"stored": 0}

    print(f"[STORE] Embedding {len(chunks)} chunks...", flush=True)
    vectors = await embedding.embed_texts(
        chunks, input_type="document", tapis_token=tapis_token
    )
    print(f"[STORE] Got {len(vectors)} vectors", flush=True)

    points = []
    for i, (text, vec) in enumerate(zip(chunks, vectors)):
        payload = {
            "text": text,
            "user_id": user_id,
            "doc_id": doc_id,
            "chunk_index": i,
        }
        if topic:
            payload["topic"] = topic
        points.append({
            "id": f"{user_id}_{doc_id}_{i}",
            "vector": vec,
            "payload": payload,
        })

    total_stored = 0
    async with _client() as client:
        for i in range(0, len(points), UPSERT_BATCH_SIZE):
            batch = points[i:i + UPSERT_BATCH_SIZE]
            body = {
                "collection": collection,
                "embedding_model": config.EMBEDDING_MODEL_NAME,
                "points": batch,
            }
            print(f"[STORE] Upserting batch {i // UPSERT_BATCH_SIZE + 1} ({len(batch)} points)...", flush=True)
            response = await client.post(
                f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}/points/upsert",
                headers=_headers(tapis_token),
                json=body,
            )
            response.raise_for_status()
            total_stored += len(batch)

    print(f"[STORE] Stored {total_stored} points total", flush=True)
    return {"stored": total_stored}


async def search(
    query: str,
    user_id: str,
    topic: Optional[str] = None,
    top_k: int = 5,
    tapis_token: str = "",
    collection: str = DEFAULT_COLLECTION,
) -> List[Dict[str, Any]]:
    print(f"[SEARCH] Query: {query!r} user={user_id} topic={topic} top_k={top_k}", flush=True)

    vectors = await embedding.embed_texts(
        [query], input_type="query", tapis_token=tapis_token
    )
    if not vectors:
        return []
    query_vector = vectors[0]

    filter_dict: Dict[str, Any] = {"user_id": user_id}
    if topic:
        filter_dict["topic"] = topic

    body = {
        "collection": collection,
        "embedding_model": config.EMBEDDING_MODEL_NAME,
        "query_embedding": query_vector,
        "top_k": top_k,
        "filter": filter_dict,
    }

    async with _client() as client:
        response = await client.post(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}/points/search",
            headers=_headers(tapis_token),
            json=body,
        )
        response.raise_for_status()
        data = response.json()

    raw_results = data.get("results", data.get("points", []))

    results = []
    for r in raw_results:
        payload = r.get("payload", {})
        score = r.get("score", 0.0)
        if score < config.MIN_SCORE:
            continue
        doc_id_raw = payload.get("doc_id", "")
        doc_id_int = int(doc_id_raw) if str(doc_id_raw).isdigit() else None
        results.append({
            "text": payload.get("text", ""),
            "score": score,
            "doc_id": doc_id_int,
        })
    return results


async def delete_collection(
    collection: str,
    tapis_token: str = "",
) -> Dict[str, Any]:
    async with _client() as client:
        response = await client.delete(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}",
            headers=_headers(tapis_token),
        )
        response.raise_for_status()
        try:
            return response.json()
        except Exception:
            return {"deleted": True}
