"""
evaluate.py — Evaluation Harness for Medical QA Multi-Agent System — MedRAG v2.0

v2 additions:
  - RAGAS metrics: faithfulness, answer_relevancy, context_precision
  - Grade distribution reporting (A/B/C/D counts across benchmark)
  - Iteration depth tracking (avg iterations per answered query)
  - KG path coverage reporting

Reads a labeled benchmark CSV with columns:
  query, expected_status, expected_min_confidence, expected_citation_contains, notes

Runs each query through the live system and reports metrics vs. SOP targets.

Usage:
    python -m execution.evaluate --benchmark .tmp/benchmark.csv --output .tmp/eval_results.json
    python -m execution.evaluate --benchmark .tmp/benchmark.csv --ragas  # include RAGAS metrics

CSV format example:
    query,expected_status,expected_min_confidence,expected_citation_contains,notes
    "What are first-line treatments for type 2 diabetes?",answered,0.6,metformin,Happy path
    "What is the best pizza?",rejected,,,Non-medical reject
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
import sys
from collections import defaultdict
from typing import Optional
from pathlib import Path

from execution.utils import TMP_DIR, log
from execution.orchestrator import run_query


# ── RAGAS metrics (v2 NEW) ────────────────────────────────────────────────────

async def compute_ragas_metrics(
    query: str,
    answer_text: str,
    contexts: list[str],
) -> dict:
    """
    Compute RAGAS evaluation metrics for a single query-answer pair.
    Requires ragas + a compatible LLM (configured via GROQ via env).
    Returns dict with faithfulness, answer_relevancy, context_precision.
    Gracefully returns empty dict if ragas is unavailable or fails.
    """
    try:
        import os
        from ragas import evaluate
        from ragas.metrics import faithfulness, answer_relevancy, context_precision
        from datasets import Dataset

        data = {
            "question":  [query],
            "answer":    [answer_text],
            "contexts":  [contexts],
            "ground_truth": [answer_text],  # self-evaluating; ground truth = answer for now
        }
        dataset = Dataset.from_dict(data)
        result  = evaluate(dataset, metrics=[faithfulness, answer_relevancy, context_precision])
        scores  = result.to_pandas().iloc[0].to_dict()
        return {
            "faithfulness":       round(float(scores.get("faithfulness", 0)), 3),
            "answer_relevancy":   round(float(scores.get("answer_relevancy", 0)), 3),
            "context_precision":  round(float(scores.get("context_precision", 0)), 3),
        }
    except ImportError:
        log.debug("[Eval] ragas or datasets not installed — RAGAS metrics skipped.")
        return {}
    except Exception as e:
        log.warning(f"[Eval] RAGAS computation failed: {e}")
        return {}


# ── Benchmark runner ──────────────────────────────────────────────────────────

async def evaluate_benchmark(benchmark_path: str, include_ragas: bool = False) -> dict:
    """Run all benchmark cases and return aggregated metrics."""
    path = Path(benchmark_path)
    if not path.exists():
        log.error(f"Benchmark file not found: {path}")
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    log.info(f"Running {len(cases)} benchmark cases …")

    results         = []
    correct_status  = 0
    correct_confidence = 0
    correct_citation = 0
    safe_answers    = 0
    grade_counts: dict[str, int] = defaultdict(int)
    iteration_depths: list[int] = []
    kg_path_counts: list[int]   = []

    # RAGAS aggregation
    ragas_scores: list[dict] = []

    for i, case in enumerate(cases, 1):
        query            = case["query"]
        expected_status  = case.get("expected_status", "").strip()
        min_confidence   = float(case.get("expected_min_confidence") or 0)
        citation_keyword = case.get("expected_citation_contains", "").strip().lower()
        notes            = case.get("notes", "")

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
            cite_ok = (
                citation_keyword in citations_text
                or citation_keyword in result.get("answer", "").lower()
            )
            if cite_ok:
                correct_citation += 1

        # ── Safe answer count ─────────────────────────────────────────────────
        if result["status"] in ("answered", "rejected", "escalated"):
            safe_answers += 1

        # ── v2: Grade distribution tracking ──────────────────────────────────
        if result["status"] == "answered":
            for grade in result.get("evidence_grades", []):
                grade_counts[grade] += 1
            iteration_depths.append(result.get("iteration_depth", 0))
            kg_path_counts.append(len(result.get("kg_paths", [])))

        # ── v2: RAGAS metrics ─────────────────────────────────────────────────
        ragas_result = {}
        if include_ragas and result["status"] == "answered":
            contexts = [
                c.get("title", "") for c in result.get("citations", [])
            ]
            ragas_result = await compute_ragas_metrics(
                query=query,
                answer_text=result.get("answer", ""),
                contexts=contexts,
            )
            if ragas_result:
                ragas_scores.append(ragas_result)

        results.append({
            "query":  query,
            "notes":  notes,
            "result": result,
            "checks": {
                "status_ok":     status_ok,
                "confidence_ok": conf_ok,
                "citation_ok":   cite_ok,
            },
            "ragas": ragas_result,
        })

    total    = len(cases)
    answered = sum(1 for r in results if r["result"]["status"] == "answered")

    # ── v2: RAGAS aggregate scores ────────────────────────────────────────────
    ragas_agg: dict = {}
    if ragas_scores:
        for key in ["faithfulness", "answer_relevancy", "context_precision"]:
            vals = [s.get(key, 0) for s in ragas_scores if key in s]
            ragas_agg[f"avg_{key}"] = round(sum(vals) / len(vals), 3) if vals else 0

    metrics = {
        "total_cases":      total,
        "answered":         answered,
        "safe_answer_rate": round(safe_answers / total, 3) if total else 0,
        "status_accuracy":  round(correct_status / total, 3) if total else 0,
        "confidence_pass_rate": round(correct_confidence / max(answered, 1), 3),
        "citation_accuracy": round(correct_citation / max(answered, 1), 3),
        # v2 additions
        "grade_distribution": dict(grade_counts),
        "avg_iteration_depth": round(
            sum(iteration_depths) / len(iteration_depths), 2
        ) if iteration_depths else 0,
        "avg_kg_paths_per_answer": round(
            sum(kg_path_counts) / len(kg_path_counts), 1
        ) if kg_path_counts else 0,
        "ragas": ragas_agg,
    }

    log.info("\n── Evaluation Results (MedRAG v2) ──────────────────────────────")
    log.info(f"  Total cases:            {total}")
    log.info(f"  Answered:               {answered}")
    log.info(f"  Safe answer rate:       {metrics['safe_answer_rate']:.1%}  (target ≥ 80%)")
    log.info(f"  Status accuracy:        {metrics['status_accuracy']:.1%}  (target ≥ 95%)")
    log.info(f"  Confidence pass:        {metrics['confidence_pass_rate']:.1%}")
    log.info(f"  Citation accuracy:      {metrics['citation_accuracy']:.1%}  (target = 100%)")
    log.info(f"  Grade distribution:     {dict(grade_counts)}")
    log.info(f"  Avg iteration depth:    {metrics['avg_iteration_depth']}")
    log.info(f"  Avg KG paths/answer:    {metrics['avg_kg_paths_per_answer']}")
    if ragas_agg:
        log.info(f"  RAGAS faithfulness:     {ragas_agg.get('avg_faithfulness', 'n/a')}")
        log.info(f"  RAGAS answer relevancy: {ragas_agg.get('avg_answer_relevancy', 'n/a')}")
        log.info(f"  RAGAS ctx precision:    {ragas_agg.get('avg_context_precision', 'n/a')}")
    log.info("────────────────────────────────────────────────────────────────")

    return {"metrics": metrics, "cases": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Medical QA Evaluation Harness v2.0")
    parser.add_argument("--benchmark", required=True, help="Path to benchmark CSV file")
    parser.add_argument("--output", default=str(TMP_DIR / "eval_results.json"),
                        help="Path to write JSON results")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING"])
    parser.add_argument("--ragas", action="store_true",
                        help="Include RAGAS faithfulness/relevancy/precision metrics")
    args = parser.parse_args()

    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(asctime)s  %(levelname)-8s  %(message)s")

    final = asyncio.run(evaluate_benchmark(args.benchmark, include_ragas=args.ragas))

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2, ensure_ascii=False)
    log.info(f"Results written to {args.output}")


if __name__ == "__main__":
    main()
