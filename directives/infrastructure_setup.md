# Infrastructure Setup Directive (v2.0)

## Purpose

Set up all infrastructure required for MedRAG v2: Neo4j 4-tier KG, SQLite guidelines DB, Python environment, and API key verification.

## Prerequisites

- Python 3.11+ in conda env `nlp_env311`
- Neo4j 5.x running locally (default: bolt://localhost:7687)
- `.env` file configured from `.env.example`

## Setup Steps

### 1. Install Python dependencies

```powershell
conda activate nlp_env311
pip install -r requirements.txt
```

New v2 packages installed:
- `rank-bm25` — BM25 sparse retrieval
- `sentence-transformers` — Cross-encoder (MiniLM) + BioLORD dense embeddings
- `faiss-cpu` — FAISS index for dense vector search
- `semanticscholar` — Real citation counts via Semantic Scholar API
- `ragas` — RAG evaluation metrics (faithfulness, relevancy, precision)

### 2. Install spaCy biomedical models

```powershell
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_core_sci_lg-0.5.4.tar.gz
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz
```

### 3. Configure .env

```powershell
copy .env.example .env
```

Required keys:
- `UMLS_API_KEY` — from https://uts.nlm.nih.gov/uts/login
- `NCBI_API_KEY` — from https://www.ncbi.nlm.nih.gov/account/
- `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD` — local Neo4j instance
- `GROQ_API_KEY` — from https://console.groq.com/
- `GROQ_MODEL` — e.g. `llama-3.1-8b-instant`

Optional:
- `SEMANTIC_SCHOLAR_API_KEY` — free tier works without key; key gives higher rate limits
- `GOOGLE_SHEET_ID` — for downstream deliverable workflows

### 4. Set up Neo4j (v2: 4-tier hierarchy)

```powershell
python -m execution.setup_neo4j
```

This now seeds:
- 15 drugs with RXNORM CUIs and mechanisms
- 10 diseases with SNOMED/ICD-10 codes
- 5 syndromes
- Drug→Pathway→Disease chain nodes
- 6 contraindication edge rules

### 5. Set up guidelines DB

```powershell
python -m execution.setup_guidelines_db
```

### 6. Verify APIs

```powershell
python -m execution.preflight
python -m execution.verify_apis
```

### 7. First-run model downloads (automatic)

On first query, the following models download once and cache locally:
- `FremyCompany/BioLORD-2023-C` (~400MB) via sentence-transformers
- `cross-encoder/ms-marco-MiniLM-L-6-v2` (~70MB) via sentence-transformers

## Architecture Note

The v2 system runs the full query through a 6-layer pipeline:

```
Layer 1: Intent & Decomposition    → Agent 1 (sub-queries, RXNORM synonyms)
Layer 2: HyDE Query Expansion      → Agent 2 (hypothetical abstracts)
Layer 3: Multi-corpus Fusion       → Agent 2 (PubMed + ClinicalTrials + SQLite + RRF)
Layer 4: Cross-Encoder + KG        → Agent 3 (MiniLM rerank, BFS multi-hop)
Layer 5: Synthesis + SELF-RAG      → Agent 4 (critique loop, confidence)
Layer 6: Iterative Loop Controller → iterative_controller.py (i-MedRAG, max 3 iterations)
```

## Edge Cases & Known Limitations

- `faiss-cpu` not installed: gracefully falls back to credibility sort (no FAISS required for current implementation, FAISS reserved for future local corpus indexing)
- `scikit-learn` (sklearn) required for contradiction detector: included via `ragas` or install directly
- UMLS to ICD-10 mapping is still a curated subset in Agent 3; full mapping requires UMLS MRREL bulk import
- Impact factor lookup still uses optional `scimagojr.csv` (place in `.tmp/scimagojr.csv`)
