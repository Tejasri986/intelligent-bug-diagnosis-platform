# Intelligent Bug Diagnosis Platform

## Project Overview

The **Intelligent Bug Diagnosis Platform with Fix Recommendation Assistance** (BugSense AI) helps developers understand software defects by analyzing bug reports, error messages, and stack traces.

The system combines rule-based analysis agents with semantic similarity search (Retrieval-Augmented Generation style retrieval over a historical bug knowledge base). For every submitted bug it produces triage results, log analysis, a root cause hypothesis, duplicate matches, and a recommended fix, all shown in a structured findings view in the browser.

The agents are template and rule based. No LLM or paid service is required.

## Objectives

- Accept bug reports and error logs from users.
- Validate and store submitted bug reports.
- Build a knowledge base from historical software defects.
- Generate embeddings for semantic search.
- Retrieve similar bug reports.
- Triage bugs by severity, priority, and affected component.
- Extract exception details and the probable code path from logs.
- Generate root cause hypotheses with confidence scores and evidence.
- Detect duplicates and surface historical resolutions.
- Recommend fixes grounded in historical resolutions and best practices.
- Analyze recurring defect patterns across submissions.
- Grow the knowledge base with team-confirmed fixes.

## Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI, Uvicorn |
| API Testing | Swagger UI |
| Frontend | HTML, CSS, vanilla JavaScript |
| Data Models | Pydantic |
| Text Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| Vector Database | ChromaDB (persistent) |
| Agents | Rule-based Python (keywords and regex) plus RAG retrieval |
| Data Processing | Python, JSON |
| Dataset Source | Mozilla Bugzilla REST API |

## Implemented Modules

### 1. Bug Report Submission
- Accepts bug titles (1-200 characters) and descriptions (up to 20,000 characters).
- Supports optional TXT, LOG, and JSON file uploads (UTF-8, up to 1 MB).
- Validates file extensions and file sizes.
- Stores each submission locally as JSON, including the full agent analysis.

### 2. Historical Bug Knowledge Base
- Downloads sample bug reports from Mozilla Bugzilla.
- Inspects, cleans, and standardizes the collected data.
- Splits reports into text chunks (one chunk per bug).
- Generates 384-dimensional embeddings.
- Stores embeddings and metadata (bug id, component, status, resolution) in a persistent ChromaDB collection.

### 3. Semantic Retrieval
- Converts queries into embeddings.
- Searches the vector database for similar bug reports.
- Implemented as a reusable service: `src/services/historical_retriever.py`.

### 4. Analysis Agents

| Agent | Output |
|---|---|
| Triage Agent | Severity (Critical/High/Medium/Low), priority (P0-P3), affected component, confidence score, reasoning |
| Log Analysis Agent | Exception type, error message, failing file/class/method/line, probable code path, confidence score |
| Duplicate Detection Agent | Top matching resolved bugs with similarity scores and historical resolution summaries; surfaces team-confirmed fixes |
| Root Cause Agent | Cause hypothesis, confidence score, and supporting evidence from historical defects |
| Remediation Agent | Specific fix recommendations grounded in historical resolutions, root cause findings, and best practice guidelines |

Each agent runs in its own error-handled block, so one failing agent does not stop the rest of the pipeline.

### 5. Structured Findings Display
- Per-submission view showing severity, log analysis, root cause hypothesis, duplicate matches, and recommended fix.
- Clickable agent cards with a per-agent analysis modal.

### 6. Defect Pattern Analytics
- Identifies recurring bug themes, high-frequency affected components, and systemic issue patterns across all submissions.
- Available through `GET /analytics` and an analytics panel in the dashboard.

### 7. Knowledge Base Growth
- "Mark as resolved" lets a team add a confirmed fix back into the knowledge base.
- Confirmed fixes are stored with `source=user_confirmed` and are surfaced by the Duplicate Detection and Remediation agents on future similar bugs.
- Available through `POST /resolve` and `GET /kb-stats`.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serves the web interface |
| POST | `/submit` | Submits a bug report and returns the full agent analysis |
| GET | `/analytics` | Returns defect pattern analytics |
| POST | `/resolve` | Adds a confirmed fix to the knowledge base |
| GET | `/kb-stats` | Returns knowledge base statistics |
| GET | `/docs` | Swagger UI |

