"""
orchestrator.py — Top-level runner for the Medical QA multi-agent system.

Wires up all 4 agents, starts the async MessageBus, and feeds a user query.
Prints the final Answer (or reject/escalate reason) as JSON to stdout.

Usage:
    python execution/orchestrator.py --query "What are first-line treatments for Type 2 diabetes?"
    python execution/orchestrator.py --query "What is the best pizza topping?"  # REJECT demo
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

from execution.utils import log
from execution.models import AgentID, AgentMessage, MessageType, Answer
from execution.message_bus import MessageBus
from execution.agent1_query_analyzer import QueryAnalyzerAgent
from execution.agent2_retrieval_specialist import RetrievalSpecialistAgent
from execution.agent3_validation_specialist import ValidationSpecialistAgent
from execution.agent4_synthesis_agent import SynthesisAgent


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


async def run_query(query: str, timeout: float = 120.0) -> dict:
    """
    Run a single query through the multi-agent system.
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
        terminal = await bus.run(initial_message, timeout=timeout)
    except TimeoutError as e:
        return {
            "status": "error",
            "type": "timeout",
            "message": str(e),
            "query": query,
        }

    # ── Format terminal message ───────────────────────────────────────────────
    if terminal.message_type == MessageType.ANSWER:
        answer: Answer = terminal.payload
        return {
            "status": "answered",
            "query": query,
            "answer": answer.answer_text,
            "confidence_score": answer.confidence_score,
            "evidence_grades": answer.evidence_grades,
            "citations": [c.model_dump(exclude_none=True) for c in answer.citations],
            "disclaimer": answer.disclaimer,
        }

    if terminal.message_type == MessageType.REJECT:
        return {
            "status": "rejected",
            "query": query,
            "reason": terminal.reason,
        }

    if terminal.message_type == MessageType.ESCALATE:
        intent = terminal.payload
        return {
            "status": "escalated",
            "query": query,
            "reason": terminal.reason,
            "clarification_needed": (
                intent.clarification_needed if hasattr(intent, "clarification_needed") else None
            ),
        }

    return {
        "status": "unknown",
        "query": query,
        "message_type": str(terminal.message_type),
        "reason": terminal.reason,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Medical QA Multi-Agent System")
    parser.add_argument("--query", required=True, help="The medical question to answer")
    parser.add_argument("--timeout", type=float, default=120.0, help="Timeout in seconds")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    result = asyncio.run(run_query(args.query, timeout=args.timeout))
    print(json.dumps(result, indent=2, ensure_ascii=False))

    # Exit 1 if rejected/escalated so callers can detect non-answers
    if result["status"] in ("rejected", "error"):
        sys.exit(1)


if __name__ == "__main__":
    main()
