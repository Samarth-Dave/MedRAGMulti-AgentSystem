"""
tests/test_agent3.py — Unit tests for Agent 3 (Validation Specialist)

Mocks: MedlinePlus API, Neo4j async driver
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from execution.models import (
    AgentID, AgentMessage, MessageType, EvidenceGrade,
    Evidence, EvidenceSet, QueryIntent, MedicalEntity,
)
from execution.agent3_validation_specialist import assign_grade, should_reject


# ── Grade assignment tests (pure, no I/O) ─────────────────────────────────────

def make_pubmed(credibility: float) -> Evidence:
    return Evidence(source_type="pubmed", title="Test", credibility_score=credibility)

def make_guideline() -> Evidence:
    return Evidence(source_type="guideline", title="Guideline", credibility_score=0.6)

def make_trial() -> Evidence:
    return Evidence(source_type="clinicaltrials", title="Trial", credibility_score=0.4)


def test_grade_a_high_credibility_pubmed():
    assert assign_grade(make_pubmed(0.75)) == EvidenceGrade.A

def test_grade_b_moderate_credibility_pubmed():
    assert assign_grade(make_pubmed(0.55)) == EvidenceGrade.B

def test_grade_b_clinical_trial():
    assert assign_grade(make_trial()) == EvidenceGrade.B

def test_grade_c_guideline():
    assert assign_grade(make_guideline()) == EvidenceGrade.C

def test_grade_c_lower_pubmed():
    assert assign_grade(make_pubmed(0.38)) == EvidenceGrade.C

def test_grade_d_very_low_pubmed():
    assert assign_grade(make_pubmed(0.1)) == EvidenceGrade.D


# ── Reject logic tests ────────────────────────────────────────────────────────

def test_reject_on_kg_contradiction():
    ev = make_pubmed(0.8)
    rejected, reason = should_reject(ev, EvidenceGrade.A, kg_consistent=False)
    assert rejected is True
    assert reason is not None

def test_reject_non_guideline_very_low_credibility():
    ev = make_pubmed(0.2)
    rejected, reason = should_reject(ev, EvidenceGrade.D, kg_consistent=True)
    assert rejected is True

def test_no_reject_guideline_low_credibility():
    """Guidelines are never hard-rejected on credibility alone."""
    ev = make_guideline()
    ev.credibility_score = 0.1
    rejected, _ = should_reject(ev, EvidenceGrade.C, kg_consistent=True)
    assert rejected is False

def test_no_reject_high_credibility_pubmed():
    ev = make_pubmed(0.8)
    rejected, _ = should_reject(ev, EvidenceGrade.A, kg_consistent=True)
    assert rejected is False


# ── Agent handler tests ───────────────────────────────────────────────────────

def make_evidence_message(evidences) -> AgentMessage:
    intent = QueryIntent(
        raw_query="Treatment for diabetes",
        entities=[MedicalEntity(text="diabetes", label="DISEASE", cui="C0011860")],
        is_medical=True,
        primary_cuis=["C0011860"],
    )
    return AgentMessage(
        sender=AgentID.RETRIEVAL,
        recipient=AgentID.VALIDATION,
        message_type=MessageType.EVIDENCE,
        payload=EvidenceSet(query_intent=intent, items=evidences, total_retrieved=len(evidences)),
    )


@pytest.mark.asyncio
async def test_validation_emits_report_for_valid_evidence():
    from execution.agent3_validation_specialist import ValidationSpecialistAgent
    ev = Evidence(source_type="pubmed", title="Good Paper", pmid="111", year=2023,
                  impact_factor=25.0, credibility_score=0.75)

    with (
        patch("execution.agent3_validation_specialist.check_medlineplus", new=AsyncMock(return_value=True)),
        patch("execution.agent3_validation_specialist.check_kg_consistency", new=AsyncMock(return_value=(True, None))),
        patch("execution.agent3_validation_specialist.require_env", return_value="bolt://localhost:7687"),
    ):
        agent = ValidationSpecialistAgent.__new__(ValidationSpecialistAgent)
        agent.neo4j_uri = "bolt://localhost:7687"
        agent.neo4j_user = "neo4j"
        agent.neo4j_pass = "pass"
        agent._driver = MagicMock()

        reply = await agent.handle(make_evidence_message([ev]))

    assert reply.message_type == MessageType.VALIDATION
    assert reply.recipient == AgentID.SYNTHESIS


@pytest.mark.asyncio
async def test_all_rejected_emits_orchestrator_reject():
    from execution.agent3_validation_specialist import ValidationSpecialistAgent
    ev = Evidence(source_type="pubmed", title="Contradicted Paper", pmid="999",
                  year=2000, impact_factor=0.0, credibility_score=0.05)

    with (
        patch("execution.agent3_validation_specialist.check_medlineplus", new=AsyncMock(return_value=False)),
        patch("execution.agent3_validation_specialist.check_kg_consistency", new=AsyncMock(return_value=(False, "Contradiction detected"))),
        patch("execution.agent3_validation_specialist.require_env", return_value="bolt://localhost:7687"),
    ):
        agent = ValidationSpecialistAgent.__new__(ValidationSpecialistAgent)
        agent.neo4j_uri = "bolt://localhost:7687"
        agent.neo4j_user = "neo4j"
        agent.neo4j_pass = "pass"
        agent._driver = MagicMock()

        reply = await agent.handle(make_evidence_message([ev]))

    assert reply.message_type == MessageType.REJECT
    assert reply.recipient == AgentID.ORCHESTRATOR
