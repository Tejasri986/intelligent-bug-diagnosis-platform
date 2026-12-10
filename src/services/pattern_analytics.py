import json
from collections import Counter, defaultdict
from pathlib import Path

SUBMISSIONS_DIR = Path(__file__).resolve().parents[2] / "datasets" / "submissions"

THEME_KEYWORDS = {
    "Null / Undefined Reference": ["nullpointer", "null pointer", "nonetype", "undefined", "is null", "cannot read propert"],
    "Memory Issues": ["outofmemory", "out of memory", "memory leak", "heap", "oom", "memoryerror"],
    "Timeout / Performance": ["timeout", "timed out", "slow", "latency", "hang", "freeze", "not responding"],
    "Crash / Fatal Error": ["crash", "segfault", "segmentation", "fatal", "core dumped", "abort"],
    "Network / Connectivity": ["connection refused", "connection reset", "network", "dns", "socket", "unreachable", "502", "503"],
    "Database Errors": ["sql", "database", "deadlock", "query", "constraint", "transaction"],
    "Authentication / Permissions": ["unauthorized", "forbidden", "401", "403", "permission", "token expired", "login"],
    "UI / Rendering": ["render", "layout", "css", "display", "button", "page not loading", "blank screen"],
    "File / I/O": ["filenotfound", "no such file", "permission denied", "ioerror", "disk", "read-only"],
    "Concurrency": ["race condition", "thread", "deadlock", "concurrent", "synchroniz"],
    "Configuration / Environment": ["config", "environment variable", "missing dependency", "modulenotfound", "importerror", "version mismatch"],
}


def _load_submissions():
    submissions = []
    if not SUBMISSIONS_DIR.exists():
        return submissions
    for path in SUBMISSIONS_DIR.glob("*.json"):
        try:
            with open(path, "r", encoding="utf-8") as f:
                submissions.append(json.load(f))
        except Exception:
            continue
    return submissions


def _detect_themes(text):
    text = text.lower()
    return [theme for theme, words in THEME_KEYWORDS.items() if any(w in text for w in words)]


def analyze_patterns(min_cluster_size=2):
    submissions = _load_submissions()
    total = len(submissions)

    component_counts = Counter()
    severity_counts = Counter()
    exception_counts = Counter()
    theme_counts = Counter()
    theme_components = defaultdict(set)
    component_severity = defaultdict(Counter)
    theme_reports = defaultdict(list)

    for sub in submissions:
        analysis = sub.get("analysis") or {}
        triage = analysis.get("triage") or {}
        log = analysis.get("log_analysis") or {}

        component = triage.get("affected_component") or "Unknown"
        severity = triage.get("severity") or "Unknown"
        exception = log.get("exception_type")

        component_counts[component] += 1
        severity_counts[severity] += 1
        component_severity[component][severity] += 1
        if exception:
            exception_counts[exception] += 1

        text = " ".join([
            sub.get("title") or "",
            sub.get("description") or "",
            sub.get("file_content") or "",
        ])
        for theme in _detect_themes(text):
            theme_counts[theme] += 1
            theme_components[theme].add(component)
            theme_reports[theme].append(sub.get("report_id"))

    # Systemic patterns
    systemic = []
    for component, count in component_counts.items():
        if component != "Unknown" and count >= min_cluster_size and total > 0:
            share = round(count / total * 100, 1)
            high = component_severity[component].get("Critical", 0) + component_severity[component].get("High", 0)
            systemic.append({
                "type": "Component hotspot",
                "pattern": component,
                "occurrences": count,
                "detail": f"{share}% of all bugs; {high} are Critical/High severity",
            })
    for exception, count in exception_counts.items():
        if count >= min_cluster_size:
            systemic.append({
                "type": "Recurring exception",
                "pattern": exception,
                "occurrences": count,
                "detail": f"{exception} appears in {count} separate submissions",
            })
    for theme, count in theme_counts.items():
        comps = theme_components[theme]
        if count >= min_cluster_size and len(comps) >= 2:
            systemic.append({
                "type": "Cross-cutting theme",
                "pattern": theme,
                "occurrences": count,
                "detail": f"Seen across {len(comps)} components: {', '.join(sorted(comps))}",
            })
    systemic.sort(key=lambda x: x["occurrences"], reverse=True)

    def top(counter, n=5):
        return [{"name": k, "count": v} for k, v in counter.most_common(n)]

    return {
        "total_submissions": total,
        "top_components": top(component_counts),
        "severity_distribution": [{"name": k, "count": v} for k, v in severity_counts.most_common()],
        "top_exceptions": top(exception_counts),
        "recurring_themes": top(theme_counts, 8),
        "systemic_patterns": systemic[:10],
    }