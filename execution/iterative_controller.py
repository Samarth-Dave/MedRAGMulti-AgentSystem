"""
iterative_controller.py — i-MedRAG Iterative Loop Controller — MedRAG v2.0

Implements the i-MedRAG loop from:
  Xiong et al., "Improving RAG in Medicine with Iterative Follow-up Questions", PSB 2025.

Responsibilities:
  1. Run the full agent pipeline for the initial query.
  2. Read Agent 4's confidence output and needs_iteration flag.
  3. If needs_iteration=True AND iteration < MAX_ITERATIONS:
     a. Call Groq to generate 2–3 follow-up sub-questions targeting evidence gaps.
     b. Re-run Agent 2 → Agent 3 → Agent 4 for those sub-questions only.
     c. Merge new evidence into existing answer.
     d. Increment iteration depth.
  4. Continue until confidence >= threshold OR max iterations reached.
  5. Return final result dict with iteration_depth tracked.

Usage:
  Called by orchestrator.py replacing the direct bus.run() call.
  python -m execution.orchestrator --query "..." (wires automatically)

Reads from .env:
  GROQ_API_KEY
  GROQ_MODEL  (default: llama-3.1-8b-instant)
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Optional

from execution.models import (
    AgentID, AgentMessage, MessageType,
    Answer, QueryIntent,
)
from execution.llm_router import get_pool

log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
MAX_ITERATIONS  = 3
CONFIDENCE_TARGET = 0.75   # stop iterating when confidence reaches this

_FOLLOWUP_SYSTEM = """You are a medical research strategist.
Given a medical question, an initial answer, and the evidence grades it was based on,
generate 2–3 specific follow-up sub-questions that would retrieve better evidence
to increase confidence and improve the answer.

Focus on:
- Gaps in the current evidence (low-grade sources)
- Alternative treatments or conditions not covered
- Safety and contraindication aspects if applicable

