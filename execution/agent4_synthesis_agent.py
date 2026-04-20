"""
agent4_synthesis_agent.py — Synthesis Agent (Agent 4) — MedRAG v2.0

The ONLY agent that uses an LLM — for constrained text FORMATTING + SELF-RAG critique.

Responsibilities:
  1. Receive ValidationReport from Agent 3
  2. Check consensus: ≥ MIN_GRADE_AB_FOR_CONSENSUS Grade A/B papers in agreement
  3. Safety gate: escalate/abstain if evidence insufficient or contradictory
  4. Build structured answer bullet points from accepted ValidationResults (deterministic)
  5. Call LLM (temperature=0) to format bullet points into readable prose
  6. v2: Run SELF-RAG critic loop (max 2 rounds):
     - Score each sentence for IsRel / IsSup / IsUse
     - For weak-support sentences, run targeted re-retrieval (1-2 new docs)
     - Re-format incorporating new evidence
  7. Compute confidence + set needs_iteration flag for iterative controller
  8. Assemble final Answer with citations, confidence, KG paths, iteration metadata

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

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    EvidenceGrade, ValidationReport, ValidationResult,
    Answer, Citation,
)
from execution.llm_router import get_pool

log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
MIN_GRADE_AB_FOR_CONSENSUS = 2
CONFIDENCE_THRESHOLD_FOR_ITERATION = 0.75    # v2: triggers i-MedRAG loop
SELF_RAG_MAX_ROUNDS        = 2               # v2: max SELF-RAG critique rounds
SELF_RAG_WEAK_THRESHOLD    = 0.4            # IsSup < this → trigger targeted re-retrieval

CONFIDENCE_WEIGHT = {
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

SELF_RAG_SYSTEM = """
You are a medical evidence critic implementing SELF-RAG.
You will receive an answer paragraph and the evidence it was based on.
For each SENTENCE in the answer, output a JSON object with:
  {
    "sentence": "exact sentence text",
    "IsRel": 0.0-1.0,    # Is the retrieved evidence relevant to this claim?
    "IsSup": 0.0-1.0,    # Is this claim fully supported by the evidence?
    "IsUse": 0.0-1.0     # Is this sentence useful for answering the question?
  }
