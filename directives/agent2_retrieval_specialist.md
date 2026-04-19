# Agent 2 — Retrieval Specialist Directive (v2.0)

## Purpose

Agent 2 retrieves multi-document evidence for each sub-query produced by Agent 1, applies HyDE query expansion with dense embeddings, BM25 sparse retrieval, Reciprocal Rank Fusion, and Semantic Scholar citation enrichment. Returns top-15 candidates to Agent 3.

## Inputs

- `QueryIntent` from Agent 1 (includes `sub_queries`, `rxnorm_synonyms`, `entities`)
- Also accepts ITERATE messages from the Iterative Controller for follow-up sub-queries

## Outputs

- **EVIDENCE** message to Agent 3 with `EvidenceSet` (top-15 candidates)
- **REJECT** to Orchestrator if no results found at all

## Tools / Scripts

- `execution/agent2_retrieval_specialist.py`
- Biopython Entrez: PubMed search (requires `NCBI_API_KEY`)
- ClinicalTrials.gov v2 API (free)
- SQLite guidelines DB (built by `setup_guidelines_db.py`)
- Groq API: HyDE abstract generation (requires `GROQ_API_KEY`)
- `sentence-transformers`: BioLORD-2023-C or all-MiniLM-L6-v2 embeddings (local)
- `rank-bm25`: BM25 sparse retrieval
- `semanticscholar`: Semantic Scholar citation enrichment (no key required for free tier)

## v2 Processing Flow

1. **Multi-source retrieval**: For each sub-query → PubMed (15 results each) + ClinicalTrials.gov (10) + Guidelines SQLite (5)
2. **HyDE generation**: Call Groq to produce 3 hypothetical PubMed abstracts per sub-query → embed via BioLORD
3. **Dense retrieval channel**: Cosine similarity between mean HyDE embedding and each retrieved abstract
4. **BM25 sparse channel**: Keyword match of query tokens vs all abstract texts
5. **Reciprocal Rank Fusion**: Merge dense + BM25 + credibility score ranked lists via RRF (k=60)
6. **Top-15 selection**: Take top-15 by RRF score
7. **Citation enrichment**: Call Semantic Scholar batch API for real citation counts for all PubMed IDs
8. **Credibility recompute**: Update credibility scores with real citation counts
9. **Challenge flagging**: Mark any item with credibility < 0.40 as challenged

## Evidence Fields (v2)

| Field | Description |
|---|---|
| `rrf_score` | Reciprocal Rank Fusion score (NEW v2) |
| `cross_encoder_score` | Set by Agent 3 after re-ranking |
| `sub_query_source` | Which sub-query generated this document (NEW v2) |
| `semantic_scholar_id` | Set when citation count enriched (NEW v2) |
| `citation_count` | Real count from Semantic Scholar (was 0 in v1) |

## EvidenceSet Fields (v2)

| Field | Description |
|---|---|
| `hyde_abstracts_used` | How many HyDE abstracts generated (NEW v2) |
| `rrf_applied` | True when RRF fusion was applied (NEW v2) |

## Edge Cases

- HyDE Groq call fails: fall back to credibility score only for dense ranking
- sentence-transformers not installed: fall back to credibility sort (BM25 still active if rank_bm25 installed)
- Semantic Scholar batch fails: citation_count keeps 0 approximation (warning logged)
- No results across all sources: REJECT message to Orchestrator
- ITERATE message from controller: process `sub_queries` from QueryIntent directly

## Research Basis

- HyDE (Gao et al., arXiv:2212.10496): Precise Zero-Shot Dense Retrieval without Relevance Labels
- MedRAG/MIRAGE (Xiong et al., ACL 2024): Multi-corpus fusion proves +18% accuracy
- Reciprocal Rank Fusion (Cormack et al., SIGIR 2009): k=60 constant
