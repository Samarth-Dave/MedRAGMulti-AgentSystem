"""
agent2_retrieval_specialist.py — Retrieval Specialist Agent (Agent 2) — MedRAG v2.0

Responsibilities:
  1. Receive QueryIntent from Agent 1 (incl. sub_queries, rxnorm_synonyms)
  2. For each sub-query, run HyDE (generate 3 hypothetical abstracts via Groq)
  3. Embed HyDE abstracts + query via BioLORD/MiniLM sentence-transformers
  4. Run dense retrieval (FAISS cosine) + BM25 sparse channel in parallel
  5. Merge all ranked lists via Reciprocal Rank Fusion (RRF) → top-15 candidates
  6. Enrich top-15 with real citation counts from Semantic Scholar
  7. Emit EVIDENCE (EvidenceSet, 15 items) to Agent 3

v2 changes vs v1:
  - Single-doc retrieval → multi-doc (top-15 across sub-queries)
  - Verbatim query → HyDE hypothetical abstracts + BM25 dual channel
  - Citation count=0 approximation → real Semantic Scholar API counts
  - Simple credibility sort → RRF fusion rank

Reads from .env:
  NCBI_API_KEY
  GROQ_API_KEY
  GROQ_MODEL  (default: llama-3.1-8b-instant)
  SEMANTIC_SCHOLAR_API_KEY  (optional — free tier works without key)
"""

from __future__ import annotations

import asyncio
import csv
import json
import logging
import os
import re
import sqlite3
import math
from pathlib import Path
from typing import Optional

import httpx
import numpy as np
from Bio import Entrez

from execution.utils import require_env, TMP_DIR
from execution.models import (
    AgentID, AgentMessage, MessageType,
    Evidence, EvidenceSet, QueryIntent,
)
from execution.llm_router import get_pool

log = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

MAX_PUBMED_RESULTS        = 15   # v2: raised from 10
MAX_TRIAL_RESULTS         = 10   # v2: raised from 5
MAX_GUIDELINE_RESULTS     = 5
RRF_CANDIDATES            = 15   # top N after RRF fusion
CHALLENGE_THRESHOLD       = 0.40
CURRENT_YEAR              = 2026
HYDE_ABSTRACTS_PER_QUERY  = 2    # hypothetical docs to generate per sub-query

SCIMAGO_CSV   = TMP_DIR / "scimagojr.csv"
GUIDELINES_DB = TMP_DIR / "guidelines.db"

# ── Lazy-loaded heavy objects ─────────────────────────────────────────────────

import threading
_embedding_model = None
_model_load_failed = False          # sentinel: stop retrying if loading is broken
_model_lock = threading.Lock()      # guard against concurrent load in thread pools
_cross_encoder = None  # loaded by Agent 3; not needed here but kept for reference

# Models to try in priority order
_EMBEDDING_MODELS = [
    "FremyCompany/BioLORD-2023-C",  # best for biomedical
    "sentence-transformers/all-MiniLM-L6-v2",  # lightweight fallback
]

