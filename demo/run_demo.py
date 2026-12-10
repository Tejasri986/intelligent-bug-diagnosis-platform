import json
import time
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8000"
OUT_DIR = Path("demo")
OUT_MD = OUT_DIR / "demo_output.md"
OUT_JSON = OUT_DIR / "demo_results.json"

DEMO_BUGS = [
    {
        "label": "Database connection failure (matches a resolved bug)",
        "title": "Database connection error during user login",
        "description": "Users cannot log in because the application fails to connect to the database. The login page shows a server error.",
        "trace": "Traceback (most recent call last):\n  File \"app/auth/login.py\", line 31, in authenticate\n    conn = db.connect()\n  File \"app/db.py\", line 18, in connect\n    raise ConnectionError(\"could not connect to server: Connection refused\")\nConnectionError: could not connect to server: Connection refused",
    },
    {
        "label": "Out of memory in report generation (Java)",
        "title": "Monthly report generation fails with out of memory",
        "description": "Generating the yearly sales report for large accounts stops halfway and the service restarts.",
        "trace": "Exception in thread \"report-worker-3\" java.lang.OutOfMemoryError: Java heap space\n\tat com.shop.reports.ReportBuilder.buildRows(ReportBuilder.java:211)\n\tat com.shop.reports.ReportService.generate(ReportService.java:96)\n\tat java.base/java.lang.Thread.run(Thread.java:833)",
    },
    {
        "label": "API error on empty cart (Node.js)",
        "title": "Checkout API returns 500 when the cart is empty",
        "description": "Calling the checkout endpoint with an empty cart returns an internal server error instead of a validation message.",
        "trace": "TypeError: Cannot read properties of undefined (reading 'items')\n    at calculateTotal (/app/src/cart.js:58:22)\n    at Layer.handle [as handle_request] (/app/node_modules/express/lib/router/layer.js:95:5)\n    at /app/src/routes/checkout.js:24:17",
    },
    {
        "label": "Missing configuration file (Python)",
        "title": "Application fails to start because config file is missing",
        "description": "After deployment the service exits immediately. It was working before the last release.",
        "trace": "Traceback (most recent call last):\n  File \"app/config.py\", line 14, in load_settings\n    with open(\"settings.yaml\") as f:\nFileNotFoundError: [Errno 2] No such file or directory: 'settings.yaml'",
    },
    {
        "label": "Mobile UI problem (no stack trace)",
        "title": "Profile photo upload button does nothing on mobile",
        "description": "On phones the upload button on the profile screen does not respond when tapped. Desktop works fine. No error message is shown to the user.",
        "trace": "",
    },
]

AGENTS = [
    ("Agent 1: Triage", "triage"),
    ("Agent 2: Log Analysis", "log"),
    ("Agent 3: Duplicate Detection", "duplic"),
    ("Agent 4: Root Cause Analysis", "root"),
    ("Agent 5: Remediation", "remed"),
]


def find(analysis, part):
    if not isinstance(analysis, dict):
        return None
    for key, value in analysis.items():
        if part in key.lower():
            return value
    return None


def render(value, depth=0):
    pad = "  " * depth
    lines = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "report_id":
                continue
            label = key.replace("_", " ")
            if isinstance(item, (dict, list)) and item:
                lines.append(f"{pad}- **{label}:**")
                lines.extend(render(item, depth + 1))
            else:
                text = "-" if item in (None, "", [], {}) else item
                lines.append(f"{pad}- **{label}:** {text}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.extend(render(item, depth + 1))
            else:
                lines.append(f"{pad}- {item}")
    else:
        lines.append(f"{pad}{value}")
    return lines


def submit(bug):
    form = {"title": bug["title"], "description": bug["description"]}
    files = None
    if bug["trace"].strip():
        files = {"file": ("demo.log", bug["trace"].encode("utf-8"), "text/plain")}
    start = time.time()
    response = requests.post(f"{BASE_URL}/submit", data=form, files=files, timeout=180)
    return response, round(time.time() - start, 1)


def main():
    OUT_DIR.mkdir(exist_ok=True)
    saved = []
    summary_rows = []
    sections = []

    for number, bug in enumerate(DEMO_BUGS, start=1):
        print(f"Submitting demo bug {number}: {bug['label']} ...", end=" ", flush=True)
        try:
            response, seconds = submit(bug)
            if not response.ok:
                print(f"HTTP {response.status_code}: {response.text[:150]}")
                continue
            data = response.json()
        except Exception as error:
            print(f"ERROR: {error}")
            continue
        print(f"done in {seconds}s")

        analysis = data.get("analysis", data) if isinstance(data, dict) else {}
        saved.append({"bug": bug, "seconds": seconds, "response": data})

        triage = find(analysis, "triage") or {}
        log = find(analysis, "log") or {}
        dup = find(analysis, "duplic") or {}
        matches = (dup.get("matches") or []) if isinstance(dup, dict) else []
        top = matches[0] if matches else {}
        confirmed = "Yes" if any(m.get("confirmed_fix") for m in matches) else "No"
        summary_rows.append(
            f"| {number} | {bug['title']} | {triage.get('severity', '-')} | "
            f"{triage.get('affected_component', '-')} | {log.get('exception_type') or '-'} | "
            f"{top.get('similarity_score', '-')} | {confirmed} | {seconds} |"
        )

        part = [f"## Bug {number}: {bug['label']}", "", f"**Title:** {bug['title']}", "",
                f"**Description:** {bug['description']}", ""]
        if bug["trace"].strip():
            part += ["**Uploaded log / stack trace:**", "", "```", bug["trace"], "```", ""]
        else:
            part += ["**Uploaded log / stack trace:** none (description only)", ""]
        part.append(f"**Report ID:** {data.get('report_id', '-') if isinstance(data, dict) else '-'}")
        part.append("")
        for title, key in AGENTS:
            part += [f"### {title}", ""]
            result = find(analysis, key)
            if result is None:
                part.append("_No output returned for this agent._")
            else:
                part.extend(render(result))
            part.append("")
        sections.append("\n".join(part))

    OUT_JSON.write_text(json.dumps(saved, indent=2), encoding="utf-8")

    header = [
        "# Final Demonstration: Five Bug Submissions",
        "",
        "Each bug below went through the full five-agent pipeline "
        "(Triage, Log Analysis, Duplicate Detection, Root Cause Analysis, Remediation).",
        "",
        "## Summary",
        "",
        "| # | Bug | Severity | Component | Exception | Top match (%) | Confirmed fix shown | Time (s) |",
        "|---|---|---|---|---|---|---|---|",
    ] + summary_rows + [""]
    OUT_MD.write_text("\n".join(header) + "\n" + "\n\n".join(sections), encoding="utf-8")

    print(f"\nSaved: {OUT_MD} and {OUT_JSON} ({len(saved)} of {len(DEMO_BUGS)} bugs completed)")


if __name__ == "__main__":
    main()