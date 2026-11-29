from pydantic import BaseModel, Field

from src.services.historical_retriever import search_similar_chunks

MIN_EVIDENCE_SIMILARITY = 50.0
RESOLVED_STATUSES = {"RESOLVED", "VERIFIED", "CLOSED"}

ROOT_CAUSE_RULES = [
    {
        "category": "Null or missing value",
        "hypothesis": (
            "A null, None or undefined value is used without validation "
            "before it is accessed."
        ),
        "exceptions": ["nullpointer", "typeerror", "attributeerror"],
        "keywords": ["null pointer", "nonetype", "is undefined",
                     "cannot read propert", "null value"],
    },
    {
        "category": "Invalid index or key",
        "hypothesis": (
            "Code reads an array index or dictionary key that does not "
            "exist, usually because bounds or key checks are missing."
        ),
        "exceptions": ["indexerror", "outofbounds", "keyerror"],
        "keywords": ["index out of range", "out of bounds", "key not found"],
    },
    {
        "category": "Network or service connectivity",
        "hypothesis": (
            "A dependent service or network connection is unreachable or "
            "slow, and the code lacks proper timeout and retry handling."
        ),
        "exceptions": ["timeout", "connectionerror", "connectionrefused",
                       "unknownhost"],
        "keywords": ["connection refused", "connection timeout", "timed out",
                     "network unreachable", "dns"],
    },
    {
        "category": "Database failure",
        "hypothesis": (
            "A database query or connection fails, possibly because of an "
            "invalid query, exhausted connection pool or unavailable server."
        ),
        "exceptions": ["sqlexception", "operationalerror", "integrityerror",
                       "databaseerror"],
        "keywords": ["database", "sql", "query failed", "deadlock",
                     "connection pool", "too many connections"],
    },
    {
        "category": "Memory exhaustion",
        "hypothesis": (
            "The application consumes more memory than available, likely "
            "from a memory leak or unbounded data loading."
        ),
        "exceptions": ["outofmemory", "memoryerror"],
        "keywords": ["out of memory", "memory leak", "heap space"],
    },
    {
        "category": "File handling or permissions",
        "hypothesis": (
            "A file path, directory or permission is incorrect or "
            "misconfigured, so the file operation cannot complete."
        ),
        "exceptions": ["filenotfound", "ioerror", "permissionerror",
                       "nosuchfile"],
        "keywords": ["file not found", "no such file", "permission denied",
                     "access denied", "cannot open file", "directory",
                     "save dialog", "save file", "open file"],
    },
    {
        "category": "Authentication or authorization",
        "hypothesis": (
            "Credentials, tokens or access rules are invalid or expired, "
            "so the authentication or authorization check fails."
        ),
        "exceptions": ["authenticationerror", "unauthorized", "forbidden"],
        "keywords": ["unable to login", "login failed", "invalid token",
                     "token expired", "unauthorized", "401", "403"],
    },
    {
        "category": "Missing dependency",
        "hypothesis": (
            "A required module, class or library version is missing or "
            "incompatible with the running environment."
        ),
        "exceptions": ["importerror", "modulenotfound", "classnotfound",
                       "nosuchmethod", "nosuchfield"],
        "keywords": ["cannot find module", "no module named",
                     "version mismatch", "unresolved dependency"],
    },
    {
        "category": "User interface logic",
        "hypothesis": (
            "UI event handling, layout or rendering logic is incorrect, so "
            "the interface does not behave as expected."
        ),
        "exceptions": [],
        "keywords": ["button", "layout", "css", "alignment", "blank screen",
                     "not rendering", "dialog", "screen"],
    },
]


class RootCauseResult(BaseModel):
    report_id: str
    category: str = "Undetermined"
    hypothesis: str = "Not enough information to determine a root cause."
    confidence_score: float = Field(default=0.0, ge=0, le=100)
    supporting_evidence: list[str] = Field(default_factory=list)
    reasoning: str = ""


def _match_rule(text: str, exception_type: str):
    text = text.lower()
    exception_type = exception_type.lower()

    best_rule = None
    best_score = 0
    best_exception_hit = False
    best_keywords = []

    for rule in ROOT_CAUSE_RULES:
        exception_hit = any(e in exception_type for e in rule["exceptions"])
        keywords = [k for k in rule["keywords"] if k in text]
        score = (3 if exception_hit else 0) + len(keywords)

        if score > best_score:
            best_rule = rule
            best_score = score
            best_exception_hit = exception_hit
            best_keywords = keywords

    return best_rule, best_exception_hit, best_keywords