def _get_embedding_model():
    """
    Load a sentence embedding model. Thread-safe, cached at module level.

    Windows-specific fix: newer sentence_transformers tries to fetch
    processor_config.json for every model. On Windows, this causes
    WinError 10054 (connection reset) which then corrupts the internal
    httpx sync client state → RuntimeError: 'Cannot send a request,
    as the client has been closed'.

    Fix: detect that error on the first model, skip to next without
    re-entering the broken httpx state. If ALL models fail, set
    _model_load_failed=True so we never retry and degrade to BM25.
    """
    global _embedding_model, _model_load_failed
    if _embedding_model is not None:
        return _embedding_model
    if _model_load_failed:
        return None

    with _model_lock:
        # Double-checked locking: another thread may have loaded it
        if _embedding_model is not None:
            return _embedding_model
        if _model_load_failed:
            return None

        import os
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            log.warning("[Agent2] sentence-transformers not installed. Dense retrieval disabled.")
            _model_load_failed = True
            return None

        for model_name in _EMBEDDING_MODELS:
            try:
                _embedding_model = SentenceTransformer(model_name)
                log.debug(f"[Agent2] Loaded embedding model: {model_name}")
                return _embedding_model
            except RuntimeError as e:
                err_str = str(e)
                if "client has been closed" in err_str or "Cannot send a request" in err_str:
                    # httpx sync client is now in a broken state — further network
                    # calls will fail identically. Stop trying; degrade gracefully.
                    log.warning(
                        f"[Agent2] httpx client conflict while loading '{model_name}'. "
                        "This happens when sentence-transformers fetches processor_config.json "
                        "inside an asyncio event loop on Windows. "
                        "Run the system once standalone (python -m execution.preload_models) "
                        "to cache models, then retry. Falling back to BM25+credibility."
                    )
                    _model_load_failed = True
                    return None
                log.warning(f"[Agent2] Failed to load '{model_name}': {e}")
            except Exception as e:
                log.warning(f"[Agent2] Failed to load '{model_name}': {e}")

        log.warning(
            "[Agent2] All embedding models failed. "
            "Dense retrieval disabled. BM25 + credibility fallback active."
        )
        _model_load_failed = True
        return None


def preload_embedding_model() -> bool:
    """
    Public sync function: call this BEFORE asyncio.run() in orchestrator.main()
    to avoid the Windows httpx/asyncio conflict.

    Returns True if a model was loaded successfully, False otherwise.
    """
    global _model_load_failed
    if _embedding_model is not None:
        return True
    _model_load_failed = False  # reset sentinel only if model is not loaded yet
    model = _get_embedding_model()
    return model is not None


# ── HyDE — Hypothetical Document Embeddings (v2 NEW) ─────────────────────────

_HYDE_SYSTEM = """You are a biomedical literature expert.
Generate a realistic PubMed abstract (150-200 words) that would be the ideal answer
to the following clinical question. Write only the abstract text. No title, no authors."""

async def generate_hyde_abstracts(sub_query: str) -> list[str]:
    """
    Generate HyDE abstracts sequentially with a short delay between calls
    to avoid rate-limit bursts.
    """
    pool = get_pool()
    abstracts: list[str] = []
    for i in range(HYDE_ABSTRACTS_PER_QUERY):
        try:
            if i > 0:
                await asyncio.sleep(0.4)
            response = await pool.complete(
                messages=[
                    {"role": "system", "content": _HYDE_SYSTEM},
                    {"role": "user",   "content": sub_query},
                ],
                agent_idx=1,
                temperature=0.7,
                max_tokens=300,
            )
            text = response.choices[0].message.content.strip()
            if text:
                abstracts.append(text)
        except Exception as e:
            log.debug(f"[Agent2] HyDE generation error (attempt {i + 1}): {e}")
    log.debug(f"[Agent2] Generated {len(abstracts)} HyDE abstracts for: '{sub_query[:50]}'")
    return abstracts


def embed_texts(texts: list[str]) -> Optional[np.ndarray]:
    """Embed a list of texts using BioLORD/MiniLM. Returns (N, dim) float32 array."""
    model = _get_embedding_model()
    if model is None or not texts:
        return None
    try:
        return model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    except Exception as e:
        log.warning(f"[Agent2] Embedding failed: {e}")
        return None


def cosine_rank(query_emb: np.ndarray, doc_embs: np.ndarray) -> list[float]:
    """Return cosine similarity scores between query embedding and each doc embedding."""
    if query_emb is None or doc_embs is None:
        return []
    # query_emb: (dim,), doc_embs: (N, dim)
    scores = doc_embs @ query_emb  # since normalized, dot = cosine
    return scores.tolist()


# ── BM25 sparse retrieval (v2 NEW) ────────────────────────────────────────────

