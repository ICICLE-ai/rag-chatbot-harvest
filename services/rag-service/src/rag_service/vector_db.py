from typing import List, Dict, Any, Optional
import httpx
from . import config
from . import embedding
import asyncio
import time

async def store_chunks(
    chunks: List[str],
    user_id: str,
    doc_id: str,
    topic: Optional[str] = None,
    collection: str = None,
    tapis_token: str = "",
) -> List[Dict[str, Any]]:
    """
    Embed each chunk via the ICICLE embedding service, then store
    each (vector, chunk) pair in the vector DB.
    """
    if collection is None:
        collection = config.DEFAULT_COLLECTION

    # Time the embedding
    t1 = time.time()
    vectors = await embedding.embed_texts(chunks, input_type="document", tapis_token=tapis_token)
    t_embed = time.time() - t1
    print(f"[PERF] Embedding {len(chunks)} chunks took {t_embed:.2f}s")

    vectors = await embedding.embed_texts(chunks, input_type="document",tapis_token=tapis_token)

    if len(vectors) != len(chunks):
        raise RuntimeError(
            f"Embedding mismatch: got {len(vectors)} vectors for {len(chunks)} chunks"
        )

    stored = []
    url = f"{config.ICICLE_VECTOR_DB_URL}/v1/embeddings"
    # Time the storage
    t2 = time.time()

    async def store_one(client, chunk_text, vector):
        payload = {
            "collection": collection,
            "embedding_model": "Qwen/Qwen3-Embedding-0.6B-GGUF",
            "embedding": vector,
            "topic": topic or "default",
            "chunks": [chunk_text],
            "metadata": {
                 "user_id": user_id,
                 "doc_id": doc_id,
                },
            }
        print(f"[DEBUG] sending metadata: {payload['metadata']}")

        response = await client.post(
            url,
            headers=embedding._icicle_headers(tapis_token),
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    async with httpx.AsyncClient(timeout=60.0) as client:
        stored = await asyncio.gather(
            *[store_one(client, ct, v) for ct, v in zip(chunks, vectors)]
        )
    t_storage = time.time() - t2
    print(f"[PERF] Storing {len(chunks)} chunks took {t_storage:.2f}s")
    return stored


async def search(
    query: str,
    user_id: str,
    topic: Optional[str] = None,
    collection: str = None,
    top_k: int = None,
    use_mmr: bool = True,
    min_score: float = 0.5,
    tapis_token: str = "",
) -> List[Dict[str, Any]]:
    """Embed the query, then hit /v1/retrieve for top-k similar chunks.
    Filters out chunks below `min_score` (default 0.5) — negative or very
    low scores mean the vector service found nothing genuinely relevant.
    """
    if collection is None:
        collection = config.DEFAULT_COLLECTION
    if top_k is None:
        top_k = config.TOP_K

    vectors = await embedding.embed_texts([query], input_type="query", tapis_token=tapis_token)
    if not vectors:
        raise RuntimeError("Embedding returned no vector for query")

    payload = {
        "collection": collection,
        "query_embedding": vectors[0],
        "topic": topic or "default",
        "top_k": top_k,
    }

    url = f"{config.ICICLE_VECTOR_DB_URL}/v1/retrieve"

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=embedding._icicle_headers(tapis_token), json=payload)
        response.raise_for_status()
        data = response.json()

    results = []
    for hit in data.get("results", []):
        score = hit.get("score", 0.0)
        if score < min_score:
            continue  # skip weak matches — likely irrelevant
        chunk_texts = hit.get("chunks", [])
        text = chunk_texts[0] if chunk_texts else ""
        results.append({
            "text": text,
            "score": score,
            "doc_id": hit.get("metadata", {}).get("doc_id"),
        })
    return results


async def delete_collection(collection: str = None,tapis_token: str = "") -> None:
    """Wipe an entire collection (mostly for testing/cleanup)."""
    if collection is None:
        collection = config.DEFAULT_COLLECTION

    url = f"{config.ICICLE_VECTOR_DB_URL}/v1/collections/{collection}/delete"

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=embedding._icicle_headers(tapis_token))
        response.raise_for_status()