Output ONLY a JSON array of strings, e.g.:
["What RCT evidence exists for X?", "Are there contraindications between Y and Z?"]
No explanation, just the JSON array."""


async def generate_followup_subqueries(
    original_query: str,
    answer_text: str,
    evidence_grades: list[str],
) -> list[str]:
    """
    Generate 2-3 targeted follow-up sub-questions to fill evidence gaps.
    Uses the pool at agent_idx=3 (IterCtrl slot). Falls back to empty list.
    """
    grade_summary = ", ".join(evidence_grades) if evidence_grades else "unknown"
    user_content  = (
        f"Original question: {original_query}\n\n"
        f"Current answer summary: {answer_text[:400]}\n\n"
        f"Evidence grades used: [{grade_summary}]\n\n"
        "Generate follow-up sub-questions to improve evidence quality."
    )
    try:
        response = await get_pool().complete(
            messages=[
                {"role": "system", "content": _FOLLOWUP_SYSTEM},
                {"role": "user",   "content": user_content},
            ],
            agent_idx=3,
            temperature=0.3,
            max_tokens=300,
        )
        content = response.choices[0].message.content.strip()
        match   = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
                subqueries = [q.strip() for q in parsed if q.strip()]
                log.info(f"[IterCtrl] Generated {len(subqueries)} follow-up sub-questions.")
                return subqueries[:3]
    except Exception as e:
        log.warning(f"[IterCtrl] Follow-up sub-query generation failed: {e}")
    return []


def merge_answers(base_answer: Answer, new_answer: Answer) -> Answer:
    """
    Merge a new iteration's answer into the base answer.
    - Combine answer_text (prefer new if more confident)
    - Merge citations (deduplicate by pmid/doi/nct_id)
    - Take best confidence
    - Merge KG paths
    - Update grades
    """
    # Merge citations, dedup by PMID/DOI/NCT
    seen_ids: set[str] = set()
    merged_citations = []
    for c in base_answer.citations + new_answer.citations:
        uid = c.pmid or c.doi or c.nct_id or c.title
        if uid not in seen_ids:
            seen_ids.add(uid)
            merged_citations.append(c)

    # Take higher confidence answer's text as primary
    if new_answer.confidence_score > base_answer.confidence_score:
        merged_text = new_answer.answer_text
    else:
        merged_text = base_answer.answer_text

    # Merge KG paths (deduplicate)
    merged_kg = list(dict.fromkeys(base_answer.kg_paths + new_answer.kg_paths))[:15]

    # Merge grades
    merged_grades = list(dict.fromkeys(base_answer.evidence_grades + new_answer.evidence_grades))

    return Answer(
        query=base_answer.query,
        answer_text=merged_text,
        citations=merged_citations,
        confidence_score=max(base_answer.confidence_score, new_answer.confidence_score),
        evidence_grades=merged_grades,
        is_safe=base_answer.is_safe and new_answer.is_safe,
        disclaimer=base_answer.disclaimer,
        iteration_depth=new_answer.iteration_depth,
        needs_iteration=False,  # we've iterated — done regardless
        kg_paths=merged_kg,
        self_rag_critique_rounds=max(
            base_answer.self_rag_critique_rounds,
            new_answer.self_rag_critique_rounds,
        ),
    )


class IterativeController:
    """
    i-MedRAG loop controller.
    Wires Agent 2 → Agent 3 → Agent 4 and iterates on low-confidence outputs.
    """

    def __init__(self, bus) -> None:
        self.bus = bus
        # LLM calls go through the shared pool (agent_idx=3)
        # No direct Groq client stored here.

    async def run(self, initial_message: AgentMessage, timeout: float = 180.0) -> AgentMessage:
        """
        Run the full pipeline with iterative refinement.
        Returns the terminal AgentMessage (ANSWER / REJECT / ESCALATE).
        """
        # ── Initial run ───────────────────────────────────────────────────────
        terminal = await self.bus.run(initial_message, timeout=timeout)

        if terminal.message_type != MessageType.ANSWER:
            return terminal   # REJECT or ESCALATE — no iteration possible

        answer: Answer = terminal.payload
        current_answer = answer
        iteration      = 0

        # F2 FIX: Retrieve the QueryIntent that Agent 1 produced.
        # initial_message.payload is a raw string query — Agent 1 converts it
        # to a QueryIntent. The bus stores the last INTENT message so we can
        # recover it. Fall back to constructing a minimal QueryIntent from the
        # raw string if the bus doesn't expose it.
        processed_intent: Optional[QueryIntent] = getattr(self.bus, "last_intent", None)

        log.info(
            f"[IterCtrl] Initial run complete. "
            f"confidence={answer.confidence_score:.3f}, "
            f"needs_iteration={answer.needs_iteration}"
        )

        # ── Iterative refinement loop ─────────────────────────────────────────
        while (
            current_answer.needs_iteration
            and iteration < MAX_ITERATIONS
            and current_answer.confidence_score < CONFIDENCE_TARGET
        ):
            iteration += 1
            log.info(
                f"[IterCtrl] Starting iteration {iteration}/{MAX_ITERATIONS}. "
                f"Current confidence: {current_answer.confidence_score:.3f}"
            )

            # Step 1: Generate follow-up sub-questions
            followup_queries = await generate_followup_subqueries(
                original_query=current_answer.query,
                answer_text=current_answer.answer_text,
                evidence_grades=current_answer.evidence_grades,
            )

            if not followup_queries:
                log.info("[IterCtrl] No follow-up sub-questions generated. Stopping iteration.")
                break

            # Step 2: Build a new QueryIntent from original, focused on follow-up sub-queries
            # F2 FIX: use the real QueryIntent captured from the bus (Agent 1 output),
            # not initial_message.payload which is the raw string.
            if processed_intent is not None and hasattr(processed_intent, "raw_query"):
                followup_intent = processed_intent.model_copy(
                    update={"sub_queries": followup_queries}
                )
            elif hasattr(initial_message.payload, "raw_query"):
                # Fallback: initial_message.payload happened to already be a QueryIntent
                followup_intent = initial_message.payload.model_copy(
                    update={"sub_queries": followup_queries}
                )
            else:
                # Last resort: build a minimal QueryIntent from the raw string
                try:
                    followup_intent = QueryIntent(
                        raw_query=str(initial_message.payload),
                        sub_queries=followup_queries,
                        entities=[],
                        primary_cuis=[],
                        intent_type="general",
                    )
                    log.info("[IterCtrl] Built minimal QueryIntent from raw string for follow-up.")
                except Exception as qi_err:
                    log.warning(f"[IterCtrl] Cannot build followup intent: {qi_err} — skipping.")
                    break

            # Step 3: Re-run Agent 2 → Agent 3 → Agent 4 for follow-up questions
            self.bus.reset()
            followup_initial = AgentMessage(
                sender=AgentID.ITERATIVE_CONTROLLER,
                recipient=AgentID.RETRIEVAL,
                message_type=MessageType.ITERATE,
                payload=followup_intent,
                iteration=iteration,
            )

            try:
                followup_terminal = await self.bus.run(followup_initial, timeout=timeout * 0.7)
            except Exception as e:
                log.error(f"[IterCtrl] Iteration {iteration} failed: {e}")
                break

            if followup_terminal.message_type != MessageType.ANSWER:
                log.info(
                    f"[IterCtrl] Iteration {iteration} did not produce an answer "
                    f"({followup_terminal.message_type}). Stopping."
                )
                break

            new_answer: Answer = followup_terminal.payload
            new_answer = new_answer.model_copy(update={"iteration_depth": iteration})

            # Step 4: Merge new evidence into current answer
            current_answer = merge_answers(current_answer, new_answer)
            log.info(
                f"[IterCtrl] After iteration {iteration}: "
                f"confidence={current_answer.confidence_score:.3f}, "
                f"citations={len(current_answer.citations)}"
            )

        log.info(
            f"[IterCtrl] Final: confidence={current_answer.confidence_score:.3f}, "
            f"iteration_depth={current_answer.iteration_depth}"
        )

        # Return final terminal message with merged answer
        return AgentMessage(
            sender=AgentID.ITERATIVE_CONTROLLER,
            recipient=AgentID.ORCHESTRATOR,
            message_type=MessageType.ANSWER,
            payload=current_answer,
            iteration=current_answer.iteration_depth,
        )