def bm25_rank(query_tokens: list[str], corpus_texts: list[str]) -> list[float]:
    """
    BM25 ranking of corpus_texts against query_tokens.
    Returns a list of scores (same length as corpus_texts).
    """
    try:
        from rank_bm25 import BM25Okapi
        tokenized = [t.lower().split() for t in corpus_texts]
        bm25 = BM25Okapi(tokenized)
        return bm25.get_scores(query_tokens).tolist()
    except ImportError:
        log.warning("[Agent2] rank-bm25 not installed. BM25 channel disabled.")
        return [0.0] * len(corpus_texts)
    except Exception as e:
        log.warning(f"[Agent2] BM25 ranking failed: {e}")
        return [0.0] * len(corpus_texts)


# ── Reciprocal Rank Fusion (v2 NEW) ──────────────────────────────────────────

def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[int, float]]],
    k: int = 60,
) -> list[tuple[int, float]]:
    """
    Merge multiple ranked lists via Reciprocal Rank Fusion.
    ranked_lists: list of [(doc_index, score), ...] already sorted by score desc.
    Returns a fused list of (doc_index, rrf_score) sorted by rrf_score desc.
    k: RRF constant (default 60 as per Cormack et al. 2009).
    """
    rrf_scores: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank, (doc_idx, _) in enumerate(ranked, start=1):
            rrf_scores[doc_idx] = rrf_scores.get(doc_idx, 0.0) + 1.0 / (k + rank)
    return sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)


# ── Semantic Scholar citation enrichment (v2 NEW) ─────────────────────────────

async def get_semantic_scholar_citations(pmids: list[str]) -> dict[str, int]:
    """
    Fetch real citation counts from Semantic Scholar API.
    Returns {pmid: citation_count}.
    F4: Retries up to 3 times on 429/5xx with exponential back-off.
    Falls back to empty dict if all attempts fail.
    """
    if not pmids:
        return {}
    api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "")
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key

    results: dict[str, int] = {}
    url     = "https://api.semanticscholar.org/graph/v1/paper/batch"
    payload = {"ids": [f"PMID:{p}" for p in pmids]}
    params  = {"fields": "citationCount,externalIds"}

    for attempt in range(1, 4):  # F4: up to 3 attempts
        async with httpx.AsyncClient() as client:
            try:
                r = await client.post(url, json=payload, params=params,
                                      headers=headers, timeout=15)
                if r.status_code == 429:
                    wait = 2 ** attempt  # 2s, 4s, 8s
                    log.warning(
                        f"[Agent2] Semantic Scholar 429 rate-limit (attempt {attempt}/3). "
                        f"Retrying in {wait}s..."
                    )
                    await asyncio.sleep(wait)
                    continue
                r.raise_for_status()
                data = r.json()
                for item in data:
                    if item is None:
                        continue
                    ext_ids = item.get("externalIds", {}) or {}
                    pmid    = str(ext_ids.get("PubMed", ""))
                    count   = item.get("citationCount", 0) or 0
                    if pmid:
                        results[pmid] = count
                break  # success — exit retry loop
            except Exception as e:
                log.warning(f"[Agent2] Semantic Scholar API failed (attempt {attempt}/3): {e}")
                if attempt < 3:
                    await asyncio.sleep(2 * attempt)
    return results


# ── Impact Factor lookup ──────────────────────────────────────────────────────

def _load_scimago_if() -> dict[str, float]:
    if not SCIMAGO_CSV.exists():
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
    log.debug(f"[Agent2] Loaded {len(result)} journal IF entries from Scimago.")
    return result

_IF_CACHE: dict[str, float] | None = None

def get_if(journal: str) -> float:
    global _IF_CACHE
    if _IF_CACHE is None:
        _IF_CACHE = _load_scimago_if()
    return _IF_CACHE.get(journal.lower().strip(), 0.0)


# ── Normalisation helper ──────────────────────────────────────────────────────