## Evaluation Results

End-to-end testing uses 10 test cases covering varied bug types and stack trace formats (`tests/test_cases.json`).

| Metric | Result |
|---|---|
| Component identification | 88% (7/8) |
| Severity classification | 90% (9/10) |
| Exception extraction | 100% (7/7) |
| Duplicate detection | 90% (9/10) |
| Recommendation relevance | 100% (10/10) |

Knowledge base size test (`tests/kb_size_test.py`):
- Average best-match similarity rose from 60.3% (10 entries) to 67.9% (62 entries).
- No false duplicates at the 85% similarity threshold.
- Confirmed fixes are only surfaced when similarity is 70% or higher.

Reports: `tests/test_report.md` and `tests/kb_size_report.md`.

### Known Limitations
- TC09: a network-related bug was classified as Network where UI was expected.
- TC10: a very vague report defaults to Medium severity.
- A true duplicate can score around 75-78%, below the 85% flagging threshold, so it is shown as related rather than flagged as a duplicate.
- The knowledge base is a small prototype dataset and benefits from further expansion.
- Agents are rule-based, so unusual stack trace formats may not be fully parsed.

## Demo

`demo/run_demo.py` runs five distinct bug submissions through the full agent pipeline.

- Output: `demo/demo_output.md`
- Raw results: `demo/demo_results.json`

## Project Structure

```text
intelligent-bug-diagnosis-platform/
│
├── docs/
│   ├── project-overview.md
│   ├── literature-review.md
│   ├── system-architecture.md
│   ├── agent-design.md
│   ├── knowledge-base-design.md
│   └── submission-module.md
│
├── research/
│   ├── bug-report-structure.md
│   ├── defect-analysis.md
│   ├── rag-architecture.md
│   └── semantic-similarity.md
│
├── datasets/
│   ├── raw/
│   ├── processed/
│   ├── submissions/
│   ├── vector_db/
│   ├── dataset-inspection.md
│   └── retrieval-evaluation.md
│
├── src/
│   ├── main.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── triage_agent.py
│   │   ├── log_analysis_agent.py
│   │   ├── duplicate_detection_agent.py
│   │   ├── root_cause_agent.py
│   │   └── remediation_agent.py
│   └── services/
│       ├── __init__.py
│       ├── historical_retriever.py
│       ├── pattern_analytics.py
│       └── kb_growth.py
│
├── frontend/
│   ├── index.html
│   ├── script.js
│   ├── style.css
│   ├── findings.css
│   ├── analytics.js
│   ├── analytics.css
│   ├── resolve.js
│   └── agents-view.js
│
├── tests/
│   ├── test_cases.json
│   ├── run_e2e.py
│   ├── kb_size_test.py
│   ├── test_report.md
│   └── kb_size_report.md
│
├── demo/
│   ├── run_demo.py
│   ├── demo_output.md
│   └── demo_results.json
│
├── download_mozilla.py
├── inspect_mozilla.py
├── clean_mozilla.py
├── verify_mozilla.py
├── chunk_mozilla.py
├── verify_chunks.py
├── generate_embeddings.py
├── store_embeddings.py
├── test_retrieval.py
├── test_duplicate_agent.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Setup

Requirements: Python 3.12 (other recent 3.x versions should also work).

Install dependencies:

```bash
pip install -r requirements.txt
```

### Build the Knowledge Base (one-time)

Run the pipeline scripts in order:

```bash
python download_mozilla.py
python inspect_mozilla.py
python clean_mozilla.py
python verify_mozilla.py
python chunk_mozilla.py
python verify_chunks.py
python generate_embeddings.py
python store_embeddings.py
python test_retrieval.py
```

## Running the Backend

From the project root:

```bash
uvicorn src.main:app --reload
```

Then open:

- Web interface: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

## Running the Tests

Start the backend first (in a separate terminal), then:

```bash
python tests/run_e2e.py
python tests/kb_size_test.py
```

## Running the Demo

With the backend running:

```bash
python demo/run_demo.py
```

## Future Work

- Expand the historical dataset beyond the current prototype size.
- Improve component classification for ambiguous network and UI bugs.
- Tune duplicate similarity thresholds on a larger dataset.
- Add optional LLM-based reasoning as an enhancement to the rule-based agents.
