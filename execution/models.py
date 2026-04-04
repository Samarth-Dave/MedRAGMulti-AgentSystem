"""
models.py — Shared data models for the Medical QA multi-agent system.
All inter-agent messages and data structures are defined here.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
import uuid


# ── Enumerations ──────────────────────────────────────────────────────────────

class MessageType(str, Enum):
    QUERY      = "QUERY"       # Orchestrator → Agent 1
    INTENT     = "INTENT"      # Agent 1 → Agent 2
    EVIDENCE   = "EVIDENCE"    # Agent 2 → Agent 3
    CHALLENGE  = "CHALLENGE"   # Agent 2 → Agent 3 (flag low-credibility paper)
    VALIDATION = "VALIDATION"  # Agent 3 → Agent 4
    REJECT     = "REJECT"      # Any agent rejecting a query or paper
    ESCALATE   = "ESCALATE"    # Agent 1 or 4 escalating (unsafe / ambiguous)
    ANSWER     = "ANSWER"      # Agent 4 → Orchestrator (terminal)


class EvidenceGrade(str, Enum):
    A = "A"   # RCT / systematic review, credibility ≥ 0.7
    B = "B"   # Cohort / case-control, credibility ≥ 0.5
    C = "C"   # Expert consensus / guidelines
    D = "D"   # Case report / low credibility (< 0.4)


class AgentID(str, Enum):
    ORCHESTRATOR = "orchestrator"
    QUERY_ANALYZER = "agent1_query_analyzer"
    RETRIEVAL     = "agent2_retrieval_specialist"
    VALIDATION    = "agent3_validation_specialist"
    SYNTHESIS     = "agent4_synthesis_agent"


# ── Core Domain Objects ───────────────────────────────────────────────────────

class MedicalEntity(BaseModel):
    """A named entity extracted from the user query."""
    text: str
    label: str                   # e.g. DISEASE, CHEMICAL, GENE, PROCEDURE
    cui: Optional[str] = None    # UMLS Concept Unique Identifier
    preferred_name: Optional[str] = None


class QueryIntent(BaseModel):
    """Structured output of Agent 1 (Query Analyzer)."""
    raw_query: str
    entities: list[MedicalEntity] = Field(default_factory=list)
    is_medical: bool = True
    is_ambiguous: bool = False
    clarification_needed: Optional[str] = None   # if ambiguous
    primary_cuis: list[str] = Field(default_factory=list)  # top-level CUIs for search
    domain_tags: list[str] = Field(default_factory=list)   # e.g. ["pharmacology", "cardiology"]


class Evidence(BaseModel):
    """A single retrieved source (PubMed article, guideline, trial)."""
    source_type: str             # "pubmed" | "clinicaltrials" | "guideline"
    title: str
    abstract: Optional[str] = None
    pmid: Optional[str] = None
    doi: Optional[str] = None
    nct_id: Optional[str] = None   # ClinicalTrials.gov ID
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = None
    impact_factor: float = 0.0
    citation_count: int = 0
    author_score: float = 0.0      # 0–1 based on h-index / institutional rank
    credibility_score: float = 0.0 # 0.6*IF_norm + 0.2*Cite_norm + 0.1*Recency + 0.1*Author
    is_challenged: bool = False    # flagged by Agent 2 before forwarding
    challenge_reason: Optional[str] = None


class EvidenceSet(BaseModel):
    """Ranked collection of Evidence, output of Agent 2."""
    query_intent: QueryIntent
    items: list[Evidence] = Field(default_factory=list)
    total_retrieved: int = 0


class ValidationResult(BaseModel):
    """Per-evidence validation outcome from Agent 3."""
    evidence: Evidence
    grade: EvidenceGrade
    medlineplus_confirmed: bool = False
    kg_consistent: bool = True          # Neo4j graph consistency check
    kg_contradiction: Optional[str] = None
    is_rejected: bool = False
    rejection_reason: Optional[str] = None


class ValidationReport(BaseModel):
    """Full output of Agent 3 (Validation Specialist)."""
    query_intent: QueryIntent
    results: list[ValidationResult] = Field(default_factory=list)

    @property
    def accepted(self) -> list[ValidationResult]:
        return [r for r in self.results if not r.is_rejected]

    @property
    def grade_a_b_count(self) -> int:
        return sum(1 for r in self.accepted if r.grade in (EvidenceGrade.A, EvidenceGrade.B))


class Citation(BaseModel):
    """A structured citation for the final answer."""
    title: str
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = None
    pmid: Optional[str] = None
    doi: Optional[str] = None
    nct_id: Optional[str] = None
    grade: str  # A/B/C/D


class Answer(BaseModel):
    """Terminal output of Agent 4 (Synthesis Agent)."""
    query: str
    answer_text: str
    citations: list[Citation] = Field(default_factory=list)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    evidence_grades: list[str] = Field(default_factory=list)   # e.g. ["A", "A", "B"]
    is_safe: bool = True
    disclaimer: str = (
        "⚠️ This information is for educational purposes only and does not "
        "constitute medical advice. Always consult a qualified healthcare "
        "professional before making any medical decision."
    )


# ── Inter-Agent Message Envelope ──────────────────────────────────────────────

class AgentMessage(BaseModel):
    """Envelope wrapping all inter-agent communication."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sender: AgentID
    recipient: AgentID
    message_type: MessageType
    payload: Any = None      # QueryIntent | EvidenceSet | ValidationReport | Answer | str
    reason: Optional[str] = None    # populated on REJECT / ESCALATE / CHALLENGE
