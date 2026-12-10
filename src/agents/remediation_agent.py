import json
from pathlib import Path

from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parents[2]
BEST_PRACTICES_FILE = BASE_DIR / "datasets" / "best_practices.json"

DEFAULT_CATEGORY = "Undetermined"
HIGH_URGENCY = {"Critical", "High"}


class RemediationResult(BaseModel):
    report_id: str
    summary: str = "No remediation available."
    recommended_steps: list[str] = Field(default_factory=list)
    best_practices: list[str] = Field(default_factory=list)
    historical_references: list[str] = Field(default_factory=list)
    confidence_score: float = Field(default=0.0, ge=0, le=100)
    reasoning: str = ""


class _SafeDict(dict):
    def __missing__(self, key):
        return "the affected code"


def _load_guidelines() -> dict:
    try:
        with BEST_PRACTICES_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return {}


def _build_location(log_analysis: dict) -> str:
    failure_file = log_analysis.get("failure_file")
    if not failure_file:
        return "the affected code path"

    location = str(failure_file)
    if log_analysis.get("failure_line"):
        location += f" line {log_analysis['failure_line']}"
    if log_analysis.get("failure_method"):
        location += f" (in {log_analysis['failure_method']})"
    return location


def _history_guidance(match: dict) -> tuple[str, str, bool]:
    """Return (step, reference, is_confirmed) for one historical match."""
    bug_id = match.get("bug_id", "unknown")
    title = match.get("title", "")
    resolution = (match.get("resolution") or "").upper()
    similarity = match.get("similarity_score", 0)
    confirmed_fix = (match.get("confirmed_fix") or "").strip()

    if confirmed_fix:
        reference = (
            f"Confirmed fix from resolved bug #{bug_id} "
            f"({similarity}% similar): {title}"
        )
        step = (
            f"Apply the team-confirmed fix from resolved bug #{bug_id} "
            f"(\"{title}\"): {confirmed_fix}"
        )
        return step, reference, True

    reference = (
        f"Bug #{bug_id} ({resolution or match.get('status', 'UNKNOWN')}, "
        f"{similarity}% similar): {title}"
    )

    if resolution == "FIXED":
        step = (
            f"Review the fix applied in historical bug #{bug_id} "
            f"(\"{title}\") and reuse the same approach if the cause matches."
        )
    elif resolution == "DUPLICATE":
        step = (
            f"Historical bug #{bug_id} was closed as a duplicate; open its "
            f"original report to find the actual fix."
        )
    elif resolution == "WONTFIX":
        step = (
            f"Historical bug #{bug_id} was closed as WONTFIX; consider "
            f"documenting a workaround instead of a code change."
        )
    else:
        step = ""

    return step, reference, False


def recommend_fix(
    report_id: str,
    triage: dict | None = None,
    log_analysis: dict | None = None,
    root_cause: dict | None = None,
    duplicates: dict | None = None
) -> RemediationResult:

    triage = triage or {}
    log_analysis = log_analysis or {}
    root_cause = root_cause or {}
    duplicates = duplicates or {}

    guidelines = _load_guidelines()
    category = root_cause.get("category") or DEFAULT_CATEGORY
    entry = guidelines.get(category) or guidelines.get(DEFAULT_CATEGORY) or {}

    values = _SafeDict(
        location=_build_location(log_analysis),
        exception=log_analysis.get("exception_type") or "the error"
    )

    steps = [step.format_map(values) for step in entry.get("fix_steps", [])]
    practices = list(entry.get("best_practices", []))

    # Ground the fix in the closest historical resolutions
    references = []
    matches = duplicates.get("matches") or []
    confirmed_steps = []
    history_steps = []
    for match in matches[:3]:
        step, reference, is_confirmed = _history_guidance(match)
        references.append(reference)
        if step and is_confirmed:
            confirmed_steps.append(step)
        elif step:
            history_steps.append(step)

    # Team-confirmed fixes go first; other history goes after the first guideline step
    if confirmed_steps:
        steps.insert(0, confirmed_steps[0])
        for extra in confirmed_steps[1:]:
            steps.insert(1, extra)
    elif history_steps:
        steps.insert(1, history_steps[0])

    if triage.get("severity") in HIGH_URGENCY:
        steps.append(
            f"Treat as {triage.get('priority', 'high priority')}: ship a fix "
            f"or mitigation quickly and notify the owning team."
        )

    steps.append(
        "Add a regression test that reproduces this bug so it cannot return."
    )

    if not steps:
        steps = ["Collect more information and re-run the diagnosis."]

    # Confidence follows the root cause confidence
    root_confidence = float(root_cause.get("confidence_score") or 0.0)
    confidence = root_confidence * 0.85 if root_cause else 20.0
    if history_steps or confirmed_steps:
        confidence += 5.0
    if confirmed_steps:
        confidence += 5.0
    confidence = round(min(95.0, max(10.0, confidence)), 1)

    summary = f"{category}: {steps[0]}"

    reasoning = (
        f"Fix steps come from guidelines for '{category}', "
        f"{len(confirmed_steps)} team-confirmed fix(es), "
        f"{len(history_steps)} other historical resolution(s) and the "
        f"{triage.get('severity', 'unknown')} severity rating."
    )

    return RemediationResult(
        report_id=report_id,
        summary=summary,
        recommended_steps=steps,
        best_practices=practices,
        historical_references=references,
        confidence_score=confidence,
        reasoning=reasoning
    )