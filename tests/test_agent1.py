"""
tests/test_agent1.py — Unit tests for Agent 1 (Query Analyzer)

Mocks: UMLS REST API, spaCy NLP model
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from execution.models import AgentID, AgentMessage, MessageType, MedicalEntity, QueryIntent


# ── Fixtures ──────────────────────────────────────────────────────────────────

MOCK_UMLS_HIT = [{"ui": "C0011860", "name": "Diabetes Mellitus, Type 2", "rootSource": "SNOMEDCT_US"}]
MOCK_UMLS_EMPTY = []


def make_mock_nlp(entities):
    """Create a mock spaCy nlp object returning preset entities."""
    mock_ent = lambda text, label: MagicMock(text=text, label_=label)
    doc = MagicMock()
    doc.ents = [mock_ent(t, l) for t, l in entities]
    nlp = MagicMock(return_value=doc)
    return nlp


def make_query_message(query: str) -> AgentMessage:
    return AgentMessage(
        sender=AgentID.ORCHESTRATOR,
        recipient=AgentID.QUERY_ANALYZER,
        message_type=MessageType.QUERY,
        payload=query,
    )


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_valid_medical_query_emits_intent():
    """A clear medical query with resolvable CUIs emits INTENT to Agent 2."""
    with (
        patch("execution.agent1_query_analyzer.get_nlp", return_value=make_mock_nlp([("diabetes mellitus", "DISEASE")])),
        patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)),
        patch("execution.agent1_query_analyzer.require_env", return_value="fake_key"),
    ):
        from execution.agent1_query_analyzer import QueryAnalyzerAgent
        agent = QueryAnalyzerAgent.__new__(QueryAnalyzerAgent)
        agent.api_key = "fake_key"

        msg = make_query_message("What are the first-line treatments for type 2 diabetes mellitus?")
        reply = await agent.handle(msg)

    assert reply is not None
    assert reply.message_type == MessageType.INTENT
    assert reply.recipient == AgentID.RETRIEVAL
    intent: QueryIntent = reply.payload
    assert intent.is_medical is True
    assert intent.is_ambiguous is False
    assert len(intent.primary_cuis) > 0


@pytest.mark.asyncio
async def test_non_medical_query_emits_reject():
    """A query with no medical entities is rejected."""
    with (
        patch("execution.agent1_query_analyzer.get_nlp", return_value=make_mock_nlp([])),
        patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_EMPTY)),
        patch("execution.agent1_query_analyzer.require_env", return_value="fake_key"),
    ):
        from execution.agent1_query_analyzer import QueryAnalyzerAgent
        agent = QueryAnalyzerAgent.__new__(QueryAnalyzerAgent)
        agent.api_key = "fake_key"

        msg = make_query_message("What is the best pizza topping for a party?")
        reply = await agent.handle(msg)

    assert reply is not None
    assert reply.message_type == MessageType.REJECT
    assert reply.recipient == AgentID.ORCHESTRATOR


@pytest.mark.asyncio
async def test_ambiguous_query_emits_escalate():
    """A short, vague query with medical entities escalates for clarification."""
    with (
        patch("execution.agent1_query_analyzer.get_nlp", return_value=make_mock_nlp([("it", "DISEASE")])),
        patch("execution.agent1_query_analyzer.lookup_umls", new=AsyncMock(return_value=MOCK_UMLS_HIT)),
        patch("execution.agent1_query_analyzer.require_env", return_value="fake_key"),
    ):
        from execution.agent1_query_analyzer import QueryAnalyzerAgent
        agent = QueryAnalyzerAgent.__new__(QueryAnalyzerAgent)
        agent.api_key = "fake_key"

        msg = make_query_message("Treat it")
        reply = await agent.handle(msg)

    assert reply is not None
    assert reply.message_type == MessageType.ESCALATE
    assert reply.recipient == AgentID.ORCHESTRATOR
    assert reply.reason is not None


@pytest.mark.asyncio
async def test_wrong_message_type_returns_none():
    """Handler returns None for unexpected message types."""
    with patch("execution.agent1_query_analyzer.require_env", return_value="fake_key"):
        from execution.agent1_query_analyzer import QueryAnalyzerAgent
        agent = QueryAnalyzerAgent.__new__(QueryAnalyzerAgent)
        agent.api_key = "fake_key"

        msg = AgentMessage(
            sender=AgentID.RETRIEVAL,
            recipient=AgentID.QUERY_ANALYZER,
            message_type=MessageType.EVIDENCE,
            payload=None,
        )
        result = await agent.handle(msg)
    assert result is None
