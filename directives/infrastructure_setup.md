# Infrastructure Setup

## Goal
Set up all databases, external API credentials, and spaCy NLP models required before running any Medical QA agent.

## Prerequisites
- Python 3.11+ installed
- Neo4j Community Edition installed and running locally
- API keys obtained (see below)

## Inputs
- `.env` file populated (copied from `.env.example`)
- Neo4j running at `bolt://localhost:7687`

## Steps

### 1. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 2. Install spaCy biomedical models
```bash
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_core_sci_lg-0.5.4.tar.gz
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and fill in:

| Variable | Where to get it |
|---|---|
| `UMLS_API_KEY` | [NLM UTS Portal](https://uts.nlm.nih.gov/uts/signup-login) — free account |
| `NCBI_API_KEY` | [NCBI Account](https://www.ncbi.nlm.nih.gov/account/) — free, increases rate limit |
| `NEO4J_URI` | Default: `bolt://localhost:7687` |
| `NEO4J_USER` | Default: `neo4j` |
| `NEO4J_PASSWORD` | Set on first Neo4j launch |
| `GROQ_API_KEY` | [Groq Cloud](https://console.groq.com/keys) |

### 4. Start Neo4j
```bash
# On Windows (Neo4j installed as service):
neo4j.bat start
# Or use Neo4j Desktop GUI
```

### 5. Verify all APIs are reachable
```bash
python execution/verify_apis.py
```
All checks must pass before proceeding. Fix any failures in `.env` first.

### 6. Create Neo4j schema and seed graph
```bash
python execution/setup_neo4j.py
```
Idempotent — safe to re-run. Adds schema constraints and seeds Drug/Condition/Symptom nodes.

### 7. Create and seed guidelines database
```bash
python execution/setup_guidelines_db.py
```
Creates `.tmp/guidelines.db` with FTS5 full-text search. Seeds 5 clinical guidelines.

## Outputs
- `.tmp/guidelines.db` — SQLite guidelines database (ready for Agent 2 & 3)
- Neo4j graph at `bolt://localhost:7687` with medical knowledge schema

## Edge Cases & Notes
- **Neo4j version**: Use Neo4j 5.x. Cypher syntax for constraints changed between v4 and v5 (`IF NOT EXISTS` clause required).
- **UMLS API rate limit**: ~20 requests/second. If scraping large volumes, add `asyncio.sleep(0.05)` between calls.
- **NCBI rate limit**: Without API key: 3 req/s. With key: 10 req/s. Always include `email` param in Entrez calls.
- **spaCy model size**: `en_core_sci_lg` is ~750MB. Download once and it caches locally.
- **Scimago JR CSV**: Download from https://www.scimagojr.com/journalrank.php and place at `.tmp/scimagojr.csv`. Used by Agent 2 for impact factor lookup.
