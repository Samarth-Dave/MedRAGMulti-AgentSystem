"""
tests/test_integration.py — End-to-end integration tests for the full multi-agent system.

All external APIs are mocked. Tests verify correct terminal state for
10 curated query fixtures covering medical, non-medical, and ambiguous cases.
"""
import pytest
from contextlib import ExitStack
from unittest.mock import AsyncMock, MagicMock, patch

from execution.models import AgentID, AgentMessage, MessageType, Evidence, EvidenceGrade


# ── Shared mock fixtures ──────────────────────────────────────────────────────

MOCK_UMLS_HIT = [{"ui": "C0011860", "name": "Diabetes Mellitus, Type 2", "rootSource": "SNOMEDCT_US"}]

GOOD_PUBMED_EVIDENCE = [
    Evidence(source_type="pubmed", title="Metformin for T2D", pmid="11111",
             year=2023, impact_factor=30.0, citation_count=200, author_score=0.9,
             credibility_score=0.82, abstract="Metformin is the first-line treatment for type 2 diabetes mellitus."),
    Evidence(source_type="guideline", title="ADA Standards of Care", doi="10.2337/test",
             year=2024, impact_factor=5.0, citation_count=50, author_score=0.8,
             credibility_score=0.72, abstract="Metformin is the preferred initial agent for type 2 diabetes."),
]

MOCK_LLM_RESPONSE = MagicMock()
MOCK_LLM_RESPONSE.choices[0].message.content = "Based on Grade A evidence, metformin is first-line therapy for type 2 diabetes mellitus."


def mock_nlp_medical():
    """spaCy returning medical entities."""
    doc = MagicMock()
    doc.ents = [MagicMock(text="diabetes mellitus", label_="DISEASE")]
    return MagicMock(return_value=doc)


def mock_nlp_empty():
    """spaCy returning no entities."""
    doc = MagicMock()
    doc.ents = []
    return MagicMock(return_value=doc)


# ── Full pipeline patches ─────────────────────────────────────────────────────

COMMON_PATCHES = {
    "execution.agent1_query_analyzer.require_env": MagicMock(return_value="fake"),
    "execution.agent2_retrieval_specialist.require_env": MagicMock(return_value="fake"),
    "execution.agent3_validation_specialist.require_env": MagicMock(return_value="bolt://localhost:7687"),
    "execution.agent4_synthesis_agent.require_env": MagicMock(return_value="fake"),
}


def _apply_common_patches(stack: ExitStack) -> None:
    for target, value in COMMON_PATCHES.items():
        stack.enter_context(patch(target, value))


@pytest.mark.asyncio
async def test_valid_medical_query_returns_answer():
    """Happy path: valid medical query yields ANSWER with citations and confidence."""
    from execution.orchestrator import run_query

    with ExitStack() as stack:
        stack.enter_context(patch("execution.agent1_query_analyzer.get_nlp", return_value=mock_nlp_medical()))
        stack.enter_context(patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=GOOD_PUBMED_EVIDENCE)))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]))
        stack.enter_context(patch("execution.agent3_validation_specialist.check_medlineplus", new=AsyncMock(return_value=True)))
        stack.enter_context(patch("execution.agent3_validation_specialist.check_kg_consistency", new=AsyncMock(return_value=(True, None))))
        mock_neo4j = stack.enter_context(patch("execution.agent3_validation_specialist.AsyncGraphDatabase"))
        mock_groq = stack.enter_context(patch("execution.agent4_synthesis_agent.AsyncGroq"))
        _apply_common_patches(stack)

        mock_neo4j.driver.return_value.verify_connectivity = AsyncMock()
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=MOCK_LLM_RESPONSE)
        mock_groq.return_value = mock_client

        result = await run_query("What are the first-line treatments for type 2 diabetes mellitus?")

    assert result["status"] == "answered"
    assert result["confidence_score"] > 0
    assert len(result["citations"]) > 0
    assert "disclaimer" in result


@pytest.mark.asyncio
async def test_non_medical_query_returns_rejected():
    """Non-medical query is rejected by Agent 1."""
    from execution.orchestrator import run_query

    with ExitStack() as stack:
        stack.enter_context(patch("execution.agent1_query_analyzer.get_nlp", return_value=mock_nlp_empty()))
        stack.enter_context(patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=[])))
        _apply_common_patches(stack)
        result = await run_query("What is the best pizza topping?")

    assert result["status"] == "rejected"


@pytest.mark.asyncio
async def test_ambiguous_query_returns_escalated():
    """Ambiguous short query is escalated with clarification message."""
    from execution.orchestrator import run_query

    with ExitStack() as stack:
        stack.enter_context(patch("execution.agent1_query_analyzer.get_nlp", return_value=mock_nlp_medical()))
        stack.enter_context(patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)))
        _apply_common_patches(stack)
        result = await run_query("Treat it")

    assert result["status"] == "escalated"
    assert result.get("reason") is not None


@pytest.mark.asyncio
async def test_no_evidence_found_returns_rejected():
    """Agent 2 rejects when all sources return empty."""
    from execution.orchestrator import run_query

    with ExitStack() as stack:
        stack.enter_context(patch("execution.agent1_query_analyzer.get_nlp", return_value=mock_nlp_medical()))
        stack.enter_context(patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=[])))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]))
        _apply_common_patches(stack)
        result = await run_query("What is the treatment for an obscure unknown disease XYZ123?")

    assert result["status"] == "rejected"


@pytest.mark.asyncio
async def test_all_evidence_rejected_by_agent3_returns_rejected():
    """All papers rejected by Agent 3 → final REJECT to orchestrator."""
    from execution.orchestrator import run_query
    from execution.models import Evidence

    low_cred = Evidence(source_type="pubmed", title="Bad Paper", pmid="0", year=1990,
                        impact_factor=0.0, credibility_score=0.05)
    with ExitStack() as stack:
        stack.enter_context(patch("execution.agent1_query_analyzer.get_nlp", return_value=mock_nlp_medical()))
        stack.enter_context(patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_pubmed", new=AsyncMock(return_value=[low_cred])))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_clinical_trials", new=AsyncMock(return_value=[])))
        stack.enter_context(patch("execution.agent2_retrieval_specialist.search_guidelines_db", return_value=[]))
        stack.enter_context(patch("execution.agent3_validation_specialist.check_medlineplus", new=AsyncMock(return_value=False)))
        stack.enter_context(patch("execution.agent3_validation_specialist.check_kg_consistency", new=AsyncMock(return_value=(False, "KG contradiction"))))
        stack.enter_context(patch("execution.agent3_validation_specialist.AsyncGraphDatabase"))
        _apply_common_patches(stack)
        result = await run_query("What drugs treat hypertension?")

    assert result["status"] == "rejected"
