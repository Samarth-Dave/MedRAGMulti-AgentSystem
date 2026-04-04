# Agent 2 — Retrieval Specialist

## Goal
Retrieve relevant medical evidence from PubMed, ClinicalTrials.gov, and the Guidelines database. Score each result by credibility. Flag low-credibility papers before forwarding.

## Script
`execution/agent2_retrieval_specialist.py` → class `RetrievalSpecialistAgent`

## Inputs
- `AgentMessage` with `message_type=INTENT`, `payload=QueryIntent`
- `NCBI_API_KEY` in `.env`
- `.tmp/guidelines.db` (must exist — run `setup_guidelines_db.py` first)
- `.tmp/scimagojr.csv` (optional — download from scimagojr.com for IF scores)

## Processing Steps
1. Build search queries from `QueryIntent.entities` (preferred UMLS names + MeSH)
2. **Concurrent retrieval** (asyncio.gather):
   - PubMed: ESearch + EFetch via Biopython Entrez (max 10 results)
   - ClinicalTrials.gov: `/v2/studies` API (max 5 results)
   - Guidelines DB: SQLite FTS5 full-text search (max 5 results)
3. **Score each item**: `credibility = 0.6×IF_norm + 0.2×Cite_norm + 0.1×Recency_norm + 0.1×Author_norm`
4. **Challenge**: flag papers with credibility < 0.40
5. **Sort** by credibility descending
6. **Emit** or reject

## Outputs
| Message | Recipient | When |
|---|---|---|
| `EVIDENCE` | Agent 3 | ≥1 result found (includes `challenge_reason` if papers flagged) |
| `REJECT` | Orchestrator | No results at all |

## Credibility Score Details
| Component | Weight | Normalisation cap |
|---|---|---|
| Impact Factor (SJR) | 0.60 | 50 |
| Citation count | 0.20 | 500 |
| Recency | 0.10 | 1.0 for current year, −0.05/year |
| Author score | 0.10 | 0–1 (0.5 default when unknown) |

## Edge Cases & Notes
- NCBI rate limit: 3 req/s without key, 10 req/s with key. Always include api_key.
- If Scimago CSV is missing, IF defaults to 0 — recency and author components still score papers.
- Clinical trials score lower (no IF, lower author score) but are still valuable for Grade B.
- Abstract text is capped at 1000 chars to stay within downstream processing limits.
- `citation_count` is not available from Entrez alone. Integrating Semantic Scholar API is a future improvement (see execution/README.md for pattern).
