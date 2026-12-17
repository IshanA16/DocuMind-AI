import os
from dotenv import load_dotenv
from uuid import uuid4
from qdrant_client import QdrantClient, models
from embedding_engine import generate_embeddings
from security import verify_session_token

load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

if QDRANT_URL and QDRANT_API_KEY:
    client = QdrantClient(
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY
    )
else:
    client = QdrantClient(path="./qdrant_data")

COLLECTION = "documents"

if not client.collection_exists("documents"):
    client.create_collection(
        collection_name="documents",
        vectors_config=models.VectorParams(
            size=384,
            distance=models.Distance.COSINE
        )
    )

if QDRANT_URL and QDRANT_API_KEY:
    client.create_payload_index(
        collection_name="documents",
        field_name="document_id",
        field_schema="keyword",
        wait=True
    )


def store_chunks(chunks, filename, token_hash):
    document_id = str(uuid4())
    embeddings = generate_embeddings(chunks)

    points = [
        models.PointStruct(
            id=str(uuid4()),
            vector=embedding,
            payload={
                "text": chunk,
                "filename": filename,
                "document_id": document_id,
                "chunk_index": i,
                "token_hash": token_hash
            }
        )
        for i, (chunk, embedding) in enumerate(
            zip(chunks, embeddings)
        )
    ]

    client.upsert(
        collection_name=COLLECTION,
        points=points
    )

    return document_id


def search_documents(query, document_id, limit=3):
    embedding = generate_embeddings([query])[0]

    results = client.query_points(
        collection_name=COLLECTION,
        query=embedding,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(
                        value=document_id
                    )
                )
            ]
        ),
        limit=limit
    ).points

    return [
        {
            "text": result.payload["text"],
            "filename": result.payload["filename"],
            "chunk_index": result.payload["chunk_index"],
            "score": result.score
        }
        for result in results
    ]


def get_document_chunks(document_id):

    results = []
    offset = None

    while True:
        points, offset = client.scroll(
            collection_name="documents",
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(
                            value=document_id
                        )
                    )
                ]
            ),
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for point in points:
            results.append({
                "text": point.payload["text"],
                "filename": point.payload["filename"],
                "chunk_index": point.payload["chunk_index"]
            })

        if offset is None:
            break

    return sorted(
        results,
        key=lambda item: item["chunk_index"]
    )


def verify_document_access(document_id, token):

    points, _ = client.scroll(
        collection_name="documents",
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(
                        value=document_id
                    )
                )
            ]
        ),
        limit=1,
        with_payload=True,
        with_vectors=False
    )

    if not points:
        return False

    stored_hash = points[0].payload.get("token_hash")

    if not stored_hash or not token:
        return False

    return verify_session_token(token, stored_hash)
