"""
orchestrator.py — Top-level runner for the Medical QA multi-agent system — MedRAG v2.0

v2: Wires in the IterativeController between Agent 4 output and final answer.
The iterative controller runs the i-MedRAG loop if confidence < 0.75 (max 3 iterations).

Usage:
    python -m execution.orchestrator --query "What are first-line treatments for Type 2 diabetes?"
    python -m execution.orchestrator --query "What is the best pizza?" --log-level DEBUG
    python -m execution.orchestrator --query "..." --no-iterate  # disable i-MedRAG loop
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import warnings

from execution.utils import log
from execution.models import AgentID, AgentMessage, MessageType, Answer
from execution.message_bus import MessageBus
from execution.agent1_query_analyzer import QueryAnalyzerAgent
from execution.agent2_retrieval_specialist import RetrievalSpecialistAgent
from execution.agent3_validation_specialist import ValidationSpecialistAgent, preload_cross_encoder
from execution.agent4_synthesis_agent import SynthesisAgent
from execution.iterative_controller import IterativeController
from execution.llm_router import build_pool


def build_bus() -> MessageBus:
    """Instantiate all agents and register them on the message bus."""
    bus    = MessageBus()
    agent1 = QueryAnalyzerAgent()
    agent2 = RetrievalSpecialistAgent()
    agent3 = ValidationSpecialistAgent()
    agent4 = SynthesisAgent()

    bus.register(AgentID.QUERY_ANALYZER, agent1.handle)
    bus.register(AgentID.RETRIEVAL,      agent2.handle)
    bus.register(AgentID.VALIDATION,     agent3.handle)
    bus.register(AgentID.SYNTHESIS,      agent4.handle)
    return bus


async def run_query(
    query: str,
    timeout: float = 180.0,
    use_iterative: bool = True,
) -> dict:
    """
    Run a single query through the multi-agent system (v2: with iterative controller).
    Returns a dict suitable for JSON serialization.
    """
    bus = build_bus()

    initial_message = AgentMessage(
        sender=AgentID.ORCHESTRATOR,
        recipient=AgentID.QUERY_ANALYZER,
        message_type=MessageType.QUERY,
        payload=query,
    )

    log.info(f"[Orchestrator] Query: '{query}'")

    try:
        if use_iterative:
            # v2: Route through iterative controller (i-MedRAG loop)
            controller = IterativeController(bus)
            terminal   = await controller.run(initial_message, timeout=timeout)
        else:
            # Direct run (no iteration)
            terminal = await bus.run(initial_message, timeout=timeout)
    except TimeoutError as e:
        return {
            "status":  "error",
            "type":    "timeout",
            "message": str(e),
            "query":   query,
        }

    # ── Format terminal message ───────────────────────────────────────────────
    if terminal.message_type == MessageType.ANSWER:
        answer: Answer = terminal.payload
        result = {
            "status":              "answered",
            "query":               query,
            "answer":              answer.answer_text,
            "confidence_score":    round(answer.confidence_score, 3),
            "evidence_grades":     answer.evidence_grades,
            "citations":           [c.model_dump(exclude_none=True) for c in answer.citations],
            "disclaimer":          answer.disclaimer,
        }
        if logging.getLogger().getEffectiveLevel() <= logging.DEBUG:
            result["_debug"] = {
                "iteration_depth": answer.iteration_depth,
                "kg_paths": answer.kg_paths,
                "self_rag_rounds": answer.self_rag_critique_rounds,
            }
        return result

    if terminal.message_type == MessageType.REJECT:
        return {
            "status": "rejected",
            "query":  query,
            "reason": terminal.reason,
        }

    if terminal.message_type == MessageType.ESCALATE:
        intent = terminal.payload
        return {
            "status":               "escalated",
            "query":                query,
            "reason":               terminal.reason,
            "clarification_needed": (
                intent.clarification_needed if hasattr(intent, "clarification_needed") else None
            ),
        }

    return {
        "status":       "unknown",
        "query":        query,
        "message_type": str(terminal.message_type),
        "reason":       terminal.reason,
    }


def main() -> None:
    # ── Suppress noisy third-party library output ────────────────────────────
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["TRANSFORMERS_VERBOSITY"] = "error"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    os.environ["SENTENCE_TRANSFORMERS_HOME"] = os.path.join(
        os.path.expanduser("~"), ".cache", "sentence_transformers"
    )

    warnings.filterwarnings("ignore", category=FutureWarning, module="spacy")
    logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
    logging.getLogger("transformers").setLevel(logging.ERROR)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    parser = argparse.ArgumentParser(description="Medical QA Multi-Agent System v2.0")
    parser.add_argument("--query",      required=True,    help="The medical question to answer")
    parser.add_argument("--timeout",    type=float, default=180.0,  help="Timeout in seconds")
    parser.add_argument("--log-level",  default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--no-iterate", action="store_true",
                        help="Disable i-MedRAG iterative loop (use direct pipeline only)")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    # ── CRITICAL: Preload ALL sentence-transformer models BEFORE asyncio.run() ─────
    # On Windows, sentence_transformers fetches processor_config.json during init.
    # If this runs inside an asyncio event loop, the internal httpx sync client
    # conflicts with our async httpx clients → WinError 10054 / RuntimeError.
    # Both BioLORD (Agent 2) and MiniLM cross-encoder (Agent 3) must be preloaded.
    from execution.agent2_retrieval_specialist import preload_embedding_model
    log.info("[Orchestrator] Pre-loading embedding model (sync, before event loop)…")
    ok = preload_embedding_model()
    if ok:
        log.info("[Orchestrator] Embedding model ready ✓")
    else:
        log.warning(
            "[Orchestrator] Embedding model unavailable — "
            "BM25+credibility fallback will be used."
        )

    log.info("[Orchestrator] Pre-loading cross-encoder (sync, before event loop)…")
    ce_ok = preload_cross_encoder()
    if ce_ok:
        log.info("[Orchestrator] Cross-encoder ready ✓")
    else:
        log.warning(
            "[Orchestrator] Cross-encoder unavailable — "
            "credibility-sort fallback will be used for re-ranking."
        )

    # ── Build LLM pool (logs slot list; no health checks) ──────────────────────
    build_pool()

    result = asyncio.run(
        run_query(args.query, timeout=args.timeout, use_iterative=not args.no_iterate)
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if result["status"] in ("rejected", "error"):
        sys.exit(1)


if __name__ == "__main__":
    main()
