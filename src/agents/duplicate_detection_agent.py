from pydantic import BaseModel, Field

from src.services.historical_retriever import search_similar_chunks

DUPLICATE_THRESHOLD = 85.0
RESOLVED_STATUSES = {"RESOLVED", "VERIFIED", "CLOSED"}

RESOLUTION_TEMPLATES = {
    "FIXED": (
        "Resolved as FIXED. A code change was shipped to correct this "
        "behavior in the {component} component."
    ),
    "DUPLICATE": (
        "Closed as a DUPLICATE of an earlier report in the {component} "
        "component. Follow the original report for the fix."
    ),
    "WONTFIX": (
        "Closed as WONTFIX. The team decided not to change this behavior "
        "in the {component} component."
    ),
    "INVALID": (
        "Closed as INVALID. The report was not a real defect in the "
        "{component} component."
    ),
    "WORKSFORME": (
        "Closed as WORKSFORME. The issue could not be reproduced in the "
        "{component} component."
    ),
    "INCOMPLETE": (
        "Closed as INCOMPLETE. The report lacked enough detail to "
        "diagnose the {component} issue."
    ),
}


class DuplicateMatch(BaseModel):
    bug_id: str
    title: str
    component: str
    status: str
    resolution: str
    similarity_score: float = Field(ge=0, le=100)
    resolution_summary: str


class DuplicateDetectionResult(BaseModel):
    report_id: str
    is_potential_duplicate: bool = False
    matches: list[DuplicateMatch] = Field(default_factory=list)
    confidence_score: float = 0.0
    reasoning: str = "No similar historical bugs found."


def build_resolution_summary(status: str, resolution: str, component: str) -> str:
    component = component or "unknown"
    resolution = (resolution or "").strip().upper()
    status = (status or "").strip().upper()

    if resolution in RESOLUTION_TEMPLATES:
        return RESOLUTION_TEMPLATES[resolution].format(component=component)

    if resolution:
        return f"Closed with resolution {resolution} in the {component} component."

    return (
        f"Not resolved yet (status {status or 'UNKNOWN'}) in the "
        f"{component} component. No historical fix is available."
    )


def _is_resolved(hit: dict) -> bool:
    return (
        hit["status"].upper() in RESOLVED_STATUSES
        and bool(hit["resolution"].strip())
    )


def detect_duplicates(
    report_id: str,
    text: str,
    top_k: int = 3
) -> DuplicateDetectionResult:

    hits = search_similar_chunks((text or "")[:2000], n_results=top_k * 5)

    if not hits:
        return DuplicateDetectionResult(report_id=report_id)

    # Prefer resolved bugs; fall back to all matches if none are resolved
    resolved_hits = [hit for hit in hits if _is_resolved(hit)]
    candidates = resolved_hits if resolved_hits else hits

    # One entry per bug, best similarity first
    best_per_bug = {}
    for hit in candidates:
        current = best_per_bug.get(hit["bug_id"])
        if current is None or hit["similarity"] > current["similarity"]:
            best_per_bug[hit["bug_id"]] = hit

    ranked = sorted(
        best_per_bug.values(),
        key=lambda item: item["similarity"],
        reverse=True
    )[:top_k]

    matches = [
        DuplicateMatch(
            bug_id=hit["bug_id"],
            title=hit["summary"],
            component=hit["component"],
            status=hit["status"],
            resolution=hit["resolution"],
            similarity_score=hit["similarity"],
            resolution_summary=build_resolution_summary(
                hit["status"], hit["resolution"], hit["component"]
            )
        )
        for hit in ranked
    ]

    top = matches[0]
    is_duplicate = top.similarity_score >= DUPLICATE_THRESHOLD

    if is_duplicate:
        reasoning = (
            f"Bug {top.bug_id} is highly similar ({top.similarity_score}%) "
            f"and is likely a duplicate."
        )
    else:
        reasoning = (
            f"Closest historical match is bug {top.bug_id} "
            f"({top.similarity_score}%), below the {DUPLICATE_THRESHOLD}% "
            f"duplicate threshold. Shown as related resolved issues."
        )

    if not resolved_hits:
        reasoning += " No resolved matches were found, so open bugs are shown."

    return DuplicateDetectionResult(
        report_id=report_id,
        is_potential_duplicate=is_duplicate,
        matches=matches,
        confidence_score=top.similarity_score,
        reasoning=reasoning
    )
