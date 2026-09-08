import os
from pathlib import Path
from typing import Optional
from sqlmodel import Session
from api_service.db.database import get_session
from api_service import rag_client
from api_service.db.crud import create_document
from api_service.db.crud import mark_document_embedded
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Request

router = APIRouter(prefix="/documents", tags=["documents"])

# Where uploaded files land on disk. Env-overridable for prod.
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./uploaded_docs"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def extract_text(filepath: Path, filetype: str) -> str:
    """
    Read the file's text content. Handles PDF, TXT, and MD for now.
    Anything else raises an error.
    """
    if filetype == "pdf":
        try:
            import pymupdf  
        except ImportError:
            # Older versions expose it as `fitz`
            import fitz as pymupdf

        text_parts = []
        with pymupdf.open(filepath) as doc:
            for page in doc:
                text_parts.append(page.get_text())
        return "\n".join(text_parts)

    elif filetype in ("txt", "md"):
        return filepath.read_text(encoding="utf-8", errors="ignore")

    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {filetype}. Only pdf, txt, md are supported.",
        )
    
@router.post("/upload")
async def upload_document(
    request: Request,
    user_id: int = Form(...),
    state: Optional[str] = Form(None),
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
):
    tapis_token = request.headers.get("X-Tapis-Token", "")
    if not tapis_token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            tapis_token = auth[7:]
    filepath = UPLOAD_DIR / file.filename
    with open(filepath, "wb") as f:
        contents = await file.read()
        f.write(contents)

    # Step 2: Figure out its type from the extension.
    filetype = filepath.suffix.lower().lstrip(".")  # "pdf", "txt", "md"

    # Step 3: Extract text (simple version — just PDFs/txt/md).
    text = extract_text(filepath, filetype)
    if not text.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from file.",
        )

    # Step 4: Create the DB record.
    doc = create_document(
        session=session,
        user_id=user_id,
        filename=file.filename,
        filepath=str(filepath),
        filetype=filetype,
        state=state,
    )

    # Step 5: Send text to rag-service for chunking + embedding + storage.
    try:
        await rag_client.index_document(
            text=text,
            user_id=user_id,
            doc_id=doc.id,
            state=state,
            tapis_token=tapis_token,
        )
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Indexing failed: {e}",
        )

    # Step 6: Mark it as embedded in the DB.
    doc = mark_document_embedded(session, doc.id)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filetype": doc.filetype,
        "state": doc.state,
        "embedded": doc.embedded,
        "uploaded_at": doc.uploaded_at,
    }