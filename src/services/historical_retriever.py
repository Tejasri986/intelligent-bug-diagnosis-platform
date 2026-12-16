
from functools import lru_cache
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
VECTOR_DB_PATH = BASE_DIR / "datasets" / "vector_db"

COLLECTION_NAME = "mozilla_bug_reports"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def _get_collection():
    import chromadb

    client = chromadb.PersistentClient(
        path=str(VECTOR_DB_PATH)
    )

    return client.get_collection(
        name=COLLECTION_NAME
    )


def distance_to_similarity(distance: float) -> float:
    return round(
        max(0.0, min(100.0, (1 - distance / 2) * 100)),
        1
    )


def search_similar_chunks(
    query_text: str,
    n_results: int = 10
) -> list[dict]:

    if not query_text or not query_text.strip():
        return []

    collection = _get_collection()

    # Check how many records actually exist
    total_records = collection.count()

    if total_records == 0:
        return []

    # Never request more records than available
    n_results = min(n_results, total_records)

    # Generate query embedding
    embedding = _get_model().encode(query_text).tolist()

    # Search historical bug reports
    results = collection.query(
        query_embeddings=[embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"]
    )

    hits = []

    ids = results.get("ids") or [[]]
    documents = results.get("documents") or [[]]
    metadatas = results.get("metadatas") or [[]]
    distances = results.get("distances") or [[]]

    if not ids or not ids[0]:
        return []

    for chunk_id, document, metadata, distance in zip(
        ids[0],
        documents[0],
        metadatas[0],
        distances[0]
    ):
        metadata = metadata or {}

        hits.append({
            "chunk_id": chunk_id,
            "bug_id": str(metadata.get("bug_id", "unknown")),
            "summary": metadata.get("summary", ""),
            "status": metadata.get("status", ""),
            "resolution": metadata.get("resolution", ""),
            "component": metadata.get("component", ""),
            "text": document or "",
            "similarity": distance_to_similarity(distance)
        })

    return hits
