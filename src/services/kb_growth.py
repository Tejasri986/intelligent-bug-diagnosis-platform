
import json
from datetime import datetime, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

VECTOR_DB_PATH = BASE_DIR / "datasets" / "vector_db"

COLLECTION_NAME = "mozilla_bug_reports"
MODEL_NAME = "all-MiniLM-L6-v2"

SUBMISSIONS_DIR = BASE_DIR / "datasets" / "submissions"


_model = None
_collection = None


def _get_model():
    global _model

    if _model is None:
        # Load model only when required
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME)

    return _model


def _get_collection():
    global _collection

    if _collection is None:
        # Load ChromaDB only when required
        import chromadb

        client = chromadb.PersistentClient(
            path=str(VECTOR_DB_PATH)
        )

        _collection = client.get_collection(
            COLLECTION_NAME
        )

    return _collection


def add_resolved_bug(report_id, confirmed_fix):
    """Add a resolved bug and its confirmed fix to the knowledge base."""

    fix = (confirmed_fix or "").strip()

    if len(fix) < 10:
        raise ValueError(
            "Confirmed fix must be at least 10 characters."
        )

    if len(fix) > 2000:
        raise ValueError(
            "Confirmed fix must be 2000 characters or fewer."
        )

    path = SUBMISSIONS_DIR / f"{report_id}.json"

    if not path.exists():
        raise LookupError("Report not found.")

    with open(path, "r", encoding="utf-8") as f:
        sub = json.load(f)

    title = (sub.get("title") or "").strip()
    description = (sub.get("description") or "").strip()[:1500]

    triage = (sub.get("analysis") or {}).get("triage") or {}

    component = triage.get("affected_component") or "Unknown"

    # Same text layout as existing KB chunks
    document = (
        f"Bug summary: {title} "
        f"Bug description: {description} "
        f"Product: BugSense Component: {component} "
        f"Status: RESOLVED Resolution: FIXED "
        f"Confirmed fix: {fix}"
    )

    kb_id = f"user_{report_id}"

    embedding = _get_model().encode(document).tolist()

    metadata = {
        "bug_id": report_id,
        "component": component,
        "resolution": "FIXED",
        "source": "user_confirmed",
        "status": "RESOLVED",
        "summary": title[:300],
        "confirmed_fix": fix,
    }

    collection = _get_collection()

    collection.upsert(
        ids=[kb_id],
        documents=[document],
        embeddings=[embedding],
        metadatas=[metadata],
    )

    # Record resolution on the submission
    sub["resolution"] = {
        "status": "resolved",
        "confirmed_fix": fix,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
        "added_to_kb": True,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            sub,
            f,
            indent=2,
            ensure_ascii=False
        )

    return {
        "message": "Bug resolved and added to the knowledge base.",
        "report_id": report_id,
        "kb_id": kb_id,
        "kb_size": collection.count(),
    }


def get_kb_stats():
    collection = _get_collection()

    grown = collection.get(
        where={"source": "user_confirmed"},
        include=[]
    )

    return {
        "total_entries": collection.count(),
        "user_confirmed_entries": len(grown["ids"]),
    }


def get_confirmed_fix(bug_id):
    """Return confirmed fix text for a KB entry, or None."""

    try:
        result = _get_collection().get(
            where={"bug_id": str(bug_id)},
            include=["metadatas"],
        )

        for meta in result.get("metadatas") or []:
            if meta and meta.get("confirmed_fix"):
                return meta["confirmed_fix"]

    except Exception:
        pass

    return None
