"""
agent2_retrieval_specialist.py — Retrieval Specialist Agent (Agent 2)

Responsibilities:
  1. Receive QueryIntent from Agent 1
  2. Search PubMed, ClinicalTrials.gov, and the Guidelines SQLite DB
  3. Score each result using:
       credibility = 0.6×IF_norm + 0.2×Cite_norm + 0.1×Recency_norm + 0.1×Author_norm
  4. Emit:
     - EVIDENCE (EvidenceSet) to Agent 3 if credible results found
     - CHALLENGE alongside specific flagged papers if credibility < threshold
     - REJECT to Orchestrator if no results found at all

Reads from .env:
  NCBI_API_KEY
"""

from __future__ import annotations

import asyncio
import csv
import logging
import sqlite3
import math
from pathlib import Path
from typing import Optional

import httpx
from Bio import Entrez

from execution.utils import require_env, TMP_DIR
from execution.models import (
    AgentID, AgentMessage, MessageType,
    Evidence, EvidenceSet, QueryIntent,
)

log = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

MAX_PUBMED_RESULTS    = 10
MAX_TRIAL_RESULTS     = 5
MAX_GUIDELINE_RESULTS = 5
CHALLENGE_THRESHOLD   = 0.40    # papers below this credibility get CHALLENGE flag
CURRENT_YEAR          = 2026    # for recency calculation

SCIMAGO_CSV = TMP_DIR / "scimagojr.csv"   # optional, download from scimagojr.com
GUIDELINES_DB = TMP_DIR / "guidelines.db"


# ── Impact Factor lookup ──────────────────────────────────────────────────────