def _is_resolved(hit: dict) -> bool:
    return (
        hit["status"].upper() in RESOLVED_STATUSES
        and bool(hit["resolution"].strip())
    )


def _retrieve_history(text: str, limit: int = 3) -> list[dict]:
    try:
        hits = search_similar_chunks((text or "")[:2000], n_results=10)
    except Exception:
        return []

    hits = [h for h in hits if h["similarity"] >= MIN_EVIDENCE_SIMILARITY]
    resolved = [h for h in hits if _is_resolved(h)]
    pool = resolved if resolved else hits

    unique = {}
    for hit in pool:
        if hit["bug_id"] not in unique:
            unique[hit["bug_id"]] = hit

    ranked = sorted(unique.values(), key=lambda h: h["similarity"], reverse=True)
    return ranked[:limit]


def analyze_root_cause(
    report_id: str,
    text: str,
    triage: dict | None = None,
    log_analysis: dict | None = None
) -> RootCauseResult:

    triage = triage or {}
    log_analysis = log_analysis or {}

    exception_type = log_analysis.get("exception_type") or ""
    error_message = log_analysis.get("error_message") or ""
    failure_file = log_analysis.get("failure_file")
    failure_line = log_analysis.get("failure_line")
    failure_method = log_analysis.get("failure_method")
    component = triage.get("affected_component") or "Unknown"
    severity = triage.get("severity") or "Unknown"

    search_text = f"{text}\n{exception_type} {error_message}"
    rule, exception_hit, keywords = _match_rule(search_text, exception_type)
    history = _retrieve_history(text)

    evidence = []

    if exception_type:
        line = f"Log shows {exception_type}"
        if error_message:
            line += f": {error_message}"
        evidence.append(line)
    elif error_message:
        evidence.append(f"Log error message: {error_message}")

    if failure_file:
        location = f"Failure location: {failure_file}"
        if failure_line:
            location += f" line {failure_line}"
        if failure_method:
            location += f" in {failure_method}"
        evidence.append(location)

    if keywords:
        evidence.append("Matched signals: " + ", ".join(keywords))

    if component != "Unknown":
        evidence.append(
            f"Triage classified the affected component as {component} "
            f"({severity} severity)"
        )

    for hit in history:
        outcome = hit["resolution"] or hit["status"] or "UNKNOWN"
        evidence.append(
            f"Similar historical bug #{hit['bug_id']} "
            f"({hit['component']}, {outcome}, {hit['similarity']}% similar): "
            f"{hit['summary']}"
        )

    # Hypothesis
    if rule:
        category = rule["category"]
        hypothesis = rule["hypothesis"]
        base = 40.0 if exception_hit else (32.0 if len(keywords) >= 2 else 25.0)
    elif history:
        category = "Related to historical defect"
        top = history[0]
        hypothesis = (
            f"No known failure pattern matched. The issue is likely related "
            f"to the same underlying cause as historical bug "
            f"#{top['bug_id']}: {top['summary']}."
        )
        base = 15.0
    else:
        category = "Undetermined"
        hypothesis = (
            f"Not enough signals for a specific cause. Review recent changes "
            f"in the {component} component and reproduce with logs enabled."
        )
        base = 10.0

    # Confidence
    if exception_type and failure_file:
        log_bonus = 20.0
    elif exception_type:
        log_bonus = 12.0
    elif error_message:
        log_bonus = 6.0
    else:
        log_bonus = 0.0

    retrieval_bonus = 0.0
    component_bonus = 0.0
    if history:
        average = sum(h["similarity"] for h in history) / len(history)
        retrieval_bonus = min(25.0, average * 0.3)
        if any(h["component"].lower() == component.lower() for h in history):
            component_bonus = 5.0

    confidence = round(
        min(95.0, base + log_bonus + retrieval_bonus + component_bonus), 1
    )

    reasoning = (
        f"Hypothesis based on {len(keywords) + (1 if exception_hit else 0)} "
        f"matched signal(s), "
        f"{'log evidence' if log_bonus else 'no log evidence'} and "
        f"{len(history)} similar historical bug(s). "
        f"Confidence is {confidence}%."
    )

    return RootCauseResult(
        report_id=report_id,
        category=category,
        hypothesis=hypothesis,
        confidence_score=confidence,
        supporting_evidence=evidence,
        reasoning=reasoning
    )