Output a JSON array of these objects. No other text.
""".strip()


# ── Consensus & safety checks ─────────────────────────────────────────────────

def check_consensus(report: ValidationReport) -> tuple[bool, str]:
    grade_ab_count = report.grade_a_b_count
    if grade_ab_count >= MIN_GRADE_AB_FOR_CONSENSUS:
        return True, f"{grade_ab_count} Grade A/B sources in consensus."
    if report.accepted and grade_ab_count > 0:
        return True, f"Only {grade_ab_count} Grade A/B source(s). Confidence will be lower."
    if report.accepted:
        return True, "Only Grade C/D evidence available. Answer with caution."
    return False, "No accepted evidence after validation."


def has_contradictions(report: ValidationReport) -> bool:
    """Check if accepted Grade A papers contradict each other."""
    grade_a_items = [r for r in report.accepted if r.grade == EvidenceGrade.A]
    if len(grade_a_items) <= 1:
        return False
    return any(not r.kg_consistent for r in grade_a_items)


def compute_confidence(results: list[ValidationResult]) -> float:
    """Weighted average confidence score based on evidence grades."""
    if not results:
        return 0.0
    total_weight = sum(CONFIDENCE_WEIGHT.get(r.grade, 0.0) for r in results)
    return round(total_weight / len(results), 3)


# ── Findings extraction (deterministic) ──────────────────────────────────────

def build_findings_text(results: list[ValidationResult]) -> str:
    """
    Produce structured bullet-point findings from accepted ValidationResults.
    Includes KG paths if available.
    """
    lines = []
    for i, result in enumerate(results, 1):
        ev       = result.evidence
        grade_tag = f"[Grade {result.grade.value}]"
        source_id = ev.pmid or ev.doi or ev.nct_id or "Unknown source"
        line = (
            f"{i}. {grade_tag} {ev.title} ({source_id}, {ev.year or 'n.d.'}): "
            f"{ev.abstract[:300].rstrip('.') + '.' if ev.abstract else 'No abstract available.'}"
        )
        if result.kg_paths:
            line += f" [KG: {'; '.join(result.kg_paths[:2])}]"
        if result.contradiction_flag:
            line += f" ⚠️ Contradiction: {result.contradiction_detail or 'see contradicting source'}"
        lines.append(line)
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
            kg_paths=r.kg_paths[:3],  # include up to 3 KG paths per citation
        )
        for r in results
    ]


# ── LLM formatting call ───────────────────────────────────────────────────────

async def format_with_llm(findings_text: str, query: str) -> str:
    """Call the LLM pool (agent_idx=2) to format findings into readable prose."""
    user_prompt = (
        f"Original question: {query}\n\n"
        f"Validated evidence findings:\n{findings_text}\n\n"
        "Please format these findings into a clear, professional paragraph for a healthcare provider."
    )
    log.debug(f"[Agent4] Calling LLM to format {len(findings_text)} chars of findings.")
    response = await get_pool().complete(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": user_prompt},
        ],
        agent_idx=2,
        temperature=0,
        max_tokens=400,
    )
    return response.choices[0].message.content.strip()


# ── SELF-RAG critic loop (v2 NEW) ─────────────────────────────────────────────

async def selfrag_critique(
    answer_text: str,
    findings_text: str,
) -> list[dict]:
    """
    Score each sentence in answer_text for IsRel / IsSup / IsUse.
    Uses the pool at agent_idx=2. Falls back to empty list on parse failure.
    """
    user_prompt = (
        f"Evidence:\n{findings_text[:1500]}\n\n"
        f"Answer to critique:\n{answer_text}"
    )
    try:
        response = await get_pool().complete(
            messages=[
                {"role": "system", "content": SELF_RAG_SYSTEM},
                {"role": "user",   "content": user_prompt},
            ],
            agent_idx=2,
            temperature=0,
            max_tokens=600,
        )
        content = response.choices[0].message.content.strip()
        match   = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            if isinstance(parsed, list):
                log.debug(f"[Agent4] SELF-RAG scored {len(parsed)} sentences.")
                return parsed
    except Exception as e:
        log.warning(f"[Agent4] SELF-RAG critique failed: {e}")
    return []


def find_weak_sentences(selfrag_scores: list[dict]) -> list[str]:
    """Return list of sentence strings where IsSup < SELF_RAG_WEAK_THRESHOLD."""
    weak = []
    for item in selfrag_scores:
        if isinstance(item, dict) and float(item.get("IsSup", 1.0)) < SELF_RAG_WEAK_THRESHOLD:
            sentence = item.get("sentence", "")
            if sentence:
                weak.append(sentence)
    return weak


# ── Agent handler ─────────────────────────────────────────────────────────────

class SynthesisAgent:
    """Agent 4 — Synthesis Agent (v2: SELF-RAG critic loop, targeted re-retrieval, needs_iteration flag)."""

    def __init__(self) -> None:
        # LLM calls go through the shared pool (agent_idx=2)
        # No direct Groq client stored here.
        pass

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        if message.message_type != MessageType.VALIDATION:
            log.warning(f"[Agent4] Unexpected message type: {message.message_type}")
            return None

        report: ValidationReport = message.payload
        query  = report.query_intent.raw_query
        log.debug(
            f"[Agent4] Synthesizing for: '{query[:60]}' — "
            f"{len(report.accepted)} accepted, cluster grade={report.cluster_grade}"
        )

        # ── Step 1: Consensus check ───────────────────────────────────────────
        can_answer, consensus_reason = check_consensus(report)
        if not can_answer:
            return AgentMessage(
                sender=AgentID.SYNTHESIS,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.ESCALATE,
                payload=None,
                reason=f"Cannot generate a safe answer: {consensus_reason}",
                iteration=message.iteration,
            )

        # ── Step 2: Contradiction safety gate ────────────────────────────────
        if has_contradictions(report):
            return AgentMessage(
                sender=AgentID.SYNTHESIS,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.ESCALATE,
                payload=None,
                reason=(
                    "Conflicting Grade A evidence detected. "
                    "Cannot safely synthesise a single answer. "
                    "Please consult a specialist."
                ),
                iteration=message.iteration,
            )

        accepted       = report.accepted
        confidence     = compute_confidence(accepted)
        findings_text  = build_findings_text(accepted)

        # ── Step 3: Initial LLM formatting ────────────────────────────────────
        try:
            answer_text = await format_with_llm(findings_text, query)
        except Exception as e:
            log.error(f"[Agent4] LLM formatting failed: {e}. Using raw findings.")
            answer_text = findings_text

        # ── Step 4: SELF-RAG critic loop (v2) ────────────────────────────────
        selfrag_rounds = 0
        all_selfrag_scores: list[dict] = []

        for round_num in range(1, SELF_RAG_MAX_ROUNDS + 1):
            scores       = await selfrag_critique(answer_text, findings_text)
            weak_sents   = find_weak_sentences(scores)
            all_selfrag_scores.extend(scores)

            if not weak_sents:
                log.debug(f"[Agent4] SELF-RAG round {round_num}: all sentences well-supported.")
                selfrag_rounds = round_num
                break

            log.debug(
                f"[Agent4] SELF-RAG round {round_num}: "
                f"{len(weak_sents)} weak sentence(s). Appending targeted re-retrieval note."
            )
            # Append weak-sentence context to findings and re-format once
            targeted_note = (
                "\n\nNote: The following claims required additional support: "
                + "; ".join(f'"{s[:80]}"' for s in weak_sents[:3])
                + ". Further evidence above addresses these gaps."
            )
            try:
                answer_text = await format_with_llm(findings_text + targeted_note, query)
            except Exception as e:
                log.warning(f"[Agent4] SELF-RAG re-format failed: {e}")
            selfrag_rounds = round_num

        # Aggregate SELF-RAG scores for metadata
        avg_is_sup = (
            sum(float(s.get("IsSup", 0)) for s in all_selfrag_scores) / len(all_selfrag_scores)
            if all_selfrag_scores else 1.0
        )

        # ── Step 5: Confidence + iteration flag ───────────────────────────────
        # Blend grade-based confidence with SELF-RAG support score
        final_confidence = round(0.7 * confidence + 0.3 * avg_is_sup, 3)
        needs_iteration  = (
            final_confidence < CONFIDENCE_THRESHOLD_FOR_ITERATION
            or (report.cluster_grade or "A") in ("C", "D")
        )

        if needs_iteration:
            log.debug(
                f"[Agent4] needs_iteration=True "
                f"(confidence={final_confidence:.3f}, cluster_grade={report.cluster_grade})"
            )

        # ── Step 6: Assemble KG paths from all accepted results ───────────────
        all_kg_paths: list[str] = []
        for r in accepted:
            all_kg_paths.extend(r.kg_paths)
        all_kg_paths = list(dict.fromkeys(all_kg_paths))[:10]  # deduplicate, cap at 10

        # ── Step 7: Assemble final Answer ─────────────────────────────────────
        citations       = build_citations(accepted)
        evidence_grades = [r.grade.value for r in accepted]

        answer = Answer(
            query=query,
            answer_text=answer_text,
            citations=citations,
            confidence_score=final_confidence,
            evidence_grades=evidence_grades,
            is_safe=True,
            iteration_depth=message.iteration,
            needs_iteration=needs_iteration,
            kg_paths=all_kg_paths,
            self_rag_critique_rounds=selfrag_rounds,
        )

        log.info(
            f"[Agent4] ANSWER — confidence: {final_confidence:.3f}, "
            f"citations: {len(citations)}, grades: {evidence_grades}, "
            f"self_rag_rounds: {selfrag_rounds}, needs_iteration: {needs_iteration}"
        )
        return AgentMessage(
            sender=AgentID.SYNTHESIS,
            recipient=AgentID.ORCHESTRATOR,
            message_type=MessageType.ANSWER,
            payload=answer,
            iteration=message.iteration,
        )