def _load_scimago_if() -> dict[str, float]:
    """
    Load journal impact factors from Scimago JR CSV.
    Returns {journal_title_lower: SJR_score}.
    Falls back to empty dict if file not present.
    """
    if not SCIMAGO_CSV.exists():
        log.warning(
            f"[Agent2] Scimago CSV not found at {SCIMAGO_CSV}. "
            "IF scores will default to 0. "
            "Download from https://www.scimagojr.com/journalrank.php"
        )
        return {}
    result = {}
    with open(SCIMAGO_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            title = row.get("Title", "").lower().strip()
            try:
                sjr = float(row.get("SJR", "0").replace(",", "."))
                result[title] = sjr
            except ValueError:
                pass
    log.info(f"[Agent2] Loaded {len(result)} journal IF entries from Scimago.")
    return result


_IF_CACHE: dict[str, float] | None = None


def get_if(journal: str) -> float:
    """Return SJR impact factor for a journal, or 0 if not found."""
    global _IF_CACHE
    if _IF_CACHE is None:
        _IF_CACHE = _load_scimago_if()
    return _IF_CACHE.get(journal.lower().strip(), 0.0)


# ── Normalisation helper ──────────────────────────────────────────────────────

def _norm(value: float, max_val: float) -> float:
    """Normalise value to [0, 1] using a soft cap."""
    if max_val == 0:
        return 0.0
    return min(value / max_val, 1.0)


def compute_credibility(
    impact_factor: float,
    citation_count: int,
    year: Optional[int],
    author_score: float,
) -> float:
    """
    credibility = 0.6×IF_norm + 0.2×Cite_norm + 0.1×Recency_norm + 0.1×Author_norm

    Normalisation caps:
      IF:      50  (top journals ~20–50)
      Cites:   500
      Recency: up to 1.0 for current year, decays 0.05/year
      Author:  already 0–1
    """
    if_norm      = _norm(impact_factor, 50)
    cite_norm    = _norm(citation_count, 500)
    recency_norm = max(0.0, 1.0 - 0.05 * (CURRENT_YEAR - (year or CURRENT_YEAR)))
    author_norm  = min(max(author_score, 0.0), 1.0)

    return round(
        0.6 * if_norm + 0.2 * cite_norm + 0.1 * recency_norm + 0.1 * author_norm, 4
    )


# ── PubMed retrieval ──────────────────────────────────────────────────────────

async def search_pubmed(query_intent: QueryIntent, api_key: str) -> list[Evidence]:
    """
    Search PubMed using Biopython Entrez (run in thread pool to avoid blocking).
    Constructs MeSH-aware query from QueryIntent CUIs.
    """
    # Build search query: preferred names + CUI-based MeSH terms
    terms = []
    for ent in query_intent.entities:
        if ent.preferred_name:
            terms.append(f'"{ent.preferred_name}"[MeSH Terms]')
        elif ent.text:
            terms.append(f'"{ent.text}"')
    if not terms:
        terms = [f'"{query_intent.raw_query}"']

    search_str = " AND ".join(terms)
    Entrez.email = "medqa_system@example.com"
    Entrez.api_key = api_key

    def _do_search():
        handle = Entrez.esearch(db="pubmed", term=search_str, retmax=MAX_PUBMED_RESULTS, sort="relevance")
        record = Entrez.read(handle)
        handle.close()
        pmids = record.get("IdList", [])
        if not pmids:
            return []
        # Fetch abstracts
        fetch_handle = Entrez.efetch(db="pubmed", id=",".join(pmids), rettype="abstract", retmode="xml")
        fetch_record = Entrez.read(fetch_handle)
        fetch_handle.close()
        return fetch_record.get("PubmedArticle", [])

    try:
        articles = await asyncio.get_event_loop().run_in_executor(None, _do_search)
    except Exception as e:
        log.error(f"[Agent2] PubMed search failed: {e}")
        return []

    results: list[Evidence] = []
    for article in articles:
        try:
            citation = article["MedlineCitation"]
            art_info = citation.get("Article", {})
            title = str(art_info.get("ArticleTitle", ""))
            abstract_obj = art_info.get("Abstract", {})
            abstract = " ".join(str(t) for t in abstract_obj.get("AbstractText", []))
            pmid = str(citation["PMID"])
            pub_date = art_info.get("Journal", {}).get("JournalIssue", {}).get("PubDate", {})
            year = int(str(pub_date.get("Year", CURRENT_YEAR)))
            journal = str(art_info.get("Journal", {}).get("Title", ""))
            authors_list = art_info.get("AuthorList", [])
            authors = [
                f"{a.get('LastName', '')} {a.get('ForeName', '')}".strip()
                for a in authors_list if isinstance(a, dict)
            ][:5]  # limit to 5 authors

            if_score = get_if(journal)
            # Citation count: not directly in Entrez; approximate as 0 without Semantic Scholar
            cred = compute_credibility(if_score, 0, year, 0.5)

            results.append(Evidence(
                source_type="pubmed",
                title=title,
                abstract=abstract[:1000] if abstract else None,
                pmid=pmid,
                authors=authors,
                year=year,
                impact_factor=if_score,
                citation_count=0,
                author_score=0.5,
                credibility_score=cred,
            ))
        except Exception as e:
            log.warning(f"[Agent2] Error parsing PubMed article: {e}")
            continue

    log.info(f"[Agent2] PubMed: {len(results)} articles retrieved.")
    return results


# ── ClinicalTrials.gov retrieval ──────────────────────────────────────────────

async def search_clinical_trials(query_intent: QueryIntent) -> list[Evidence]:
    """Search ClinicalTrials.gov v2 API."""
    query_terms = " ".join(
        e.preferred_name or e.text for e in query_intent.entities
    )
    url = "https://clinicaltrials.gov/api/v2/studies"
    params = {
        "query.term": query_terms,
        "pageSize": MAX_TRIAL_RESULTS,
        "fields": "NCTId,BriefTitle,BriefSummary,StatusModule,DesignModule,StartDateStruct",
    }
    results: list[Evidence] = []
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url, params=params, timeout=15)
            r.raise_for_status()
            studies = r.json().get("studies", [])

        for study in studies:
            proto = study.get("protocolSection", {})
            identity = proto.get("identificationModule", {})
            status = proto.get("statusModule", {})
            nct_id = identity.get("nctId")
            title = identity.get("briefTitle", "")
            summary = proto.get("descriptionModule", {}).get("briefSummary", "")
            start_year = int(
                status.get("startDateStruct", {}).get("date", str(CURRENT_YEAR))[:4]
            )
            cred = compute_credibility(0.0, 0, start_year, 0.3)   # trials get lower author score
            results.append(Evidence(
                source_type="clinicaltrials",
                title=title,
                abstract=summary[:500] if summary else None,
                nct_id=nct_id,
                year=start_year,
                credibility_score=cred,
            ))
    except Exception as e:
        log.error(f"[Agent2] ClinicalTrials search failed: {e}")

    log.info(f"[Agent2] ClinicalTrials: {len(results)} studies retrieved.")
    return results


# ── Guidelines DB retrieval ───────────────────────────────────────────────────

