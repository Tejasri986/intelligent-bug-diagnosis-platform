"""Persistent storage for submitted bug reports.

Uses Supabase PostgREST when SUPABASE_URL and SUPABASE_KEY are configured.
Falls back to the existing local JSON storage for local development.
"""

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_STORAGE_DIR = BASE_DIR / "datasets" / "submissions"
LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)


def _supabase_config():
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_KEY", "").strip()
    if bool(url) != bool(key):
        raise RuntimeError("Both SUPABASE_URL and SUPABASE_KEY must be configured.")
    return url, key


def _supabase_request(method, path, payload=None, prefer=None):
    url, key = _supabase_config()
    if not url or not key:
        return None

    endpoint = f"{url}/rest/v1/{path}"
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    if prefer:
        headers["Prefer"] = prefer

    request = Request(endpoint, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase request failed ({exc.code}): {details[:500]}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not connect to Supabase: {exc}") from exc


def save_report(report):
    """Insert or update a complete report."""
    url, key = _supabase_config()
    if url and key:
        _supabase_request(
            "POST",
            "bug_reports",
            {"id": report["report_id"], "report": report},
            prefer="resolution=merge-duplicates,return=minimal",
        )
        return

    path = LOCAL_STORAGE_DIR / f"{report['report_id']}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def get_report(report_id):
    """Fetch one report by ID."""
    url, key = _supabase_config()
    if url and key:
        query = urlencode({"id": f"eq.{report_id}", "select": "report", "limit": "1"})
        rows = _supabase_request("GET", f"bug_reports?{query}") or []
        return rows[0].get("report") if rows else None

    path = LOCAL_STORAGE_DIR / f"{report_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_reports():
    """Load all reports for analytics."""
    url, key = _supabase_config()
    if url and key:
        query = urlencode({"select": "report", "order": "created_at.asc"})
        rows = _supabase_request("GET", f"bug_reports?{query}") or []
        return [row["report"] for row in rows if row.get("report")]

    reports = []
    for path in LOCAL_STORAGE_DIR.glob("*.json"):
        try:
            reports.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return reports
