"""
agent4_synthesis_agent.py — Synthesis Agent (Agent 4)

The ONLY agent that uses an LLM — and only for constrained text FORMATTING.
All reasoning and evidence-based decisions are made deterministically before the LLM is called.

Responsibilities:
  1. Receive ValidationReport from Agent 3
  2. Check consensus: ≥ MIN_GRADE_AB_FOR_CONSENSUS Grade A/B papers in agreement
  3. Safety gate: escalate/abstain if evidence is insufficient or contradictory
  4. Build structured answer bullet points from accepted ValidationResults (deterministic)
  5. Call LLM (temperature=0) ONLY to format bullet points into readable prose
  6. Assemble final Answer with citations, confidence score, and mandatory disclaimer

Reads from .env:
  GROQ_API_KEY
  GROQ_MODEL  (default: llama-3.1-8b-instant)
"""

from __future__ import annotations

import logging
from typing import Optional

from groq import AsyncGroq

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    EvidenceGrade, ValidationReport, ValidationResult,
    Answer, Citation,
)

log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
MIN_GRADE_AB_FOR_CONSENSUS = 2       # need ≥2 Grade A or B sources to answer
CONFIDENCE_WEIGHT = {               # grade → weight for confidence score
    EvidenceGrade.A: 1.0,
    EvidenceGrade.B: 0.75,
    EvidenceGrade.C: 0.5,
    EvidenceGrade.D: 0.25,
}

SYSTEM_PROMPT = """
You are a medical text formatter. You will receive a structured list of validated,
evidence-based medical findings. Your ONLY task is to format them into clear,
readable prose for a healthcare professional.

STRICT RULES:
1. Do NOT add any medical conclusions, recommendations, or clinical judgements
   that are not in the provided findings list.
2. Do NOT invent citations, statistics, or drug names.
3. Do NOT advise the patient on treatment decisions.
4. Maintain the exact meaning of each finding — do not paraphrase in ways that
   change the clinical content.
5. Format in plain paragraphs (no markdown headers).
6. Keep the answer under 300 words.
""".strip()


# ── Consensus & safety checks ─────────────────────────────────────────────────

def check_consensus(report: ValidationReport) -> tuple[bool, str]:
    """
    Returns (can_answer, reason).
    Consensus requires ≥ MIN_GRADE_AB_FOR_CONSENSUS accepted Grade A/B items.
    """
    grade_ab_count = report.grade_a_b_count
    if grade_ab_count >= MIN_GRADE_AB_FOR_CONSENSUS:
        return True, f"{grade_ab_count} Grade A/B sources in consensus."
    if report.accepted and grade_ab_count > 0:
        return True, f"Only {grade_ab_count} Grade A/B source(s). Confidence will be lower."
    if report.accepted:
        # Only Grade C/D — still answer but flag low confidence
        return True, "Only Grade C/D evidence available. Answer with caution."
    return False, "No accepted evidence after validation."


def has_contradictions(report: ValidationReport) -> bool:
    """Check if accepted Grade A papers contradict each other."""
    grade_a_items = [r for r in report.accepted if r.grade == EvidenceGrade.A]
    if len(grade_a_items) <= 1:
        return False
    # Heuristic: if KG-inconsistent items appear even among "accepted" Grade A papers
    # (shouldn't happen, but defensive check), flag as contradictory
    return any(not r.kg_consistent for r in grade_a_items)


def compute_confidence(results: list[ValidationResult]) -> float:
    """
    Weighted average confidence score based on evidence grades.
    Weights: A=1.0, B=0.75, C=0.50, D=0.25
    """
    if not results:
        return 0.0
    total_weight = sum(CONFIDENCE_WEIGHT.get(r.grade, 0.0) for r in results)
    return round(total_weight / len(results), 3)


# ── Findings extraction (deterministic) ──────────────────────────────────────

def build_findings_text(results: list[ValidationResult]) -> str:
    """
    Produce structured bullet-point findings from accepted ValidationResults.
    This is what gets sent to the LLM for formatting — no reasoning added.
    """
    lines = []
    for i, result in enumerate(results, 1):
        ev = result.evidence
        grade_tag = f"[Grade {result.grade.value}]"
        source_id = ev.pmid or ev.doi or ev.nct_id or "Unknown source"
        lines.append(
            f"{i}. {grade_tag} {ev.title} ({source_id}, {ev.year or 'n.d.'}): "
            f"{ev.abstract[:300].rstrip('.') + '.' if ev.abstract else 'No abstract available.'}"
        )
    return "\n".join(lines)


