"""
tests/test_agent4.py — Unit tests for Agent 4 (Synthesis Agent)

Mocks: Groq API
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from execution.models import (
    AgentID, AgentMessage, MessageType, EvidenceGrade,
    Evidence, ValidationResult, ValidationReport, QueryIntent, MedicalEntity,
)
from execution.agent4_synthesis_agent import (
    check_consensus,
    compute_confidence,
    build_findings_text,
    build_citations,
    CONFIDENCE_WEIGHT,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_result(grade: EvidenceGrade, rejected=False, kg_consistent=True) -> ValidationResult:
    ev = Evidence(
        source_type="pubmed", title=f"Paper [{grade.value}]",
        pmid=f"100{grade.value}", year=2023, credibility_score=0.8,
    )
    return ValidationResult(
        evidence=ev, grade=grade,
        medlineplus_confirmed=True, kg_consistent=kg_consistent,
        is_rejected=rejected,
    )


def make_report(results: list[ValidationResult]) -> ValidationReport:
    intent = QueryIntent(
        raw_query="Treatment for hypertension",
        entities=[MedicalEntity(text="hypertension", label="DISEASE", cui="C0020538")],
        is_medical=True, primary_cuis=["C0020538"],
    )
    return ValidationReport(query_intent=intent, results=results)


def make_validation_message(report: ValidationReport) -> AgentMessage:
    return AgentMessage(
        sender=AgentID.VALIDATION,
        recipient=AgentID.SYNTHESIS,
        message_type=MessageType.VALIDATION,
        payload=report,
    )


# ── Consensus tests ───────────────────────────────────────────────────────────

def test_consensus_with_two_grade_a():
    report = make_report([make_result(EvidenceGrade.A), make_result(EvidenceGrade.A)])
    can, reason = check_consensus(report)
    assert can is True

def test_consensus_insufficient_emits_escalate_flag():
    """Empty accepted list → cannot answer."""
    report = make_report([make_result(EvidenceGrade.D, rejected=True)])
    can, reason = check_consensus(report)
    assert can is False

def test_consensus_single_grade_c_still_answers():
    """Grade C alone is below MIN_GRADE_AB but system still answers at low confidence."""
    report = make_report([make_result(EvidenceGrade.C)])
    can, _ = check_consensus(report)
    assert can is True

# ── Confidence score tests ────────────────────────────────────────────────────

def test_confidence_all_grade_a():
    results = [make_result(EvidenceGrade.A), make_result(EvidenceGrade.A)]
    score = compute_confidence(results)
    assert score == 1.0

def test_confidence_mixed_grades():
    results = [make_result(EvidenceGrade.A), make_result(EvidenceGrade.C)]
    score = compute_confidence(results)
    assert 0.5 < score < 1.0

def test_confidence_empty_results():
    assert compute_confidence([]) == 0.0

# ── Findings text ─────────────────────────────────────────────────────────────

def test_findings_text_contains_grade_and_title():
    result = make_result(EvidenceGrade.A)
    text = build_findings_text([result])
    assert "[Grade A]" in text
    assert "Paper [A]" in text

# ── Citation builder ──────────────────────────────────────────────────────────

def test_citations_include_pmid_and_grade():
    result = make_result(EvidenceGrade.B)
    citations = build_citations([result])
    assert citations[0].grade == "B"
    assert citations[0].pmid == "100B"

# ── Agent handler tests ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_valid_report_emits_answer():
    """A report with Grade A + B evidence emits ANSWER."""
    report = make_report([make_result(EvidenceGrade.A), make_result(EvidenceGrade.B)])

    mock_llm_response = MagicMock()
    mock_llm_response.choices[0].message.content = "Formatted medical answer."

    with patch("execution.agent4_synthesis_agent.require_env", return_value="fake_key"):
        from execution.agent4_synthesis_agent import SynthesisAgent
        agent = SynthesisAgent.__new__(SynthesisAgent)
        agent.groq_key = "fake_key"
        agent.model = "llama-3.1-8b-instant"

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_llm_response)
        agent._client = mock_client

        reply = await agent.handle(make_validation_message(report))

    assert reply.message_type == MessageType.ANSWER
    assert reply.recipient == AgentID.ORCHESTRATOR
    assert reply.payload.answer_text == "Formatted medical answer."
    assert len(reply.payload.citations) == 2
    assert "disclaimer" in reply.payload.disclaimer.lower() or "educational" in reply.payload.disclaimer.lower()


@pytest.mark.asyncio
async def test_no_accepted_evidence_emits_escalate():
    """All evidence rejected → ESCALATE."""
    report = make_report([make_result(EvidenceGrade.D, rejected=True)])

    with patch("execution.agent4_synthesis_agent.require_env", return_value="fake_key"):
        from execution.agent4_synthesis_agent import SynthesisAgent
        agent = SynthesisAgent.__new__(SynthesisAgent)
        agent.groq_key = "fake_key"
        agent.model = "llama-3.1-8b-instant"
        agent._client = None

        reply = await agent.handle(make_validation_message(report))

    assert reply.message_type == MessageType.ESCALATE
    assert reply.recipient == AgentID.ORCHESTRATOR


@pytest.mark.asyncio
async def test_llm_failure_falls_back_to_raw_findings():
    """If Groq fails, the agent falls back to returning raw findings text."""
    report = make_report([make_result(EvidenceGrade.A), make_result(EvidenceGrade.A)])

    with patch("execution.agent4_synthesis_agent.require_env", return_value="fake_key"):
        from execution.agent4_synthesis_agent import SynthesisAgent
        agent = SynthesisAgent.__new__(SynthesisAgent)
        agent.groq_key = "fake_key"
        agent.model = "llama-3.1-8b-instant"

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(side_effect=Exception("API timeout"))
        agent._client = mock_client

        reply = await agent.handle(make_validation_message(report))

    assert reply.message_type == MessageType.ANSWER
    # Fallback: answer text contains the raw findings
    assert "[Grade A]" in reply.payload.answer_text