def search_guidelines_db(query_intent: QueryIntent) -> list[Evidence]:
    """Full-text search over SQLite guidelines DB."""
    if not GUIDELINES_DB.exists():
        log.warning("[Agent2] Guidelines DB not found. Run setup_guidelines_db.py first.")
        return []

    query_str = " OR ".join(
        e.preferred_name or e.text for e in query_intent.entities
    )
    results: list[Evidence] = []
    try:
        conn = sqlite3.connect(GUIDELINES_DB)
        rows = conn.execute(
            """
            SELECT g.id, g.title, g.body, g.source, g.year, g.doi
            FROM guidelines_fts f
            JOIN guidelines g ON f.rowid = g.id
            WHERE guidelines_fts MATCH ?
            LIMIT ?
            """,
            (query_str, MAX_GUIDELINE_RESULTS),
        ).fetchall()
        conn.close()

        for row in rows:
            cred = compute_credibility(5.0, 50, row[4], 0.8)  # guidelines: high author score
            results.append(Evidence(
                source_type="guideline",
                title=row[1],
                abstract=row[2][:600],
                doi=row[5],
                year=row[4],
                impact_factor=5.0,
                citation_count=50,
                author_score=0.8,
                credibility_score=cred,
            ))
    except Exception as e:
        log.error(f"[Agent2] Guidelines search failed: {e}")

    log.info(f"[Agent2] Guidelines: {len(results)} matches retrieved.")
    return results


# ── Agent handler ─────────────────────────────────────────────────────────────

class RetrievalSpecialistAgent:
    """Agent 2 — Retrieval Specialist."""

    def __init__(self) -> None:
        self.ncbi_key = require_env("NCBI_API_KEY")

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        if message.message_type != MessageType.INTENT:
            log.warning(f"[Agent2] Unexpected message type: {message.message_type}")
            return None

        intent: QueryIntent = message.payload
        log.info(f"[Agent2] Retrieving evidence for: '{intent.raw_query[:60]}'")

        # ── Concurrent retrieval from all three sources ───────────────────────
        pubmed_task   = search_pubmed(intent, self.ncbi_key)
        trials_task   = search_clinical_trials(intent)
        # Guidelines is sync; run in executor
        loop = asyncio.get_event_loop()
        guidelines_task = loop.run_in_executor(None, search_guidelines_db, intent)

        pubmed_results, trials_results, guideline_results = await asyncio.gather(
            pubmed_task, trials_task, guidelines_task
        )

        all_evidence: list[Evidence] = pubmed_results + trials_results + list(guideline_results)

        # ── No results ────────────────────────────────────────────────────────
        if not all_evidence:
            log.info("[Agent2] REJECT — no evidence found.")
            return AgentMessage(
                sender=AgentID.RETRIEVAL,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.REJECT,
                payload=intent,
                reason=(
                    "No relevant medical evidence was found in PubMed, "
                    "ClinicalTrials.gov, or the Guidelines database for this query. "
                    "The system cannot generate an answer without evidence."
                ),
            )

        # ── Sort by credibility desc ──────────────────────────────────────────
        all_evidence.sort(key=lambda e: e.credibility_score, reverse=True)

        # ── CHALLENGE: flag low-credibility papers ────────────────────────────
        challenges: list[str] = []
        for ev in all_evidence:
            if ev.credibility_score < CHALLENGE_THRESHOLD:
                ev.is_challenged = True
                ev.challenge_reason = (
                    f"Credibility score {ev.credibility_score:.2f} below threshold "
                    f"{CHALLENGE_THRESHOLD}. Impact Factor: {ev.impact_factor:.1f}, "
                    f"Citations: {ev.citation_count}."
                )
                challenges.append(ev.title)

        evidence_set = EvidenceSet(
            query_intent=intent,
            items=all_evidence,
            total_retrieved=len(all_evidence),
        )

        if challenges:
            log.info(f"[Agent2] CHALLENGE — {len(challenges)} low-credibility papers flagged.")

        log.info(
            f"[Agent2] EVIDENCE — {len(all_evidence)} items "
            f"(top score: {all_evidence[0].credibility_score:.2f})"
        )
        return AgentMessage(
            sender=AgentID.RETRIEVAL,
            recipient=AgentID.VALIDATION,
            message_type=MessageType.EVIDENCE,
            payload=evidence_set,
            reason=f"Challenged {len(challenges)} low-credibility papers." if challenges else None,
        )