def _norm(value: float, max_val: float) -> float:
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
    """
    if_norm      = _norm(impact_factor, 50)
    cite_norm    = _norm(citation_count, 500)
    recency_norm = max(0.0, 1.0 - 0.05 * (CURRENT_YEAR - (year or CURRENT_YEAR)))
    author_norm  = min(max(author_score, 0.0), 1.0)
    return round(0.6 * if_norm + 0.2 * cite_norm + 0.1 * recency_norm + 0.1 * author_norm, 4)


# ── PubMed retrieval ──────────────────────────────────────────────────────────

# ── PubMed sub-query trimmer (F5) ────────────────────────────────────────────

_QUESTION_PREFIXES = (
    "what are ", "what is ", "how does ", "how do ", "what ",
    "which ", "why ", "when ", "where ", "is there ",
    "are there ", "can ", "should ", "does ", "do ",
)

def _trim_subquery(sub_query: str, max_words: int = 10) -> str:
    """
    F5: Trim a verbose NL sub-query to a short PubMed-friendly search phrase.
    Strips leading question words, keeps the core noun phrase, max 10 words.
    Full NL questions like 'What are the American Diabetes Association guidelines
    for type 2 diabetes treatment?' result in 0 PubMed hits; key phrases work.
    """
    sq = sub_query.strip()
    # Strip trailing '?'
    sq = sq.rstrip('?').strip()
    # Remove leading question-word prefixes
    lower = sq.lower()
    for prefix in _QUESTION_PREFIXES:
        if lower.startswith(prefix):
            sq = sq[len(prefix):].strip()
            lower = sq.lower()
            break
    # Limit to max_words
    words = sq.split()
    return " ".join(words[:max_words])


async def search_pubmed(
    query_intent: QueryIntent,
    api_key: str,
    sub_query: Optional[str] = None,
) -> list[Evidence]:
    """
    Search PubMed using Biopython Entrez.
    Uses sub_query if provided (from decomposer), otherwise falls back to intent entities.
    Also considers RXNORM synonyms for enriched query terms.
    """
    # Build search terms from sub-query or entity names + synonyms
    if sub_query:
        # F5: trim NL sub-query to core key-phrase for better PubMed recall
        trimmed = _trim_subquery(sub_query)
        search_str = trimmed
        log.debug(f"[Agent2] PubMed sub-query trimmed: '{sub_query[:60]}' → '{trimmed}'")
    else:
        terms = []
        for ent in query_intent.entities:
            if ent.preferred_name:
                terms.append(f'"{ent.preferred_name}"[MeSH Terms]')
            elif ent.text:
                terms.append(f'"{ent.text}"')
            # Add up to 2 RXNORM synonyms as OR terms
            for syn in ent.rxnorm_synonyms[:2]:
                terms.append(f'"{syn}"')
        if not terms:
            terms = [f'"{query_intent.raw_query}"']
        search_str = " AND ".join(terms)

    Entrez.email   = "medqa_system@example.com"
    Entrez.api_key = api_key

    def _do_search():
        handle = Entrez.esearch(db="pubmed", term=search_str,
                                retmax=MAX_PUBMED_RESULTS, sort="relevance")
        record = Entrez.read(handle)
        handle.close()
        pmids = record.get("IdList", [])
        if not pmids:
            return []
        fetch_handle = Entrez.efetch(db="pubmed", id=",".join(pmids),
                                     rettype="abstract", retmode="xml")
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
            citation  = article["MedlineCitation"]
            art_info  = citation.get("Article", {})
            title     = str(art_info.get("ArticleTitle", ""))
            abstract_obj = art_info.get("Abstract", {})
            abstract  = " ".join(str(t) for t in abstract_obj.get("AbstractText", []))
            pmid      = str(citation["PMID"])
            pub_date  = art_info.get("Journal", {}).get("JournalIssue", {}).get("PubDate", {})
            raw_year = pub_date.get("Year") or pub_date.get("MedlineDate", str(CURRENT_YEAR))
            try:
                year = int(str(raw_year)[:4])
            except (ValueError, TypeError):
                year = CURRENT_YEAR
            journal   = str(art_info.get("Journal", {}).get("Title", ""))
            authors_list = art_info.get("AuthorList", [])
            authors   = [
                f"{a.get('LastName', '')} {a.get('ForeName', '')}".strip()
                for a in authors_list if isinstance(a, dict)
            ][:5]

            if_score = get_if(journal)
            # Citation count enriched later via Semantic Scholar
            cred = compute_credibility(if_score, 0, year, 0.5)

            results.append(Evidence(
                source_type="pubmed",
                title=title,
                abstract=abstract[:1000] if abstract else None,
                pmid=pmid,
                authors=authors,
                year=year,
                impact_factor=if_score,
                citation_count=0,   # enriched below
                author_score=0.5,
                credibility_score=cred,
                sub_query_source=sub_query or query_intent.raw_query,
            ))
        except Exception as e:
            log.warning(f"[Agent2] Error parsing PubMed article: {e}")
            continue

    log.info(f"[Agent2] PubMed ({sub_query or 'main'}): {len(results)} articles.")
    return results


# ── ClinicalTrials.gov retrieval ──────────────────────────────────────────────

async def search_clinical_trials(query_intent: QueryIntent) -> list[Evidence]:
    """Search ClinicalTrials.gov v2 API."""
    query_terms = " ".join(e.preferred_name or e.text for e in query_intent.entities)
    url = "https://clinicaltrials.gov/api/v2/studies"
    primary_params = {
        "query.term": query_terms,
        "pageSize": MAX_TRIAL_RESULTS,
        "fields": "NCTId,BriefTitle,BriefSummary,StatusModule,DesignModule,StartDateStruct",
    }
    fallback_params = {"query.term": query_terms, "pageSize": MAX_TRIAL_RESULTS}
    headers = {"User-Agent": "MedicalQA/2.0 (+retrieval)", "Accept": "application/json"}

    results: list[Evidence] = []
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url, params=primary_params, headers=headers, timeout=15)
            if r.status_code != 200:
                r = await client.get(url, params=fallback_params, headers=headers, timeout=15)
            r.raise_for_status()
            body = r.json()

        for study in body.get("studies", []):
            proto    = study.get("protocolSection", {})
            identity = proto.get("identificationModule", {})
            status   = proto.get("statusModule", {})
            nct_id   = identity.get("nctId")
            title    = identity.get("briefTitle", "")
            summary  = proto.get("descriptionModule", {}).get("briefSummary", "")
            raw_start = status.get("startDateStruct", {}).get("date", str(CURRENT_YEAR))
            try:
                start_year = int(str(raw_start)[:4])
            except (ValueError, TypeError):
                start_year = CURRENT_YEAR
            cred = compute_credibility(0.0, 0, start_year, 0.3)
            results.append(Evidence(
                source_type="clinicaltrials",
                title=title,
                abstract=summary[:500] if summary else None,
                nct_id=nct_id,
                year=start_year,
                credibility_score=cred,
                sub_query_source=query_intent.raw_query,
            ))
    except Exception as e:
        log.error(f"[Agent2] ClinicalTrials search failed: {e}")

    log.info(f"[Agent2] ClinicalTrials: {len(results)} studies.")
    return results


# ── Guidelines DB retrieval ───────────────────────────────────────────────────

def search_guidelines_db(query_intent: QueryIntent) -> list[Evidence]:
    """Full-text search over SQLite guidelines DB."""
    if not GUIDELINES_DB.exists():
        log.warning("[Agent2] Guidelines DB not found. Run setup_guidelines_db.py first.")
        return []

    query_str = " OR ".join(e.preferred_name or e.text for e in query_intent.entities)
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
            cred = compute_credibility(5.0, 50, row[4], 0.8)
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
                sub_query_source=query_intent.raw_query,
            ))
    except Exception as e:
        log.error(f"[Agent2] Guidelines search failed: {e}")

    log.info(f"[Agent2] Guidelines: {len(results)} matches.")
    return results


# ── Agent handler ─────────────────────────────────────────────────────────────

class RetrievalSpecialistAgent:
    """Agent 2 — Retrieval Specialist (v2: HyDE + BM25 + RRF + Semantic Scholar)."""

    def __init__(self) -> None:
        self.ncbi_key = require_env("NCBI_API_KEY")
        # LLM (HyDE) calls go through the shared pool (agent_idx=1)
        # No direct Groq client needed.

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        if message.message_type not in (MessageType.INTENT, MessageType.ITERATE):
            log.warning(f"[Agent2] Unexpected message type: {message.message_type}")
            return None

        intent: QueryIntent = message.payload
        log.debug(f"[Agent2] Retrieving evidence for: '{intent.raw_query[:60]}'")
        log.debug(f"[Agent2] Sub-queries: {intent.sub_queries}")

        # ── Step 1: Generate one HyDE abstract per sub-query to enrich retrieval ──
        sub_queries = intent.sub_queries or [intent.raw_query]
        pool = get_pool()

        hyde_guide_tasks = [
            pool.complete(
                messages=[
                    {"role": "system", "content": _HYDE_SYSTEM},
                    {"role": "user", "content": sq},
                ],
                agent_idx=1,
                temperature=0.5,
                max_tokens=200,
            )
            for sq in sub_queries
        ]
        hyde_guide_responses = await asyncio.gather(*hyde_guide_tasks, return_exceptions=True)

        enriched_sub_queries: list[str] = []
        all_hyde_abstracts: list[str] = []
        for sq, resp in zip(sub_queries, hyde_guide_responses):
            if isinstance(resp, Exception):
                enriched_sub_queries.append(sq)
                log.debug(f"[Agent2] HyDE guide generation failed for sub-query: {resp}")
                continue

            hyde_text = resp.choices[0].message.content.strip()
            if hyde_text:
                all_hyde_abstracts.append(hyde_text)
            key_phrase = _trim_subquery(hyde_text, max_words=6) if hyde_text else ""
            if key_phrase and key_phrase.lower() not in sq.lower():
                enriched_sq = f"{sq} {key_phrase}"
            else:
                enriched_sq = sq
            enriched_sub_queries.append(enriched_sq)
            log.debug(f"[Agent2] HyDE-enriched sub-query: '{enriched_sq[:80]}'")

        if not enriched_sub_queries:
            enriched_sub_queries = sub_queries

        # ── Step 2: Retrieve from all sources across enriched sub-queries ────

        pubmed_tasks = [search_pubmed(intent, self.ncbi_key, sq) for sq in enriched_sub_queries]
        loop = asyncio.get_event_loop()
        guidelines_task = loop.run_in_executor(None, search_guidelines_db, intent)

        all_pubmed_nested, trials_results, guideline_results = await asyncio.gather(
            asyncio.gather(*pubmed_tasks),
            search_clinical_trials(intent),
            guidelines_task,
        )
        # Flatten pubmed results across sub-queries
        pubmed_results: list[Evidence] = []
        for batch in all_pubmed_nested:
            pubmed_results.extend(batch)

        all_evidence: list[Evidence] = (
            pubmed_results + trials_results + list(guideline_results)
        )

        if not all_evidence:
            log.info("[Agent2] REJECT — no evidence found.")
            return AgentMessage(
                sender=AgentID.RETRIEVAL,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.REJECT,
                payload=intent,
                reason=(
                    "No relevant medical evidence was found in PubMed, "
                    "ClinicalTrials.gov, or the Guidelines database for this query."
                ),
            )

        # ── Step 3: Dense embeddings using HyDE guide abstracts ───────────────
        hyde_abstracts_count = len(all_hyde_abstracts)

        # Embed all evidence texts + HyDE abstracts
        evidence_texts = [
            f"{ev.title}. {ev.abstract or ''}" for ev in all_evidence
        ]
        doc_embs  = embed_texts(evidence_texts)
        hyde_embs = embed_texts(all_hyde_abstracts) if all_hyde_abstracts else None

        # ── Step 4: Score each evidence item ─────────────────────────────────
        # Dense channel: cosine sim of each doc against mean HyDE embedding
        if doc_embs is not None and hyde_embs is not None:
            mean_hyde_emb = np.mean(hyde_embs, axis=0)
            dense_scores  = cosine_rank(mean_hyde_emb, doc_embs)
        else:
            dense_scores = [ev.credibility_score for ev in all_evidence]

        # BM25 channel: tokenized sub-query terms against evidence texts
        query_tokens = " ".join(enriched_sub_queries).lower().split()
        bm25_scores  = bm25_rank(query_tokens, evidence_texts)

        # Build ranked lists for RRF
        dense_ranked = sorted(
            enumerate(dense_scores), key=lambda x: x[1], reverse=True
        )
        bm25_ranked  = sorted(
            enumerate(bm25_scores), key=lambda x: x[1], reverse=True
        )
        cred_ranked  = sorted(
            enumerate([ev.credibility_score for ev in all_evidence]),
            key=lambda x: x[1], reverse=True,
        )

        rrf_result = reciprocal_rank_fusion([dense_ranked, bm25_ranked, cred_ranked])

        # Assign RRF scores back to evidence items; keep top RRF_CANDIDATES
        for doc_idx, rrf_score in rrf_result:
            all_evidence[doc_idx].rrf_score = round(rrf_score, 6)

        # Sort by RRF score and take top N
        top_evidence = sorted(all_evidence, key=lambda e: e.rrf_score, reverse=True)
        top_evidence = top_evidence[:RRF_CANDIDATES]

        # ── Step 5: Semantic Scholar citation enrichment ───────────────────────
        pmids = [ev.pmid for ev in top_evidence if ev.pmid]
        if pmids:
            citation_map = await get_semantic_scholar_citations(pmids)
            for ev in top_evidence:
                if ev.pmid and ev.pmid in citation_map:
                    ev.citation_count = citation_map[ev.pmid]
                    # Recompute credibility with real citations
                    ev.credibility_score = compute_credibility(
                        ev.impact_factor, ev.citation_count, ev.year, ev.author_score
                    )
                    ev.semantic_scholar_id = ev.pmid  # mark as enriched

        # ── Step 6: Challenge flagging ────────────────────────────────────────
        challenges: list[str] = []
        for ev in top_evidence:
            if ev.credibility_score < CHALLENGE_THRESHOLD:
                ev.is_challenged   = True
                ev.challenge_reason = (
                    f"Credibility {ev.credibility_score:.2f} below {CHALLENGE_THRESHOLD}. "
                    f"IF={ev.impact_factor:.1f}, Citations={ev.citation_count}."
                )
                challenges.append(ev.title)

        evidence_set = EvidenceSet(
            query_intent=intent,
            items=top_evidence,
            total_retrieved=len(all_evidence),
            hyde_abstracts_used=hyde_abstracts_count,
            rrf_applied=True,
        )

        log.info(
            f"[Agent2] EVIDENCE — {len(top_evidence)} items after RRF "
            f"(from {len(all_evidence)} total, {hyde_abstracts_count} HyDE abstracts). "
            f"Best RRF score: {top_evidence[0].rrf_score:.4f}"
        )
        return AgentMessage(
            sender=AgentID.RETRIEVAL,
            recipient=AgentID.VALIDATION,
            message_type=MessageType.EVIDENCE,
            payload=evidence_set,
            reason=f"Challenged {len(challenges)} low-credibility papers." if challenges else None,
            iteration=message.iteration,
        )
