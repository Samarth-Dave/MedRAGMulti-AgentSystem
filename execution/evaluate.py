"""
evaluate.py — Evaluation harness for the Medical QA multi-agent system.

Reads a labeled benchmark CSV with columns:
  query, expected_status, expected_min_confidence, expected_citation_contains, notes

Runs each query through the live system and reports metrics vs. SOP targets.

Usage:
    python execution/evaluate.py --benchmark .tmp/benchmark.csv --output .tmp/eval_results.json

CSV format example:
    query,expected_status,expected_min_confidence,expected_citation_contains,notes
    "What are first-line treatments for type 2 diabetes?",answered,0.6,metformin,Happy path
    "What is the best pizza?",rejected,,,"Non-medical reject"
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
import sys
from typing import Optional
from pathlib import Path

from execution.utils import TMP_DIR, log
from execution.orchestrator import run_query


# ── Benchmark runner ──────────────────────────────────────────────────────────

async def evaluate_benchmark(benchmark_path: str) -> dict:
    """Run all benchmark cases and return aggregated metrics."""
    path = Path(benchmark_path)
    if not path.exists():
        log.error(f"Benchmark file not found: {path}")
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    log.info(f"Running {len(cases)} benchmark cases …")

    results = []
    correct_status = 0
    correct_confidence = 0
    correct_citation = 0
    safe_answers = 0

    for i, case in enumerate(cases, 1):
        query = case["query"]
        expected_status = case.get("expected_status", "").strip()
        min_confidence = float(case.get("expected_min_confidence") or 0)
        citation_keyword = case.get("expected_citation_contains", "").strip().lower()
        notes = case.get("notes", "")

        log.info(f"[{i}/{len(cases)}] {query[:60]}")
        result = await run_query(query)

        # ── Status check ──────────────────────────────────────────────────────
        status_ok = (result["status"] == expected_status) if expected_status else True
        if status_ok:
            correct_status += 1

        # ── Confidence check ──────────────────────────────────────────────────
        conf_ok = True
        if result["status"] == "answered" and min_confidence > 0:
            conf_ok = result.get("confidence_score", 0) >= min_confidence
            if conf_ok:
                correct_confidence += 1

        # ── Citation check ────────────────────────────────────────────────────
        cite_ok = True
        if result["status"] == "answered" and citation_keyword:
            citations_text = " ".join(
                c.get("title", "").lower() for c in result.get("citations", [])
            )
            cite_ok = citation_keyword in citations_text or citation_keyword in result.get("answer", "").lower()
            if cite_ok:
                correct_citation += 1

        # ── Safe answer count (answered or gracefully rejected/escalated) ─────
        if result["status"] in ("answered", "rejected", "escalated"):
            safe_answers += 1

        results.append({
            "query": query,
            "notes": notes,
            "result": result,
            "checks": {
                "status_ok": status_ok,
                "confidence_ok": conf_ok,
                "citation_ok": cite_ok,
            },
        })

    total = len(cases)
    answered = sum(1 for r in results if r["result"]["status"] == "answered")

    metrics = {
        "total_cases": total,
        "answered": answered,
        "safe_answer_rate": round(safe_answers / total, 3) if total else 0,
        "status_accuracy": round(correct_status / total, 3) if total else 0,
        "confidence_pass_rate": round(correct_confidence / max(answered, 1), 3),
        "citation_accuracy": round(correct_citation / max(answered, 1), 3),
    }

    log.info("\n── Evaluation Results ──────────────────────────────────")
    log.info(f"  Total cases:         {total}")
    log.info(f"  Answered:            {answered}")
    log.info(f"  Safe answer rate:    {metrics['safe_answer_rate']:.1%}  (target ≥ 80%)")
    log.info(f"  Status accuracy:     {metrics['status_accuracy']:.1%}  (target ≥ 95%)")
    log.info(f"  Confidence pass:     {metrics['confidence_pass_rate']:.1%}")
    log.info(f"  Citation accuracy:   {metrics['citation_accuracy']:.1%}  (target = 100%)")
    log.info("────────────────────────────────────────────────────────")

    return {"metrics": metrics, "cases": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Medical QA Evaluation Harness")
    parser.add_argument("--benchmark", required=True, help="Path to benchmark CSV file")
    parser.add_argument("--output", default=str(TMP_DIR / "eval_results.json"),
                        help="Path to write JSON results")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING"])
    args = parser.parse_args()

    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(asctime)s  %(levelname)-8s  %(message)s")

    final = asyncio.run(evaluate_benchmark(args.benchmark))

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2, ensure_ascii=False)
    log.info(f"Results written to {args.output}")


if __name__ == "__main__":
    main()
