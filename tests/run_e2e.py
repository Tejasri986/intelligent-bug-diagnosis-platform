import json
import time
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8000"
CASES_FILE = Path("tests/test_cases.json")
OUT_JSON = Path("tests/test_results.json")
OUT_MD = Path("tests/test_report.md")

# Duplicate quality rule: a case that should be a duplicate passes if it is
# flagged OR its top match reaches this similarity (%). Edit if you like.
DUP_EXPECTED_MIN_SIMILARITY = 70.0


def find(data, part):
    """Find a sub-dict whose key contains `part` (e.g. 'duplic', 'remed')."""
    if not isinstance(data, dict):
        return {}
    for key, value in data.items():
        if part in key.lower() and isinstance(value, dict):
            return value
    return {}


def submit(case):
    form = {"title": case["title"], "description": case["description"]}
    files = None
    if case["file_content"].strip():
        files = {
            "file": (
                f"{case['id']}.log",
                case["file_content"].encode("utf-8"),
                "text/plain",
            )
        }
    start = time.time()
    response = requests.post(f"{BASE_URL}/submit", data=form, files=files, timeout=180)
    return response, round(time.time() - start, 1)


def score_case(case, analysis):
    triage = find(analysis, "triage")
    log = find(analysis, "log")
    dup = find(analysis, "duplic")
    root = find(analysis, "root")
    rem = find(analysis, "remed")

    got_component = triage.get("affected_component") or "Unknown"
    got_severity = triage.get("severity") or "Unknown"
    got_exception = log.get("exception_type") or ""

    # Triage accuracy (None = not scored)
    component_ok = None if case["expected_component"] == "Unknown" else (
        got_component.lower() == case["expected_component"].lower()
    )
    severity_ok = got_severity.lower() == case["expected_severity"].lower()
    exception_ok = None if not case["expected_exception"] else (
        case["expected_exception"].lower() in got_exception.lower()
    )

    # Duplicate detection quality
    matches = dup.get("matches") or []
    top_similarity = matches[0].get("similarity_score", 0) if matches else 0
    flagged = bool(dup.get("is_potential_duplicate"))
    if case["expect_duplicate"]:
        duplicate_ok = flagged or top_similarity >= DUP_EXPECTED_MIN_SIMILARITY
    else:
        duplicate_ok = not flagged

    # Recommendation relevance (automatic heuristic, review manually too)
    steps = rem.get("recommended_steps") or []
    steps_text = " ".join(steps).lower()
    terms = [
        str(log.get("exception_type") or "").lower(),
        Path(str(log.get("failure_file") or "")).name.lower(),
        str(log.get("failure_method") or "").lower(),
    ]
    terms = [t for t in terms if t]
    mentions_context = (not terms) or any(t in steps_text for t in terms)
    relevance_ok = len(steps) >= 3 and mentions_context

    return {
        "id": case["id"],
        "type": case["type"],
        "format": case["format"],
        "expected_component": case["expected_component"],
        "got_component": got_component,
        "expected_severity": case["expected_severity"],
        "got_severity": got_severity,
        "expected_exception": case["expected_exception"],
        "got_exception": got_exception,
        "root_cause_category": root.get("category"),
        "duplicate_flagged": flagged,
        "top_similarity": top_similarity,
        "remediation_steps": len(steps),
        "remediation_confidence": rem.get("confidence_score"),
        "component_ok": component_ok,
        "severity_ok": severity_ok,
        "exception_ok": exception_ok,
        "duplicate_ok": duplicate_ok,
        "relevance_ok": relevance_ok,
    }


def mark(value):
    if value is None:
        return "n/a"
    return "PASS" if value else "FAIL"


def percent(results, key):
    scored = [r[key] for r in results if r[key] is not None]
    if not scored:
        return "n/a"
    return f"{round(100 * sum(scored) / len(scored))}% ({sum(scored)}/{len(scored)})"


def main():
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    results = []

    for case in cases:
        print(f"Running {case['id']} ({case['type']}, {case['format']}) ...", end=" ", flush=True)
        try:
            response, seconds = submit(case)
            if not response.ok:
                print(f"HTTP {response.status_code}: {response.text[:150]}")
                results.append({"id": case["id"], "type": case["type"], "format": case["format"], "error": f"HTTP {response.status_code}"})
                continue
            data = response.json()
            analysis = data.get("analysis", data) if isinstance(data, dict) else {}
            result = score_case(case, analysis)
            result["seconds"] = seconds
            result["keys_returned"] = list(analysis.keys()) if isinstance(analysis, dict) else []
            results.append(result)
            print(
                f"{seconds}s | component {mark(result['component_ok'])} | "
                f"severity {mark(result['severity_ok'])} | exception {mark(result['exception_ok'])} | "
                f"duplicate {mark(result['duplicate_ok'])} | relevance {mark(result['relevance_ok'])}"
            )
        except Exception as error:
            print(f"ERROR: {error}")
            results.append({"id": case["id"], "type": case["type"], "format": case["format"], "error": str(error)})

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    ok = [r for r in results if "error" not in r]
    lines = [
        "# End-to-End Test Report",
        "",
        f"Cases run: {len(results)} | Completed: {len(ok)} | Failed to run: {len(results) - len(ok)}",
        "",
        "| ID | Bug type | Trace format | Component (exp > got) | Severity (exp > got) | Exception | Dup top % | Steps | Time (s) | Dup | Relevance |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in ok:
        lines.append(
            f"| {r['id']} | {r['type']} | {r['format']} | "
            f"{r['expected_component']} > {r['got_component']} ({mark(r['component_ok'])}) | "
            f"{r['expected_severity']} > {r['got_severity']} ({mark(r['severity_ok'])}) | "
            f"{mark(r['exception_ok'])} | {r['top_similarity']} | {r['remediation_steps']} | "
            f"{r['seconds']} | {mark(r['duplicate_ok'])} | {mark(r['relevance_ok'])} |"
        )
    lines += [
        "",
        "## Summary",
        "",
        f"- Component accuracy: {percent(ok, 'component_ok')}",
        f"- Severity accuracy: {percent(ok, 'severity_ok')}",
        f"- Exception extraction: {percent(ok, 'exception_ok')}",
        f"- Duplicate detection quality: {percent(ok, 'duplicate_ok')}",
        f"- Recommendation relevance: {percent(ok, 'relevance_ok')}",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print("\n" + "\n".join(lines[-6:]))
    print(f"\nSaved: {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()