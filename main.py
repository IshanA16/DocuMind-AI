from security import generate_session_token, hash_session_token
from vector_store import verify_document_access
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from document_processor import extract_text
from text_chunker import chunk_text
from vector_store import (
    store_chunks,
    search_documents,
    get_document_chunks
)
import traceback
from llm_engine import generate_answer
from fastapi.middleware.cors import CORSMiddleware
from query_rewritter import rewrite_query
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
async def upload_document(file: UploadFile = File(...)):
    content = await file.read(10 * 1024 * 1024 + 1)

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "Maximum file size is 10 MB")

    try:
        text = extract_text(content, file.filename or "")

        if not text.strip():
            raise ValueError("No readable text found")

        chunks = chunk_text(text)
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
            "preview": text[:500],
            "total_chunks": len(chunks),
            "document_id": document_id,
            "chunks": chunks,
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
    content: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_id: str = Field(min_length=1, max_length=100)
    session_token: str = Field(min_length=1, max_length=200)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=6
    )


@app.post("/search")
def search(request: SearchRequest):
    if not verify_document_access(
        request.document_id,
        request.session_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )
    results = search_documents(
        request.query,
        request.document_id
    )

    return {
        "query": request.query,
        "results": results
    }



@app.post("/ask")
def ask(request: SearchRequest):
    if not verify_document_access(
        request.document_id,
        request.session_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    rewritten_query = rewrite_query(
        request.query,
        request.history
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
            request.document_id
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
            request.document_id,
            limit=5
        )

        retrieval_mode = "semantic_search"

    answer = generate_answer(
        rewritten_query,
        results
    )

    return {
        "query": request.query,
        "rewritten_query": rewritten_query,
        "retrieval_mode": retrieval_mode,
        "answer": answer,
        "sources": results
    }

