"""
agent3_validation_specialist.py — Validation Specialist Agent (Agent 3) — MedRAG v2.0

Responsibilities:
  1. Receive EvidenceSet (top-15) from Agent 2
  2. Cross-encoder re-ranking: score all 15 candidates vs original query; keep top-8
  3. For each kept item:
     a. Cross-reference with MedlinePlus Connect API
     b. BFS multi-hop reasoning across 4-tier Neo4j KG (max 3 hops)
     c. Assign per-document GRADE (A/B/C/D)
     d. REJECT papers with KG contradictions or below hard threshold
  4. Run contradiction detector across accepted items
  5. Compute cluster-level aggregate grade
  6. Emit VALIDATION (ValidationReport) to Agent 4

v2 changes vs v1:
  - Single-hop KG check → BFS multi-hop traversal (3 hops) with path strings
  - Single-doc grade → cluster-level grade
  - No re-ranking → cross-encoder MiniLM re-ranking
  - No contradiction check → TF-IDF cosine contradiction detector

Reads from .env:
  NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import httpx
import numpy as np
from neo4j import AsyncGraphDatabase

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    Evidence, EvidenceGrade,
    EvidenceSet, ValidationResult, ValidationReport,
)

log = logging.getLogger(__name__)

_HAS_CONTRA_REL: bool | None = None

# ── Grade thresholds ──────────────────────────────────────────────────────────
GRADE_A_MIN      = 0.70
GRADE_B_MIN      = 0.50
GRADE_C_MIN      = 0.35
HARD_REJECT_BELOW = 0.25

# v2: how many candidates to keep after cross-encoder re-ranking
CROSS_ENCODER_KEEP = 8
# v2: top N docs for cluster-level grade aggregation
CLUSTER_GRADE_TOP  = 5
# v2: contradiction similarity threshold
CONTRADICTION_SIM_THRESHOLD = 0.85

# ── Cross-encoder re-ranking model (v2 NEW) ───────────────────────────────────

import threading as _threading
_cross_encoder = None
_ce_load_failed = False          # sentinel: stop retrying if broken
_ce_lock = _threading.Lock()

def _get_cross_encoder():
    """Load cross-encoder/ms-marco-MiniLM-L-6-v2. Thread-safe, cached at module level."""
    global _cross_encoder, _ce_load_failed
    if _cross_encoder is not None:
        return _cross_encoder
    if _ce_load_failed:
        return None
    with _ce_lock:
        if _cross_encoder is not None:
            return _cross_encoder
        if _ce_load_failed:
            return None
        try:
            from sentence_transformers import CrossEncoder
            import os as _os
            _os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            _cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            log.debug("[Agent3] Loaded cross-encoder ms-marco-MiniLM-L-6-v2.")
        except ImportError:
            log.warning("[Agent3] sentence-transformers not installed. Cross-encoder disabled.")
            _ce_load_failed = True
        except Exception as e:
            err_str = str(e)
            if "client has been closed" in err_str or "Cannot send a request" in err_str:
                log.warning(
                    "[Agent3] httpx client conflict loading cross-encoder. "
                    "Run orchestrator from CLI (preload happens before asyncio). "
                    "Falling back to credibility sort."
                )
            else:
                log.warning(f"[Agent3] Cross-encoder load failed: {e}")
            _ce_load_failed = True
    return _cross_encoder


def preload_cross_encoder() -> bool:
    """
    Public sync function: call this BEFORE asyncio.run() in orchestrator.main()
    to avoid the Windows httpx/asyncio conflict on cross-encoder load.
    Returns True if loaded successfully, False otherwise.
    """
    global _ce_load_failed
    if _cross_encoder is not None:
        return True
    _ce_load_failed = False  # reset only if model is not loaded yet
    model = _get_cross_encoder()
    return model is not None


def rerank_with_cross_encoder(
    query: str,
    candidates: list[Evidence],
    keep: int = CROSS_ENCODER_KEEP,
) -> list[Evidence]:
    """
    Score all candidates against the original query using MiniLM cross-encoder.
    Returns top `keep` candidates with cross_encoder_score assigned.
    Falls back to credibility sort on failure.
    """
    ce = _get_cross_encoder()
    if ce is None or not candidates:
        log.debug("[Agent3] Cross-encoder unavailable; falling back to credibility sort.")
        sorted_cands = sorted(candidates, key=lambda e: e.rrf_score + e.credibility_score, reverse=True)
        return sorted_cands[:keep]

    try:
        pairs = [(query, f"{ev.title}. {ev.abstract or ''}") for ev in candidates]
        scores = ce.predict(pairs, show_progress_bar=False).tolist()
        for ev, score in zip(candidates, scores):
            ev.cross_encoder_score = round(float(score), 4)
        ranked = sorted(candidates, key=lambda e: e.cross_encoder_score, reverse=True)
        log.debug(
            f"[Agent3] Cross-encoder re-ranked {len(candidates)} → keeping top {keep}. "
            f"Best score: {ranked[0].cross_encoder_score:.3f}"
        )
        return ranked[:keep]
    except Exception as e:
        log.warning(f"[Agent3] Cross-encoder scoring failed: {e}")
        return sorted(candidates, key=lambda e: e.rrf_score, reverse=True)[:keep]


# ── Contradiction detector (v2 NEW) ──────────────────────────────────────────

def detect_contradictions(evidence_items: list[Evidence]) -> dict[int, str]:
    """
    TF-IDF cosine similarity between claim-bearing sentences across documents.
    If two documents have very high sentence-level similarity but opposing polarity signals,
    flag both as contradicting.
    Returns {evidence_index: contradiction_detail}.

    Heuristic: high similarity (>0.85) + opposing polarity words = contradiction.
    """
    from collections import defaultdict

    flagged: dict[int, str] = {}
    if len(evidence_items) < 2:
        return flagged

    # Extract abstract sentences with opposition signals
    positive_signals = {"effective", "significant improvement", "superior", "recommended",
                        "beneficial", "reduces", "prevents", "protects"}
    negative_signals = {"no significant", "no benefit", "inferior", "not recommended",
                        "harmful", "increases risk", "failed to", "did not"}

    def get_polarity(text: str) -> str:
        t = text.lower()
        has_pos = any(p in t for p in positive_signals)
        has_neg = any(n in t for n in negative_signals)
        if has_pos and not has_neg:
            return "positive"
        if has_neg and not has_pos:
            return "negative"
        return "neutral"

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        abstracts = [ev.abstract or ev.title for ev in evidence_items]
        polarities = [get_polarity(a) for a in abstracts]

        tf = TfidfVectorizer(max_features=500, stop_words="english")
        mat = tf.fit_transform(abstracts).toarray()

        for i in range(len(evidence_items)):
            for j in range(i + 1, len(evidence_items)):
                # Cosine similarity
                vi, vj = mat[i], mat[j]
                norm_i, norm_j = np.linalg.norm(vi), np.linalg.norm(vj)
                if norm_i == 0 or norm_j == 0:
                    continue
                sim = float(vi @ vj / (norm_i * norm_j))
                # High similarity + opposing polarity = potential contradiction
                if sim > CONTRADICTION_SIM_THRESHOLD:
                    pi, pj = polarities[i], polarities[j]
                    if {pi, pj} == {"positive", "negative"}:
                        msg = (
                            f"Contradicts [{j}] '{evidence_items[j].title[:50]}' "
                            f"(sim={sim:.2f}, polarity: {pi} vs {pj})"
                        )
                        flagged[i] = msg
                        flagged[j] = (
                            f"Contradicts [{i}] '{evidence_items[i].title[:50]}' "
                            f"(sim={sim:.2f}, polarity: {pj} vs {pi})"
                        )
    except ImportError:
        log.debug("[Agent3] scikit-learn not available; contradiction detector disabled.")
    except Exception as e:
        log.warning(f"[Agent3] Contradiction detector error: {e}")

    if flagged:
        log.debug(f"[Agent3] Contradiction detector flagged {len(flagged)} documents.")
    return flagged


# ── Cluster-level grade (v2 NEW) ──────────────────────────────────────────────

def compute_cluster_grade(results: list[ValidationResult]) -> str:
    """
    Compute aggregate cluster grade from top CLUSTER_GRADE_TOP accepted docs.
    Grade computed as weighted average of per-doc grade weights.
    Returns "A", "B", "C", or "D".
    """
    grade_weight = {EvidenceGrade.A: 1.0, EvidenceGrade.B: 0.75, EvidenceGrade.C: 0.5, EvidenceGrade.D: 0.25}
    accepted = [r for r in results if not r.is_rejected][:CLUSTER_GRADE_TOP]
    if not accepted:
        return "D"
    avg = sum(grade_weight.get(r.grade, 0.0) for r in accepted) / len(accepted)
    if avg >= 0.875:
        return "A"
    if avg >= 0.625:
        return "B"
    if avg >= 0.375:
        return "C"
    return "D"


# ── MedlinePlus ───────────────────────────────────────────────────────────────

MEDLINEPLUS_URL = "https://connect.medlineplus.gov/service"
_UMLS_TO_ICD10 = {
    "C0011860": "E11",    # Type 2 Diabetes
    "C0020538": "I10",    # Hypertension
    "C0020443": "E78.5",  # Hypercholesterolaemia
    "C0018801": "I50",    # Heart Failure
    "C0004626": "J18.9",  # Pneumonia
}


async def check_medlineplus(entity_cuis: list[str], client: httpx.AsyncClient) -> bool:
    for cui in entity_cuis[:3]:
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
                feed    = r.json().get("feed", {})
                entries = feed.get("entry", [])
                if entries:
                    log.debug(f"[Agent3] MedlinePlus confirmed CUI {cui} → ICD-10 {icd10}")
                    return True
        except Exception as e:
            log.warning(f"[Agent3] MedlinePlus check failed for CUI {cui}: {e}")
    return False


# ── Neo4j BFS multi-hop KG traversal (v2 NEW) ────────────────────────────────

async def run_bfs_multihop(
    entity_cuis: list[str],
    neo4j_driver,
    max_hops: int = 3,
) -> list[str]:
    """
    BFS traversal across 4-tier Neo4j KG (Symptom→Syndrome→Disease→Treatment).
    Returns list of path strings like "Drug:Metformin→TREATS→Disease:Type 2 Diabetes".
    Falls back gracefully if driver is None or no paths found.
    """
    if not entity_cuis or neo4j_driver is None:
        return []

    paths: list[str] = []
    try:
        async with neo4j_driver.session() as session:
            result = await session.run(
                """
                MATCH path = (start)-[*1..{max_hops}]->(end)
                WHERE start.cui IN $cuis OR end.cui IN $cuis
                WITH path, relationships(path) AS rels, nodes(path) AS ns
                WHERE length(path) >= 1
                RETURN [n in ns | coalesce(n.name, n.cui, toString(id(n)))] AS node_names,
                       [r in rels | type(r)] AS rel_types
                LIMIT 20
                """.replace("{max_hops}", str(max_hops)),
                cuis=entity_cuis,
            )
            async for record in result:
                node_names = record["node_names"]
                rel_types  = record["rel_types"]
                if node_names and rel_types:
                    # Interleave: n0 → r0 → n1 → r1 → n2 ...
                    path_parts = [node_names[0]]
                    for rel, node in zip(rel_types, node_names[1:]):
                        path_parts.append(f"→{rel}→")
                        path_parts.append(node)
                    paths.append("".join(path_parts))
    except Exception as e:
        log.warning(f"[Agent3] BFS multi-hop traversal failed: {e}")

    log.debug(f"[Agent3] BFS found {len(paths)} KG paths for CUIs {entity_cuis[:3]}")
    return paths[:10]  # cap at 10 paths


# ── Neo4j KG contradiction check (v1 retained, enhanced) ─────────────────────

async def check_kg_consistency(
    evidence: Evidence,
    entity_cuis: list[str],
    neo4j_driver,
) -> tuple[bool, Optional[str]]:
    """
    Query Neo4j to detect direct contradictions (drug pair contraindications).
    Returns (is_consistent, contradiction_description).
    """
    if not entity_cuis or neo4j_driver is None:
        return True, None

    text       = (evidence.abstract or "") + " " + evidence.title
    text_lower = text.lower()

    async with neo4j_driver.session() as session:
        # Check TREATS relationship plausibility
        result = await session.run(
            """
            MATCH (d:Drug)-[:TREATS]->(c)
            WHERE toLower(d.name) IN $words
            RETURN d.name AS drug, c.name AS condition
            """,
            words=list(set(w for w in text_lower.split() if len(w) > 5)),
        )
        _ = [r.data() async for r in result]  # used for future plausibility checks

        # Contraindication detection
        global _HAS_CONTRA_REL
        if _HAS_CONTRA_REL is None:
            rels_result = await session.run(
                "CALL db.relationshipTypes() YIELD relationshipType "
                "RETURN collect(relationshipType) AS rels"
            )
            rels_row = await rels_result.single()
            rels = rels_row["rels"] if rels_row else []
            _HAS_CONTRA_REL = "CONTRAINDICATED_WITH" in rels

        if _HAS_CONTRA_REL:
            result2 = await session.run(
                """
                MATCH (a:Drug)-[r:CONTRAINDICATED_WITH]->(b:Drug)
                WHERE toLower(a.name) IN $words OR toLower(b.name) IN $words
                RETURN a.name AS drug_a, b.name AS drug_b,
                       coalesce(r.reason, 'unspecified') AS reason
                """,
                words=list(set(text_lower.split())),
            )
            contraindications = [r.data() async for r in result2]
            for contra in contraindications:
                da = contra["drug_a"].lower()
                db_ = contra["drug_b"].lower()
                if da in text_lower and db_ in text_lower:
                    combined_signals = ["combination", "along with", "combined with",
                                        "co-administer", "together"]
                    if any(sig in text_lower for sig in combined_signals):
                        msg = (
                            f"Abstract recommends combining {contra['drug_a']} and "
                            f"{contra['drug_b']}, which the KG flags as contraindicated: "
                            f"{contra['reason']}"
                        )
                        log.warning(f"[Agent3] KG contradiction: {msg}")
                        return False, msg

    return True, None


# ── Evidence grading ──────────────────────────────────────────────────────────

CURRENT_YEAR_FOR_GRADE = 2026

def _effective_credibility(evidence: Evidence) -> float:
    """
    When Scimago data is unavailable (impact_factor == 0.0) the standard
    credibility formula collapses to ~0.05 and rejects almost everything.
    Fall back to a recency-weighted score so recent PubMed articles are
    graded fairly when we have no journal-IF data.
    """
    if evidence.impact_factor > 0.0:
        return evidence.credibility_score  # we have real IF data — trust it

    # No IF data: use recency (80%) + author_score (20%)
    year = evidence.year or CURRENT_YEAR_FOR_GRADE
    recency = max(0.0, 1.0 - 0.04 * (CURRENT_YEAR_FOR_GRADE - year))
    author  = min(max(evidence.author_score, 0.0), 1.0)
    # Citation data may or may not be available
    cite_norm = min(evidence.citation_count / 200.0, 1.0) if evidence.citation_count else 0.0
    return round(0.5 * recency + 0.3 * cite_norm + 0.2 * author, 4)


def assign_grade(evidence: Evidence) -> EvidenceGrade:
    """Deterministic per-document GRADE assignment."""
    s  = _effective_credibility(evidence)
    st = evidence.source_type

    if st == "pubmed" and s >= GRADE_A_MIN:
        return EvidenceGrade.A
    if (st == "pubmed" and s >= GRADE_B_MIN) or st == "clinicaltrials":
        return EvidenceGrade.B
    if st == "guideline" or (st == "pubmed" and s >= GRADE_C_MIN):
        return EvidenceGrade.C
    return EvidenceGrade.D


def should_reject(evidence: Evidence, grade: EvidenceGrade, kg_consistent: bool) -> tuple[bool, Optional[str]]:
    if not kg_consistent:
        return True, "Knowledge Graph contradiction detected."
    # Use effective credibility (recency-based fallback when no Scimago IF data)
    eff = _effective_credibility(evidence)
    if evidence.source_type != "guideline" and eff < HARD_REJECT_BELOW:
        return True, (
            f"Effective credibility {eff:.2f} below hard-reject "
            f"threshold {HARD_REJECT_BELOW} and source is not a clinical guideline."
        )
    return False, None


# ── Agent handler ─────────────────────────────────────────────────────────────

class ValidationSpecialistAgent:
    """Agent 3 — Validation Specialist (v2: cross-encoder rerank, BFS multi-hop, contradiction detector)."""

    def __init__(self) -> None:
        self.neo4j_uri  = require_env("NEO4J_URI")
        self.neo4j_user = require_env("NEO4J_USER")
        self.neo4j_pass = require_env("NEO4J_PASSWORD")
        self._driver    = None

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
        intent     = evidence_set.query_intent
        entity_cuis = intent.primary_cuis

        log.debug(f"[Agent3] Received {len(evidence_set.items)} candidates for validation.")

        # ── Step 1: Cross-encoder re-ranking (v2) ───────────────────────────
        candidates = rerank_with_cross_encoder(
            query=intent.raw_query,
            candidates=evidence_set.items,
            keep=CROSS_ENCODER_KEEP,
        )
        log.debug(f"[Agent3] After cross-encoder: {len(candidates)} candidates.")

        driver = await self._get_driver()
        validation_results: list[ValidationResult] = []

        # ── Step 2: Validate each candidate ────────────────────────────────
        async with httpx.AsyncClient() as http_client:
            tasks = [
                self._validate_one(ev, entity_cuis, driver, http_client)
                for ev in candidates
            ]
            validation_results = await asyncio.gather(*tasks)

        # ── Step 3: Contradiction detection across accepted items (v2) ──────
        accepted_evs = [r.evidence for r in validation_results if not r.is_rejected]
        contradiction_map = detect_contradictions(accepted_evs)

        # Apply contradiction flags (reduce grade for flagged items)
        for result in validation_results:
            if result.is_rejected:
                continue
            ev_idx = next(
                (i for i, ev in enumerate(accepted_evs) if ev.pmid == result.evidence.pmid
                 and ev.title == result.evidence.title),
                None,
            )
            if ev_idx is not None and ev_idx in contradiction_map:
                result.contradiction_flag   = True
                result.contradiction_detail = contradiction_map[ev_idx]
                # Downgrade by one level
                grade_order = [EvidenceGrade.A, EvidenceGrade.B, EvidenceGrade.C, EvidenceGrade.D]
                current_idx = grade_order.index(result.grade) if result.grade in grade_order else 3
                result.grade = grade_order[min(current_idx + 1, 3)]
                log.debug(f"[Agent3] Downgraded '{result.evidence.title[:40]}' due to contradiction.")

        # ── Step 4: BFS multi-hop KG paths for all CUIs (v2) ────────────────
        kg_paths = await run_bfs_multihop(entity_cuis, driver)
        # Distribute KG paths to accepted results
        for result in validation_results:
            if not result.is_rejected and kg_paths:
                result.kg_paths = kg_paths

        accepted  = [r for r in validation_results if not r.is_rejected]
        rejected_count = len(validation_results) - len(accepted)
        log.debug(f"[Agent3] Accepted: {len(accepted)}, Rejected: {rejected_count}")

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
                iteration=message.iteration,
            )

        # ── Step 5: Cluster-level grade (v2) ─────────────────────────────────
        cluster_grade = compute_cluster_grade(validation_results)
        log.debug(f"[Agent3] Cluster grade: {cluster_grade}")

        report = ValidationReport(
            query_intent=intent,
            results=list(validation_results),
            cluster_grade=cluster_grade,
            cross_encoder_applied=True,
        )

        log.info(
            f"[Agent3] VALIDATION — Cluster={cluster_grade}, "
            f"Grade A/B count: {report.grade_a_b_count}, "
            f"KG paths: {len(kg_paths)}"
        )
        return AgentMessage(
            sender=AgentID.VALIDATION,
            recipient=AgentID.SYNTHESIS,
            message_type=MessageType.VALIDATION,
            payload=report,
            iteration=message.iteration,
        )

    async def _validate_one(
        self,
        evidence: Evidence,
        entity_cuis: list[str],
        driver,
        http_client: httpx.AsyncClient,
    ) -> ValidationResult:
        """Validate a single Evidence item."""
        ml_confirmed           = await check_medlineplus(entity_cuis, http_client)
        kg_ok, kg_contradiction = await check_kg_consistency(evidence, entity_cuis, driver)
        grade                  = assign_grade(evidence)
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