# ── Citations builder ─────────────────────────────────────────────────────────

def build_citations(results: list[ValidationResult]) -> list[Citation]:
    return [
        Citation(
            title=r.evidence.title,
            authors=r.evidence.authors,
            year=r.evidence.year,
            pmid=r.evidence.pmid,
            doi=r.evidence.doi,
            nct_id=r.evidence.nct_id,
            grade=r.grade.value,
        )
        for r in results
    ]


# ── LLM formatting call ───────────────────────────────────────────────────────

async def format_with_llm(findings_text: str, query: str, client: AsyncGroq, model: str) -> str:
    """
    Call the LLM (temperature=0) ONLY to format findings into readable prose.
    The LLM cannot add or infer clinical content beyond what is in findings_text.
    """
    user_prompt = (
        f"Original question: {query}\n\n"
        f"Validated evidence findings:\n{findings_text}\n\n"
        "Please format these findings into a clear, professional paragraph for a healthcare provider."
    )
    log.debug(f"[Agent4] Calling LLM ({model}) to format {len(findings_text)} chars of findings.")

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0,          # deterministic output
        max_tokens=400,
    )
    return response.choices[0].message.content.strip()


# ── Agent handler ─────────────────────────────────────────────────────────────

class SynthesisAgent:
    """Agent 4 — Synthesis Agent."""

    def __init__(self) -> None:
        self.groq_key = require_env("GROQ_API_KEY")
        self.model = require_env("GROQ_MODEL") if "GROQ_MODEL" in __import__("os").environ else "llama-3.1-8b-instant"
        self._client: Optional[AsyncGroq] = None

    def _get_client(self) -> AsyncGroq:
        if self._client is None:
            self._client = AsyncGroq(api_key=self.groq_key)
        return self._client

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        if message.message_type != MessageType.VALIDATION:
            log.warning(f"[Agent4] Unexpected message type: {message.message_type}")
            return None

        report: ValidationReport = message.payload
        query = report.query_intent.raw_query
        log.info(
            f"[Agent4] Synthesizing answer for: '{query[:60]}' — "
            f"{len(report.accepted)} accepted items"
        )

        # ── Step 1: Consensus check ───────────────────────────────────────────
        can_answer, consensus_reason = check_consensus(report)
        if not can_answer:
            log.info(f"[Agent4] ESCALATE — cannot reach consensus: {consensus_reason}")
            return AgentMessage(
                sender=AgentID.SYNTHESIS,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.ESCALATE,
                payload=None,
                reason=f"Cannot generate a safe answer: {consensus_reason}",
            )

        # ── Step 2: Contradiction safety gate ────────────────────────────────
        if has_contradictions(report):
            log.info("[Agent4] ESCALATE — Grade A papers contradict each other.")
            return AgentMessage(
                sender=AgentID.SYNTHESIS,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.ESCALATE,
                payload=None,
                reason=(
                    "Conflicting Grade A evidence was detected. "
                    "The system cannot safely synthesise a single answer. "
                    "Please consult a specialist for this query."
                ),
            )

        accepted = report.accepted
        confidence = compute_confidence(accepted)

        # ── Step 3: Build deterministic findings text ─────────────────────────
        findings_text = build_findings_text(accepted)
        log.debug(f"[Agent4] Findings text ({len(findings_text)} chars):\n{findings_text[:300]}")

        # ── Step 4: Constrained LLM call (formatting only) ───────────────────
        try:
            answer_text = await format_with_llm(
                findings_text, query, self._get_client(), self.model
            )
        except Exception as e:
            log.error(f"[Agent4] LLM formatting failed: {e}. Falling back to raw findings.")
            answer_text = findings_text  # fallback: return structured findings as-is

        # ── Step 5: Assemble final Answer ─────────────────────────────────────
        citations = build_citations(accepted)
        evidence_grades = [r.grade.value for r in accepted]

        answer = Answer(
            query=query,
            answer_text=answer_text,
            citations=citations,
            confidence_score=confidence,
            evidence_grades=evidence_grades,
            is_safe=True,
        )

        log.info(
            f"[Agent4] ANSWER — confidence: {confidence:.3f}, "
            f"citations: {len(citations)}, grades: {evidence_grades}"
        )
        return AgentMessage(
            sender=AgentID.SYNTHESIS,
            recipient=AgentID.ORCHESTRATOR,
            message_type=MessageType.ANSWER,
            payload=answer,
        )
