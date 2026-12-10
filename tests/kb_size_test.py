import json
import random
import sys
from pathlib import Path

# Allow "from src..." imports when running from the project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import chromadb
import numpy as np

from src.agents.duplicate_detection_agent import DUPLICATE_THRESHOLD
from src.services.historical_retriever import (
    COLLECTION_NAME,
    VECTOR_DB_PATH,
    _get_model,
    distance_to_similarity,
)

CASES_FILE = Path("tests/test_cases.json")
RESULTS_FILE = Path("tests/test_results.json")
OUT_FILE = Path("tests/kb_size_report.md")

SIZES = [10, 20, 40]      # the full size is added automatically
TRIALS = 5                # random samples per size
SEED = 42
RELATED_THRESHOLD = 70.0  # "closely related" level on the app's scale


def query_text(case, variant):
    if variant == "title+description":
        return f"{case['title']}\n{case['description']}"[:2000]
    return f"{case['title']}\n{case['description']}\n{case['file_content']}"[:2000]


def best_distances(queries, kb, idx, metric):
    sub = kb[idx]
    if metric == "cosine":
        qn = queries / np.linalg.norm(queries, axis=1, keepdims=True)
        sn = sub / np.linalg.norm(sub, axis=1, keepdims=True)
        return (1 - qn @ sn.T).min(axis=1)
    return ((sub[None, :, :] - queries[:, None, :]) ** 2).sum(axis=2).min(axis=1)


def similarities(queries, kb, idx, metric):
    """Best-match similarity (%) per query, using the app's own formula."""
    return [distance_to_similarity(float(d)) for d in best_distances(queries, kb, idx, metric)]


def detect_metric(collection, kb, q):
    """Compare the collection's real distance with both candidate formulas."""
    real = collection.query(query_embeddings=[q.tolist()], n_results=1)["distances"][0][0]
    qn = q / np.linalg.norm(q)
    kn = kb / np.linalg.norm(kb, axis=1, keepdims=True)
    d_cos = float(1 - (kn @ qn).max())
    d_l2 = float(((kb - q) ** 2).sum(axis=1).min())
    return "cosine" if abs(real - d_cos) < abs(real - d_l2) else "l2"


def main():
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))

    collection = chromadb.PersistentClient(path=str(VECTOR_DB_PATH)).get_collection(COLLECTION_NAME)
    data = collection.get(include=["embeddings"])
    kb = np.array(data["embeddings"], dtype=float)
    full = len(data["ids"])
    print(f"Full knowledge base: {full} entries")

    model = _get_model()

    first = np.array(model.encode(query_text(cases[0], "title+description+log")), dtype=float)
    metric = detect_metric(collection, kb, first)
    print(f"Detected distance type: {metric}")

    # Which query format does the app really use? Compare with the e2e run.
    app_top = {}
    if RESULTS_FILE.exists():
        for r in json.loads(RESULTS_FILE.read_text(encoding="utf-8")):
            if "error" not in r:
                app_top[r["id"]] = r.get("top_similarity", 0)

    variants = ["title+description+log", "title+description"]
    encoded, errors = {}, {}
    for variant in variants:
        q = model.encode([query_text(c, variant) for c in cases])
        encoded[variant] = np.array(q, dtype=float)
        mine = similarities(encoded[variant], kb, list(range(full)), metric)
        diffs = [abs(m - app_top[c["id"]]) for m, c in zip(mine, cases) if c["id"] in app_top]
        errors[variant] = sum(diffs) / len(diffs) if diffs else 999
        print(f"Query format '{variant}': average gap vs app = {round(errors[variant], 1)} points")

    variant = min(errors, key=errors.get)
    queries = encoded[variant]
    print(f"Using query format: {variant}\n")

    sizes = [s for s in SIZES if s < full] + [full]
    expect = [c["expect_duplicate"] for c in cases]
    rows = []

    for size in sizes:
        trials = 1 if size == full else TRIALS
        avg_top, flagged, related, false_flag = [], [], [], []

        for t in range(trials):
            if size == full:
                idx = list(range(full))
            else:
                idx = random.Random(SEED + t).sample(range(full), size)
            top = similarities(queries, kb, idx, metric)
            avg_top.append(sum(top) / len(top))
            flagged.append(sum(1 for s, e in zip(top, expect) if e and s >= DUPLICATE_THRESHOLD))
            related.append(sum(1 for s, e in zip(top, expect) if e and s >= RELATED_THRESHOLD))
            false_flag.append(sum(1 for s, e in zip(top, expect) if (not e) and s >= RELATED_THRESHOLD))

        rows.append({
            "size": size,
            "trials": trials,
            "avg_top": round(sum(avg_top) / trials, 1),
            "flagged": round(sum(flagged) / trials, 1),
            "related": round(sum(related) / trials, 1),
            "false_flag": round(sum(false_flag) / trials, 1),
        })

    expected_dups = sum(expect)
    non_dups = len(cases) - expected_dups
    lines = [
        "# Knowledge Base Size Test",
        "",
        f"Test cases: {len(cases)} ({expected_dups} expected duplicate). "
        f"Similarity uses the app's own formula (distance type: {metric}). "
        f"App duplicate threshold: {DUPLICATE_THRESHOLD}%. Query format matched to the app: {variant}.",
        "Smaller sizes are random samples of the full knowledge base (averaged over trials).",
        "",
        f"| KB entries | Trials | Avg best-match similarity (%) | Duplicate found at app threshold (>= {DUPLICATE_THRESHOLD}%) | Duplicate found at >= {RELATED_THRESHOLD}% | Unrelated bugs wrongly >= {RELATED_THRESHOLD}% |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['size']} | {r['trials']} | {r['avg_top']} | "
            f"{r['flagged']} / {expected_dups} | {r['related']} / {expected_dups} | {r['false_flag']} / {non_dups} |"
        )

    full_top = similarities(queries, kb, list(range(full)), metric)
    lines += ["", "## Per-case check at full size (this script vs the app's e2e run)", "",
              "| Case | Expected duplicate | This script (%) | App e2e run (%) |", "|---|---|---|---|"]
    for c, s in zip(cases, full_top):
        lines.append(f"| {c['id']} | {c['expect_duplicate']} | {s} | {app_top.get(c['id'], 'n/a')} |")

    OUT_FILE.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved: {OUT_FILE}")


if __name__ == "__main__":
    main()