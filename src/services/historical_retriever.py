from functools import lru_cache
from pathlib import Path

import chromadb
from fastembed import TextEmbedding

BASE_DIR = Path(__file__).resolve().parents[2]
VECTOR_DB_PATH = BASE_DIR / "datasets" / "vector_db"
COLLECTION_NAME = "mozilla_bug_reports"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model() -> TextEmbedding:
        return TextEmbedding(model_name=EMBEDDING_MODEL, threads=1)


def embed_text(text: str) -> list[float]:
    # fastembed returns a generator of numpy arrays; take the first one
    return next(iter(_get_model().embed([text]))).tolist()


@lru_cache(maxsize=1)
def _get_collection():
    client = chromadb.PersistentClient(path=str(VECTOR_DB_PATH))
    return client.get_collection(name=COLLECTION_NAME)


def distance_to_similarity(distance: float) -> float:
    # Chroma default is squared L2 distance; for normalized vectors
    # cosine similarity = 1 - distance / 2
    return round(max(0.0, min(100.0, (1 - distance / 2) * 100)), 1)


def search_similar_chunks(query_text: str, n_results: int = 10) -> list[dict]:
    if not query_text or not query_text.strip():
        return []

    embedding = embed_text(query_text)
    results = _get_collection().query(
        query_embeddings=[embedding],
        n_results=n_results
    )

    hits = []
    for chunk_id, document, metadata, distance in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        metadata = metadata or {}
        hits.append({
            "chunk_id": chunk_id,
            "bug_id": str(metadata.get("bug_id", "unknown")),
            "summary": metadata.get("summary", ""),
            "status": metadata.get("status", ""),
            "resolution": metadata.get("resolution", ""),
            "component": metadata.get("component", ""),
            "text": document,
            "similarity": distance_to_similarity(distance)
        })

    return hits