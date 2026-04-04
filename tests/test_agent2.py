"""
tests/test_agent2.py — Unit tests for Agent 2 (Retrieval Specialist)

Mocks: PubMed Entrez, ClinicalTrials.gov API, SQLite guidelines DB
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from execution.models import (
    AgentID, AgentMessage, MessageType,
    QueryIntent, MedicalEntity,
)
from execution.agent2_retrieval_specialist import compute_credibility


# ── Credibility formula tests ─────────────────────────────────────────────────

def test_credibility_high_if_high_cites():
    score = compute_credibility(impact_factor=40.0, citation_count=400, year=2024, author_score=0.9)
    assert score > 0.7

def test_credibility_zero_if_old_paper():
    score = compute_credibility(impact_factor=0.0, citation_count=0, year=2000, author_score=0.0)
    assert score < 0.2

def test_credibility_is_bounded():
    score = compute_credibility(impact_factor=100, citation_count=1000, year=2026, author_score=1.0)
    assert 0.0 <= score <= 1.0

def test_credibility_normalisation_cap():
    s1 = compute_credibility(50, 500, 2026, 1.0)
    s2 = compute_credibility(100, 1000, 2026, 1.0)
    assert s1 == s2  # values above cap should not exceed 1.0


# ── Agent handler tests ───────────────────────────────────────────────────────

def make_intent_message(entities=None) -> AgentMessage:
    entities = entities or [MedicalEntity(text="diabetes mellitus", label="DISEASE", cui="C0011860", preferred_name="Diabetes Mellitus, Type 2")]
    return AgentMessage(
        sender=AgentID.QUERY_ANALYZER,
        recipient=AgentID.RETRIEVAL,
        message_type=MessageType.INTENT,
        payload=QueryIntent(
            raw_query="What are the first-line treatments for type 2 diabetes?",
            entities=entities,
            is_medical=True,
            primary_cuis=["C0011860"],
        ),
    )


@pytest.mark.asyncio
async def test_retrieval_emits_evidence_when_results_found():
    """Agent 2 emits EVIDENCE to Agent 3 when at least one source returns results."""
    from execution.agent2_retrieval_specialist import RetrievalSpecialistAgent
    from execution.models import Evidence

    mock_evidence = [Evidence(
        source_type="pubmed", title="Metformin for T2D", pmid="12345678",
        year=2022, impact_factor=20.0, citation_count=100, author_score=0.8,
        credibility_score=0.77,
    )]

    with (
        patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=mock_evidence)),
        patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])),
        patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]),
        patch("execution.agent2_retrieval_specialist.require_env", return_value="fake_key"),
    ):
        agent = RetrievalSpecialistAgent.__new__(RetrievalSpecialistAgent)
        agent.ncbi_key = "fake_key"
        reply = await agent.handle(make_intent_message())

    assert reply is not None
    assert reply.message_type == MessageType.EVIDENCE
    assert reply.recipient == AgentID.VALIDATION


@pytest.mark.asyncio
async def test_retrieval_emits_reject_when_no_results():
    """Agent 2 emits REJECT when all sources return empty."""
    from execution.agent2_retrieval_specialist import RetrievalSpecialistAgent

    with (
        patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=[])),
        patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])),
        patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]),
        patch("execution.agent2_retrieval_specialist.require_env", return_value="fake_key"),
    ):
        agent = RetrievalSpecialistAgent.__new__(RetrievalSpecialistAgent)
        agent.ncbi_key = "fake_key"
        reply = await agent.handle(make_intent_message())

    assert reply is not None
    assert reply.message_type == MessageType.REJECT
    assert reply.recipient == AgentID.ORCHESTRATOR


@pytest.mark.asyncio
async def test_low_credibility_paper_is_challenged():
    """A paper with credibility < 0.40 should be flagged is_challenged=True."""
    from execution.agent2_retrieval_specialist import RetrievalSpecialistAgent
    from execution.models import Evidence

    low_cred = Evidence(
        source_type="pubmed", title="Old Case Report", pmid="0000001",
        year=1998, impact_factor=0.0, citation_count=0, author_score=0.0,
        credibility_score=0.05,
    )
    with (
        patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=[low_cred])),
        patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])),
        patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]),
        patch("execution.agent2_retrieval_specialist.require_env", return_value="fake_key"),
    ):
        agent = RetrievalSpecialistAgent.__new__(RetrievalSpecialistAgent)
        agent.ncbi_key = "fake_key"
        reply = await agent.handle(make_intent_message())

    assert reply.message_type == MessageType.EVIDENCE
    items = reply.payload.items
    assert items[0].is_challenged is True
