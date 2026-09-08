from typing import List, Optional
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from . import chunking
from . import vector_db
from . import config



app = FastAPI(title="RAG Service", version="0.1.0")


# Request / response models
class IndexRequest(BaseModel):
    """Body for POST /index — uploading a document to be indexed."""
    text: str
    user_id: int
    doc_id: int
    state: Optional[str] = None


class RetrieveRequest(BaseModel):
    """Body for POST /retrieve — asking a question."""
    query: str
    user_id: int
    state: Optional[str] = None
    top_k: Optional[int] = None


class RetrievedChunk(BaseModel):
    """Shape of one result item returned by /retrieve."""
    text: str
    score: float
    doc_id: Optional[int] = None


class RetrieveResponse(BaseModel):
    chunks: List[RetrievedChunk]


# Endpoints
@app.get("/health")
async def health():
    """Liveness probe."""
    return {"status": "ok"}


@app.post("/index")
async def index_document(req: IndexRequest, request: Request):
    tapis_token = request.headers.get("X-Tapis-Token", "")
    """
    Chunk → store.
    The vector service embeds chunks internally, so we just send text.
    """
    # Step 1: Chunk the document into ~512-token pieces.
    chunks = chunking.chunk_text(req.text)
    if not chunks:
        raise HTTPException(status_code=400, detail="No text to index.")

    # Step 2: Send chunks to the vector service. It handles embedding
    # and storage in one call.
    try:
        await vector_db.ensure_collection(tapis_token=tapis_token)
        await vector_db.store_chunks(
            chunks=chunks,
            user_id=str(req.user_id),
            doc_id=str(req.doc_id),
            topic=req.state,
            tapis_token=tapis_token,
        )
    except Exception as e:
        print(f"[ERROR] Storage failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=502,
            detail=f"Storage failed: {e}",
    )

    return {"indexed_chunks": len(chunks)}


@app.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(req: RetrieveRequest,request: Request):
    tapis_token = request.headers.get("X-Tapis-Token", "")
    print(f"[DEBUG] Retrieve tapis_token present: {bool(tapis_token)}, length: {len(tapis_token)}")
    """
    Send the query text to the vector service — it embeds and
    searches in one call — and return the top-k chunks.
    """
    try:
        results = await vector_db.search(
            query=req.query,
            user_id=str(req.user_id),
            topic=req.state,
            top_k=req.top_k or config.TOP_K,
            tapis_token=tapis_token,

        )
    except Exception as e:
        print(f"[ERROR] Search failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=502,
            detail=f"Search failed: {e}",
        )

    return RetrieveResponse(
        chunks=[RetrievedChunk(**r) for r in results]
    )


@app.delete("/collections/{collection}")
async def delete_collection(collection: str):
    """Wipe an entire collection — useful for testing."""
    try:
        await vector_db.delete_collection(collection=collection)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Delete failed: {e}",
        )
    return {"deleted": True, "collection": collection}