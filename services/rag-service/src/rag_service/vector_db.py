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

    stored = 0
    async with _client() as client:
        for i, (text, vec) in enumerate(zip(chunks, vectors)):
            payload = {
                "embedding": vec,
                "collection": collection,
                "chunks": [text],
                "embedding_model": config.EMBEDDING_MODEL_NAME,
                "metadata": {
                    "user_id": user_id,
                    "doc_id": doc_id,
                    "chunk_index": i,
                },
            }
            if topic:
                payload["topic"] = topic

            response = await client.post(
                f"{config.ICICLE_VECTOR_DB_URL}/v1/embeddings",
                headers=_headers(tapis_token),
                json=payload,
            )
            response.raise_for_status()
            stored += 1
            if stored % 10 == 0:
                print(f"[STORE] Stored {stored}/{len(chunks)}...", flush=True)

    print(f"[STORE] Stored {stored} chunks total", flush=True)
    return {"stored": stored}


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

    payload: Dict[str, Any] = {
        "query_embedding": query_vector,
        "collection": collection,
        "top_k": top_k,
        "filter": {"conditions": {"user_id": user_id}},
    }
    if topic:
        payload["topic"] = topic

    async with _client() as client:
        response = await client.post(
            f"{config.ICICLE_VECTOR_DB_URL}/v1/retrieve",
            headers=_headers(tapis_token),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

    raw_results = data.get("results", [])

    results = []
    for r in raw_results:
        metadata = r.get("metadata", {}) or {}
        score = r.get("score", 0.0)
        if score < config.MIN_SCORE:
            continue
        chunks_list = r.get("chunks", [])
        text = chunks_list[0] if chunks_list else ""
        doc_id_raw = metadata.get("doc_id", "")
        doc_id_int = int(doc_id_raw) if str(doc_id_raw).isdigit() else None
        results.append({
            "text": text,
            "score": score,
            "doc_id": doc_id_int,
        })
    return results


async def ensure_collection(*args, **kwargs) -> None:
    # ICICLE auto-creates collections on first store, no-op
    return None