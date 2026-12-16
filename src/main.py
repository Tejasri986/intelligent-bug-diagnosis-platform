
from fastapi import FastAPI, Form, File, UploadFile, HTTPException
from pydantic import BaseModel
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from datetime import datetime, timezone

from src.services.kb_growth import add_resolved_bug, get_kb_stats
from src.services.pattern_analytics import analyze_patterns
from src.services.submission_store import save_report

from src.agents import (
    run_triage,
    analyze_logs,
    detect_duplicates,
    analyze_root_cause,
    recommend_fix
)

import uuid


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


# FastAPI application
app = FastAPI(
    title="Intelligent Bug Diagnosis Platform",
    description="AI-powered software bug diagnosis platform"
)


# Serve frontend CSS and JavaScript
app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


# Upload settings
MAX_FILE_SIZE = 1 * 1024 * 1024
ALLOWED_EXTENSIONS = {".txt", ".log", ".json"}


# Dashboard route
@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


# Agent orchestration
def run_bug_analysis(
    report_id: str,
    title: str,
    description: str,
    file_content: str = ""
):
    combined_text = f"{title}\n{description}\n{file_content}"

    result = {
        "report_id": report_id,
        "triage": None,
        "log_analysis": None,
        "duplicates": None,
        "root_cause": None,
        "remediation": None,
        "errors": []
    }

    # 1. Triage Agent
    try:
        triage_result = run_triage(report_id, combined_text)
        result["triage"] = triage_result.model_dump()
    except Exception:
        result["errors"].append("Triage Agent failed during analysis.")

    # 2. Log Analysis Agent
    try:
        log_result = analyze_logs(file_content)
        result["log_analysis"] = log_result.model_dump()
    except Exception:
        result["errors"].append("Log Analysis Agent failed during analysis.")

    # Short text used for semantic search
    log_data = result["log_analysis"] or {}
    retrieval_text = f"{title}\n{description}"

    if log_data.get("error_message"):
        retrieval_text += f"\n{log_data['error_message']}"

    # 3. Duplicate Detection Agent
    try:
        duplicate_result = detect_duplicates(
            report_id,
            retrieval_text
        )

        if duplicate_result is not None:
            result["duplicates"] = (
                duplicate_result.model_dump()
                if hasattr(duplicate_result, "model_dump")
                else duplicate_result
            )
        else:
            raise ValueError(
                "Duplicate Detection returned None"
            )

    except Exception as exc:
        print(
            f"Duplicate Detection Agent Error: {exc!r}",
            flush=True
        )
        result["duplicates"] = None
        result["errors"].append(
            f"Duplicate Detection Agent failed: {type(exc).__name__}: {exc}"
        )

    # 4. Root Cause Agent
    try:
        root_cause_result = analyze_root_cause(
            report_id,
            retrieval_text,
            triage=result["triage"],
            log_analysis=result["log_analysis"]
        )
        result["root_cause"] = root_cause_result.model_dump()
    except Exception:
        result["errors"].append("Root Cause Agent failed during analysis.")

    # 5. Remediation Agent
    try:
        remediation_result = recommend_fix(
            report_id,
            triage=result["triage"],
            log_analysis=result["log_analysis"],
            root_cause=result["root_cause"],
            duplicates=result["duplicates"]
        )
        result["remediation"] = remediation_result.model_dump()
    except Exception:
        result["errors"].append("Remediation Agent failed during analysis.")

    return result


@app.get("/analytics")
def get_analytics():
    return analyze_patterns()


class ResolveRequest(BaseModel):
    report_id: str
    confirmed_fix: str


@app.post("/resolve")
def resolve_bug(request: ResolveRequest):
    try:
        return add_resolved_bug(request.report_id, request.confirmed_fix)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/kb-stats")
def kb_stats():
    return get_kb_stats()


# Bug report submission API
@app.post("/submit")
async def submit_bug_report(
    title: str = Form(...),
    description: str = Form(""),
    file: UploadFile | None = File(None)
):
    title = title.strip()
    description = description.strip()

    # Validate title
    if not title or len(title) > 200:
        raise HTTPException(
            status_code=400,
            detail="Title must contain 1–200 characters"
        )

    # Validate description
    if len(description) > 20000:
        raise HTTPException(
            status_code=400,
            detail="Description must not exceed 20000 characters"
        )

    file_content = None

    # Validate optional uploaded file
    if file is not None:
        extension = Path(file.filename or "").suffix.lower()

        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Only TXT, LOG and JSON files are allowed"
            )

        content = await file.read(MAX_FILE_SIZE + 1)

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 1 MB"
            )

        try:
            file_content = content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400,
                detail="File must contain valid UTF-8 text"
            )

    # Require either description or log file
    if not description and not file_content:
        raise HTTPException(
            status_code=400,
            detail="Provide either a bug description or a log file"
        )

    # Create bug report
    report_id = str(uuid.uuid4())

    report = {
        "report_id": report_id,
        "title": title,
        "description": description,
        "file_content": file_content,
        "submitted_at": datetime.now(timezone.utc).isoformat()
    }

    # Run all diagnosis agents
    analysis_result = run_bug_analysis(
        report_id,
        title,
        description,
        file_content or ""
    )

    report["analysis"] = analysis_result

    # Persist the complete report in Supabase (or local JSON for local development).
    try:
        save_report(report)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Report analysis completed, but saving failed: {exc}"
        ) from exc

    return {
        "message": "Bug report submitted successfully",
        "report_id": report_id,
        "analysis": analysis_result
    }
