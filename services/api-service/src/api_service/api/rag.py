from typing import List, Optional
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from api_service import rag_client

router = APIRouter(prefix="/rag", tags=["rag"])

class RetrieveContextRequest(BaseModel):
    """Body for POST /rag/retrieve — called by websocket per chat message."""
    query: str
    user_id: int
    state: Optional[str] = None
    top_k: Optional[int] = None


class RetrievedChunk(BaseModel):
    """One chunk returned by retrieval."""
    text: str
    score: float
    doc_id: Optional[int] = None


class RetrieveContextResponse(BaseModel):
    """Full response — a list of chunks (possibly empty)."""
    chunks: List[RetrievedChunk]

@router.post("/retrieve", response_model=RetrieveContextResponse)
async def retrieve_context(req: RetrieveContextRequest,request: Request):
    tapis_token = request.headers.get("X-Tapis-Token", "")
    print(f"[DEBUG] rag.py retrieve tapis_token present: {bool(tapis_token)}, length: {len(tapis_token)}")
    try:
        chunks = await rag_client.retrieve_chunks(
            query=req.query,
            user_id=req.user_id,
            state=req.state,
            top_k=req.top_k,
            tapis_token=tapis_token,
        )
    except Exception as e:
        print(f"[RAG RETRIEVE ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=502,
            detail=f"Retrieval failed: {e}",
        )

    return RetrieveContextResponse(
        chunks=[RetrievedChunk(**c) for c in chunks]
    )