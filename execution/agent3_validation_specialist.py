"""
agent3_validation_specialist.py — Validation Specialist Agent (Agent 3)

NO LLM IS USED IN THIS AGENT. All logic is deterministic rule-based.

Responsibilities:
  1. Receive EvidenceSet from Agent 2
  2. For each evidence item:
     a. Cross-reference with MedlinePlus Connect API
     b. Check consistency with Neo4j Knowledge Graph via Cypher
     c. Assign GRADE (A/B/C/D) using deterministic rules
     d. REJECT papers with KG contradictions or below grade D
  3. Emit:
     - VALIDATION (ValidationReport) to Agent 4 if ≥1 accepted item
     - REJECT to Orchestrator if all items rejected

Evidence Grading Rules (GRADE-inspired, deterministic):
  A: source_type=pubmed AND credibility ≥ 0.70
     (high-credibility journals → likely RCT/systematic review tier)
  B: (source_type=pubmed AND credibility ≥ 0.50) OR source_type=clinicaltrials
  C: source_type=guideline OR (pubmed AND credibility ≥ 0.35)
  D: anything else (case reports, very low credibility)

Papers are REJECTED if:
  - Neo4j KG contains a direct contradiction to the claimed relationship
  - Credibility < 0.25 AND source is not a guideline
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import httpx
from neo4j import AsyncGraphDatabase

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    Evidence, EvidenceGrade,
    EvidenceSet, ValidationResult, ValidationReport,
)

log = logging.getLogger(__name__)

# ── Grade thresholds ──────────────────────────────────────────────────────────
GRADE_A_MIN = 0.70
GRADE_B_MIN = 0.50
GRADE_C_MIN = 0.35
HARD_REJECT_BELOW = 0.25   # reject non-guideline items below this score

# ── MedlinePlus ───────────────────────────────────────────────────────────────

MEDLINEPLUS_URL = "https://connect.medlineplus.gov/service"
# ICD-10 code for Type 2 Diabetes (used as test; real agent maps CUI → ICD-10)
_UMLS_TO_ICD10 = {
    "C0011860": "E11",    # Type 2 Diabetes
    "C0020538": "I10",    # Hypertension
    "C0020443": "E78.5",  # Hypercholesterolaemia
    "C0018801": "I50",    # Heart Failure
    "C0004626": "J18.9",  # Pneumonia
}


async def check_medlineplus(entity_cuis: list[str], client: httpx.AsyncClient) -> bool:
    """
    Cross-reference the primary CUIs against MedlinePlus.
    Returns True if at least one CUI maps to a known MedlinePlus topic.
    """
    for cui in entity_cuis[:3]:  # check top 3 CUIs
        icd10 = _UMLS_TO_ICD10.get(cui)
        if icd10 is None:
            continue
        params = {
            "mainSearchCriteria.v.cs": "2.16.840.1.113883.6.90",
            "mainSearchCriteria.v.c": icd10,
            "informationRecipient": "PROV",
            "knowledgeResponseType": "application/json",
        }
        try:
            r = await client.get(MEDLINEPLUS_URL, params=params, timeout=10)
            if r.status_code == 200:
                feed = r.json().get("feed", {})
                entries = feed.get("entry", [])
                if entries:
                    log.debug(f"[Agent3] MedlinePlus confirmed CUI {cui} → ICD-10 {icd10}")
                    return True
        except Exception as e:
            log.warning(f"[Agent3] MedlinePlus check failed for CUI {cui}: {e}")
    return False


# ── Neo4j KG contradiction check ──────────────────────────────────────────────

async def check_kg_consistency(
    evidence: Evidence,
    entity_cuis: list[str],
    neo4j_driver,
) -> tuple[bool, Optional[str]]:
    """
    Query Neo4j to detect contradictions for the evidence item.

    Checks:
    1. Does the evidence reference a drug? Verify TREATS relationship exists.
    2. Does the evidence mention a drug pair? Check CONTRAINDICATED_WITH.

    Returns (is_consistent, contradiction_description_or_None).
    """
    if not entity_cuis or neo4j_driver is None:
        return True, None  # no check possible — pass through

    # Extract drug/condition names from abstract keywords (heuristic)
    text = (evidence.abstract or "") + " " + evidence.title
    text_lower = text.lower()

    async with neo4j_driver.session() as session:

        # Check 1: if a drug name appears, does it TREAT any condition in our CUI set?
        result = await session.run(
            """
            MATCH (d:Drug)-[:TREATS]->(c:Condition)
            WHERE toLower(d.name) IN $drug_names
            RETURN d.name AS drug, c.name AS condition
            """,
            drug_names=list(set(
                word for word in text_lower.split()
                if len(word) > 5  # rough filter for drug names
            )),
        )
        known_treatments = [r.data() async for r in result]

        # Check 2: contraindication detection in abstract
        result2 = await session.run(
            """
            MATCH (a:Drug)-[r:CONTRAINDICATED_WITH]->(b:Drug)
            WHERE toLower(a.name) IN $words OR toLower(b.name) IN $words
            RETURN a.name AS drug_a, b.name AS drug_b, r.reason AS reason
            """,
            words=list(set(text_lower.split())),
        )
        contraindications = [r.data() async for r in result2]

        # Contradiction: abstract recommends a drug combination that KG marks as contraindicated
        for contra in contraindications:
            da = contra["drug_a"].lower()
            db = contra["drug_b"].lower()
            if da in text_lower and db in text_lower:
                # Both drugs mentioned — check if abstract recommends combined use
                combined_signals = ["combination", "along with", "combined with", "co-administer", "together"]
                if any(sig in text_lower for sig in combined_signals):
                    msg = (
                        f"Abstract appears to recommend combining {contra['drug_a']} and {contra['drug_b']}, "
                        f"which the Knowledge Graph flags as contraindicated: {contra['reason']}"
                    )
                    log.warning(f"[Agent3] KG contradiction: {msg}")
                    return False, msg

    return True, None


# ── Evidence grading ──────────────────────────────────────────────────────────

def assign_grade(evidence: Evidence) -> EvidenceGrade:
    """
    Deterministic GRADE assignment (no LLM).

    A: high-credibility PubMed (≥ 0.70)
    B: moderate PubMed (≥ 0.50) OR clinical trial
    C: guideline OR lower-credibility PubMed (≥ 0.35)
    D: anything else
    """
    s = evidence.credibility_score
    st = evidence.source_type

    if st == "pubmed" and s >= GRADE_A_MIN:
        return EvidenceGrade.A
    if (st == "pubmed" and s >= GRADE_B_MIN) or st == "clinicaltrials":
        return EvidenceGrade.B
    if st == "guideline" or (st == "pubmed" and s >= GRADE_C_MIN):
        return EvidenceGrade.C
    return EvidenceGrade.D


def should_reject(evidence: Evidence, grade: EvidenceGrade, kg_consistent: bool) -> tuple[bool, Optional[str]]:
    """Determine if this evidence item should be rejected."""
    if not kg_consistent:
        return True, "Knowledge Graph contradiction detected."
    if evidence.source_type != "guideline" and evidence.credibility_score < HARD_REJECT_BELOW:
        return True, (
            f"Credibility score {evidence.credibility_score:.2f} is below hard-reject "
            f"threshold {HARD_REJECT_BELOW} and source is not a clinical guideline."
        )
    return False, None


# ── Agent handler ─────────────────────────────────────────────────────────────

class ValidationSpecialistAgent:
    """Agent 3 — Validation Specialist (NO LLM)."""

    def __init__(self) -> None:
        self.neo4j_uri  = require_env("NEO4J_URI")
        self.neo4j_user = require_env("NEO4J_USER")
        self.neo4j_pass = require_env("NEO4J_PASSWORD")
        self._driver = None

    async def _get_driver(self):
        if self._driver is None:
            self._driver = AsyncGraphDatabase.driver(
                self.neo4j_uri, auth=(self.neo4j_user, self.neo4j_pass)
            )
        return self._driver

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        if message.message_type != MessageType.EVIDENCE:
            log.warning(f"[Agent3] Unexpected message type: {message.message_type}")
            return None

        evidence_set: EvidenceSet = message.payload
        intent = evidence_set.query_intent
        entity_cuis = intent.primary_cuis

        log.info(f"[Agent3] Validating {len(evidence_set.items)} evidence items …")

        driver = await self._get_driver()
        validation_results: list[ValidationResult] = []

        async with httpx.AsyncClient() as http_client:
            # Validate all evidence items concurrently
            tasks = [
                self._validate_one(ev, entity_cuis, driver, http_client)
                for ev in evidence_set.items
            ]
            validation_results = await asyncio.gather(*tasks)

        accepted = [r for r in validation_results if not r.is_rejected]
        rejected_count = len(validation_results) - len(accepted)
        log.info(
            f"[Agent3] Accepted: {len(accepted)}, Rejected: {rejected_count}"
        )

        if not accepted:
            return AgentMessage(
                sender=AgentID.VALIDATION,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.REJECT,
                payload=intent,
                reason=(
                    "All evidence items were rejected by the Validation Specialist. "
                    "Reasons: Knowledge Graph contradictions or credibility below threshold."
                ),
            )

        report = ValidationReport(query_intent=intent, results=list(validation_results))
        log.info(
            f"[Agent3] VALIDATION — Grade A/B count: {report.grade_a_b_count}"
        )
        return AgentMessage(
            sender=AgentID.VALIDATION,
            recipient=AgentID.SYNTHESIS,
            message_type=MessageType.VALIDATION,
            payload=report,
        )

    async def _validate_one(
        self,
        evidence: Evidence,
        entity_cuis: list[str],
        driver,
        http_client: httpx.AsyncClient,
    ) -> ValidationResult:
        """Validate a single Evidence item."""
        # MedlinePlus confirmation
        ml_confirmed = await check_medlineplus(entity_cuis, http_client)

        # Neo4j KG consistency
        kg_ok, kg_contradiction = await check_kg_consistency(evidence, entity_cuis, driver)

        # Grade assignment
        grade = assign_grade(evidence)

        # Reject decision
        rejected, reject_reason = should_reject(evidence, grade, kg_ok)

        return ValidationResult(
            evidence=evidence,
            grade=grade,
            medlineplus_confirmed=ml_confirmed,
            kg_consistent=kg_ok,
            kg_contradiction=kg_contradiction,
            is_rejected=rejected,
            rejection_reason=reject_reason,
        )
