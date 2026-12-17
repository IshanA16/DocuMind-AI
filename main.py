
from security import generate_session_token, hash_session_token
from vector_store import (
    verify_document_access,
    store_chunks,
    search_documents,
    get_document_chunks
)
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal
from document_processor import extract_text
from text_chunker import chunk_text
from llm_engine import generate_answer
from fastapi.middleware.cors import CORSMiddleware
from query_rewritter import rewrite_query
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import logging
import os


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("documind")


app = FastAPI(
    title="DocuMind AI",
    description="AI-powered Document Intelligence Platform",
    version="1.0.0"
)


allowed_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173"
).split(",")


limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in allowed_origins
        if origin.strip()
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)


@app.get("/")
def home():
    return {
        "message": "Welcome to DocuMind AI",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/upload")
@limiter.limit("5/minute")
async def upload_document(
    request: Request,
    file: UploadFile = File(...)
):
    content = await file.read(10 * 1024 * 1024 + 1)

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Maximum file size is 10 MB"
        )

    try:
        text = extract_text(content, file.filename or "")

        if not text.strip():
            raise ValueError("No readable text found")

        chunks = chunk_text(text)

        if len(chunks) > 500:
            raise HTTPException(
                status_code=400,
                detail="Document exceeds the maximum allowed chunks."
            )

        session_token = generate_session_token()
        token_hash = hash_session_token(session_token)

        document_id = store_chunks(
            chunks,
            file.filename,
            token_hash
        )

        return {
            "filename": file.filename,
            "status": "success",
            "characters": len(text),
            "word_count": len(text.split()),
            "total_chunks": len(chunks),
            "document_id": document_id,
            "session_token": session_token
        }

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid or unsupported document."
        )

    except Exception:
        logger.exception("Document processing failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to process the document."
        )


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_id: str = Field(min_length=1, max_length=100)
    session_token: str = Field(min_length=1, max_length=200)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=6
    )


@app.post("/search")
@limiter.limit("15/minute")
async def search(request: Request, payload: SearchRequest):

    if not verify_document_access(
        payload.document_id,
        payload.session_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    results = search_documents(
        payload.query,
        payload.document_id
    )

    return {
        "query": payload.query,
        "results": results
    }


@app.post("/ask")
@limiter.limit("10/minute")
async def ask(request: Request, payload: SearchRequest):

    if not verify_document_access(
        payload.document_id,
        payload.session_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    rewritten_query = rewrite_query(
        payload.query,
        payload.history
    )

    summary_keywords = [
        "summarize the document",
        "summarise the document",
        "summary of the document",
        "entire document",
        "whole document",
        "document overview",
        "summarize this document",
        "summarise this document"
    ]

    is_summary = any(
        keyword in rewritten_query.lower()
        for keyword in summary_keywords
    )

    if is_summary:
        results = get_document_chunks(
            payload.document_id
        )

        retrieval_mode = "full_document"

        if sum(len(r["text"]) for r in results) > 24000:
            raise HTTPException(
                status_code=400,
                detail="Document is too large for a complete summary."
            )

    else:
        results = search_documents(
            rewritten_query,
            payload.document_id,
            limit=5
        )

        retrieval_mode = "semantic_search"

    answer = generate_answer(
        rewritten_query,
        results
    )

    return {
        "query": payload.query,
        "rewritten_query": rewritten_query,
        "retrieval_mode": retrieval_mode,
        "answer": answer,
        "sources": results
    }