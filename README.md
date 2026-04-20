# MedRAG v2.0 — Clinically Reliable Medical QA Multi-Agent System

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Neo4j](https://img.shields.io/badge/graph-Neo4j-008CC1?logo=neo4j&logoColor=white)
![SQLite](https://img.shields.io/badge/storage-SQLite-003B57?logo=sqlite&logoColor=white)
![Research](https://img.shields.io/badge/Papers-12%20peer--reviewed-teal)

A research-backed medical question answering pipeline upgraded from a flat 4-agent system to a 6-layer, iterative architecture grounded in 12 peer-reviewed papers. Moves from single-document, C-grade retrieval to multi-document, A/B-grade clinically reliable QA.

## Patch Update (2026-04-20) - Stability And Reliability Fix Pack

The repository now includes a post-v2 patch pack that resolved 12 architecture flaws identified during live runs.

| Fix ID | Area | What was fixed |
|---|---|---|
| F1 | Agent 1 ambiguity | Removed broken multi-entity escalation rule that falsely escalated valid expert queries |
| F2 | Agent 1 pipeline order | Ambiguity check moved after sub-query decomposition so decomposition is not bypassed |
| F3 | Agent 2 HyDE | HyDE burst behavior throttled to avoid rate-limit spikes |
| F4 | Model preloading | Preload guards added so embedding/cross-encoder preloads do not re-trigger unnecessary resets |
| F5 | Logging noise | Suppressed noisy third-party logs/warnings (transformers, HF Hub, httpx chatter) |
| F6 | Medical domain gate | Domain check now trusts spaCy medical labels even when UMLS resolution is unavailable |
| F7 | Iterative queue isolation | Message bus reset added between iterative runs to prevent stale queue bleed-over |
| F8 | HyDE retrieval timing | HyDE is now used before PubMed retrieval to enrich search terms (recall-first) |
| F9 | LLM retry behavior | Sleep retained only for confirmed 429 rotation; non-rate-limit errors surface immediately |
| F10 | User JSON output | Internal pipeline fields moved behind debug-only `_debug` block |
| F11 | Log levels | Internal pipeline chatter moved to DEBUG, while key lifecycle events remain INFO |
| F12 | PubMed year parsing | Robust parsing added for MedlineDate formats (e.g., `2023 Jan-Feb`) |

Detailed engineering log: `agent-output/medrag-architecture-fixes-applied.md`

## What Changed in v2.0

| Component | v1 | v2 |
|---|---|---|
| Retrieval | Top-1 document, verbatim query | HyDE + BM25 + RRF → Top-15 candidates |
| Citations | Approximated (count=0) | Real Semantic Scholar citation counts |
| Query handling | Single query | Sub-query decomposition via Groq CoT |
| RXNORM synonyms | None | NCBI RxNav API synonym expansion |
| Validation | Single-doc grade | Cross-encoder re-ranking + cluster grade |
| KG reasoning | Single-hop MedlinePlus check | BFS multi-hop traversal (3 hops) |
| Contradictions | Not detected | TF-IDF polarity contradiction detector |
| Synthesis critique | None | SELF-RAG critic loop (2 rounds) |
| Pipeline | Linear, one-shot | i-MedRAG iterative loop (max 3 iterations) |
| Neo4j schema | Basic Drug+Condition | 4-tier: Symptom→Syndrome→Disease→Treatment + Pathways |

## Architecture — 6-Layer Pipeline

```mermaid
graph TD
    O[Orchestrator] --> A1[Agent 1: Query Analyzer]
    A1 -->|sub_queries + RXNORM synonyms| A2[Agent 2: Retrieval Specialist]

    A2 -->|HyDE guide abstract| H[BioLORD Dense Embeddings]
    A2 -->|query tokens| B[BM25 Sparse Channel]
    H & B -->|RRF Fusion| A2
    A2 -->|top-15 candidates + real citations| A3[Agent 3: Validation Specialist]

    A3 -->|MiniLM cross-encoder| XE[Re-rank → top-8]
    A3 -->|BFS 3-hop| KG[Neo4j 4-tier KG]
    A3 -->|TF-IDF| CD[Contradiction Detector]
    XE & KG & CD --> A3
    A3 -->|cluster grade + kg_paths| A4[Agent 4: Synthesis Agent]

    A4 -->|format| LLM[Groq LLM temperature=0]
    A4 -->|SELF-RAG critique| SR[IsRel / IsSup / IsUse]
    SR --> A4
    A4 -->|needs_iteration flag| IC[Iterative Controller]

    IC -->|if confidence < 0.75| FQ[Follow-up Sub-questions]
    FQ -->|re-run Agents 2→4| IC
    IC -->|final answer| O

    A1 -->|REJECT or ESCALATE| O
    A2 -->|REJECT| O
    A3 -->|REJECT| O
    A4 -->|ESCALATE| O
```

## Request Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Orch as Orchestrator
    participant IterCtrl as IterativeController
    participant A1 as Agent1
    participant A2 as Agent2
    participant A3 as Agent3
    participant A4 as Agent4

    User->>Orch: query
    Orch->>A1: QUERY
    A1-->>Orch: REJECT or ESCALATE (if needed)
    A1->>A2: INTENT (sub_queries, rxnorm_synonyms)
    Note over A2: HyDE + BM25 + RRF → 15 docs
    A2->>A3: EVIDENCE (15 candidates)
    Note over A3: Cross-encoder rerank → 8 docs
    Note over A3: BFS multi-hop KG + contradiction check
    A3->>A4: VALIDATION (cluster grade, kg_paths)
    Note over A4: SELF-RAG critique (2 rounds)
    A4->>IterCtrl: ANSWER + needs_iteration flag
    alt needs_iteration = True AND iterations < 3
        IterCtrl->>A2: ITERATE (follow-up sub-questions)
        A2->>A3: EVIDENCE (new docs)
        A3->>A4: VALIDATION
        A4->>IterCtrl: ANSWER (merged)
    end
    IterCtrl->>Orch: FINAL ANSWER
    Orch-->>User: JSON result
```

## Project Structure

```text
NLP_PROJECT/
├── directives/                     # SOPs for each agent and infrastructure
│   ├── agent1_query_analyzer.md
│   ├── agent2_retrieval_specialist.md
│   ├── agent3_validation_specialist.md
│   ├── agent4_synthesis_agent.md
│   ├── infrastructure_setup.md
│   └── README.md
├── execution/                      # Deterministic runtime scripts
│   ├── orchestrator.py             # Top-level runner (v2: wires iterative controller)
│   ├── message_bus.py              # Async inter-agent routing
│   ├── iterative_controller.py     # NEW v2: i-MedRAG loop controller
│   ├── agent1_query_analyzer.py    # v2: +RXNORM synonyms, +sub-query decomposition
│   ├── agent2_retrieval_specialist.py  # v2: +HyDE, +BM25, +RRF, +Semantic Scholar
│   ├── agent3_validation_specialist.py # v2: +cross-encoder, +BFS KG, +contradiction
│   ├── agent4_synthesis_agent.py   # v2: +SELF-RAG critic loop
│   ├── llm_router.py               # NEW v2: multi-provider LLM pool + 429-aware rotation
│   ├── models.py                   # v2: extended data models
│   ├── setup_neo4j.py              # v2: 4-tier KG hierarchy rebuild
│   ├── setup_guidelines_db.py
│   ├── evaluate.py                 # v2: +RAGAS metrics, +grade distribution
│   ├── preload_models.py           # NEW v2: one-time embedding/cross-encoder cache warm-up
│   ├── verify_apis.py
│   ├── preflight.py
│   ├── utils.py
│   └── README.md
├── tests/                          # Unit + integration tests
├── agent-output/                   # Agent-generated plans and analysis artifacts
├── readme-composer-skill/          # README composition skill package
├── skill-creator/                  # Skill creation, eval, and packaging toolkit
├── Agents.md                       # 3-layer operating architecture for this repo
├── idea.md                         # Architecture blueprint and execution roadmap
├── .env.example
├── requirements.txt                # v2: +rank-bm25, sentence-transformers, faiss-cpu, ragas
└── pyproject.toml
```

## Agent Responsibilities

### Agent 1 — Query Analyzer
- Biomedical NER via spaCy/sciSpaCy (`en_ner_bc5cdr_md`)
- UMLS CUI resolution via REST API
- **v2**: RXNORM synonym expansion via free NCBI RxNav API
- **v2**: Multi-intent classification (clinical / drug / safety / diagnostic)
- **v2**: Groq CoT sub-query decomposition → 1–4 atomic sub-questions
- **patch**: ambiguity escalation now runs after decomposition; multi-entity queries are no longer auto-escalated
- **patch**: medical-domain detection accepts spaCy medical entities even when UMLS lookups timeout

### Agent 2 — Retrieval Specialist
- Pulls evidence from PubMed, ClinicalTrials.gov, SQLite guidelines
- **patch**: HyDE guide abstract is generated before retrieval to enrich PubMed sub-queries
- **patch**: HyDE generation path throttled (sequential gap + reduced burst pressure)
- **v2**: BioLORD-2023-C dense embeddings + BM25 sparse channel in parallel
- **v2**: Reciprocal Rank Fusion (k=60) merges all ranked lists
- **v2**: Semantic Scholar batch API for real citation counts
- Returns **top-15 candidates** (v1: top-1)
- **patch**: PubMed year parsing now supports `MedlineDate` strings safely

### Agent 3 — Validation Specialist (NO LLM)
- **v2**: Cross-encoder re-ranking with `ms-marco-MiniLM-L-6-v2` → keeps top-8
- **v2**: BFS multi-hop Neo4j traversal (3 hops): Drug→Pathway→Disease chains
- **v2**: TF-IDF contradiction detector across accepted documents
- **v2**: Cluster-level GRADE aggregation (weighted average over top-5)
- MedlinePlus API cross-check (v1 retained)
- Per-document GRADE (A/B/C/D) assignment (v1 logic retained)
- **patch**: preload guard avoids unnecessary cross-encoder preload resets

### Agent 4 — Synthesis Agent
- Consensus and contradiction safety gates (v1 retained)
- LLM constrained formatting (temperature=0) (v1 retained)
- **v2**: SELF-RAG critic loop (2 rounds): scores each sentence for IsRel/IsSup/IsUse
- **v2**: Blended confidence: 70% grade-based + 30% avg SELF-RAG IsSup score
- **v2**: `needs_iteration` flag for iterative controller

### Iterative Controller (NEW v2)
- i-MedRAG loop: if `confidence < 0.75` or `cluster_grade ∈ {C, D}`
- Generates 2–3 follow-up sub-questions via Groq targeting evidence gaps
- Re-runs Agents 2→4 for follow-up questions only
- Merges evidence and citations across iterations
- Max 3 iterations; tracks `iteration_depth` internally (visible in DEBUG output metadata)
- **patch**: resets MessageBus queue/history before each follow-up run to prevent stale-message bleed

## Setup Guide

### 1. Install dependencies

```powershell
conda activate nlp_env311
pip install -r requirements.txt
```

Install biomedical spaCy models:

```powershell
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_core_sci_lg-0.5.4.tar.gz
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz
```

> **Note**: On first query, `sentence-transformers` will auto-download:
> - `BioLORD-2023-C` (~400MB) for dense embeddings
> - `cross-encoder/ms-marco-MiniLM-L-6-v2` (~70MB) for re-ranking
> Both are cached locally after first use.

### 2. Configure environment

```powershell
copy .env.example .env
```

Required values in `.env`:

| Variable | Description |
|---|---|
| `UMLS_API_KEY` | From https://uts.nlm.nih.gov |
| `NCBI_API_KEY` | From https://www.ncbi.nlm.nih.gov/account/ |
| `NEO4J_URI` | e.g. `bolt://localhost:7687` |
| `NEO4J_USER` | e.g. `neo4j` |
| `NEO4J_PASSWORD` | Your Neo4j password |
| `GROQ_API_KEY` | From https://console.groq.com/ |
| `GROQ_MODEL` | e.g. `llama-3.1-8b-instant` |

Optional:

| Variable | Description |
|---|---|
| `SEMANTIC_SCHOLAR_API_KEY` | Free tier works without; key increases rate limits |
| `GROQ_API_KEY_1 ... GROQ_API_KEY_9` | Additional Groq keys used for 429-aware slot rotation |
| `GEMINI_API_KEY` | Optional Gemini fallback/provider in `execution/llm_router.py` |
| `GEMINI_MODEL` | Optional Gemini model name (default `gemini-1.5-flash`) |
| `GOOGLE_SHEET_ID` | For downstream deliverable uploads |

### 3. Start Neo4j and seed data

```powershell
# Seed 4-tier KG (Symptom→Syndrome→Disease→Treatment + Drug→Pathway chains)
python -m execution.setup_neo4j

# Seed guidelines SQLite DB
python -m execution.setup_guidelines_db
```

### 4. Verify external APIs

```powershell
python -m execution.preflight
python -m execution.verify_apis
```

### 5. (Recommended) Preload local models once

```powershell
python -m execution.preload_models
```

This pre-downloads embedding and cross-encoder models into local cache and helps avoid first-run model load issues on Windows.

## Run The System

Run one query through all agents (with i-MedRAG iterative loop):

```powershell
python -m execution.orchestrator --query "What are first-line treatments for type 2 diabetes?"
```

Disable iterative loop (direct pipeline only, faster):

```powershell
python -m execution.orchestrator --query "..." --no-iterate
```

Optional flags:
- `--timeout 180` (default 180s for iterative mode)
- `--log-level DEBUG`

### Example Output (v2)

```json
{
  "status": "answered",
  "query": "What are first-line treatments for type 2 diabetes?",
  "answer": "...",
  "confidence_score": 0.847,
  "evidence_grades": ["A", "A", "B", "B", "C"],
  "citations": [...],
  "disclaimer": "⚠️ This information is for educational purposes only..."
}
```

### Example Output (DEBUG mode)

When `--log-level DEBUG` is used, internal metadata is included under `_debug`.

```json
{
  "status": "answered",
  "query": "What are first-line treatments for type 2 diabetes?",
  "answer": "...",
  "confidence_score": 0.847,
  "evidence_grades": ["A", "A", "B", "B", "C"],
  "citations": [...],
  "disclaimer": "⚠️ This information is for educational purposes only...",
  "_debug": {
    "iteration_depth": 1,
    "kg_paths": [
      "Metformin→TREATS→Type 2 Diabetes Mellitus",
      "Metformin→ACTIVATES_PATHWAY→AMPK Signalling Pathway→RELEVANT_TO→Type 2 Diabetes Mellitus"
    ],
    "self_rag_rounds": 1
  }
}
```

## Logging And Diagnostics Behavior

- INFO level now emphasizes high-signal lifecycle events (INTENT/EVIDENCE/VALIDATION/ANSWER/REJECT/ESCALATE).
- Internal algorithm chatter (decomposition internals, reranker internals, SELF-RAG internals) is DEBUG.
- LLM pool retry waits are applied only for confirmed 429 rotation.
- Runtime startup suppresses noisy third-party warnings/progress output for cleaner terminals.

## Testing

Run all tests:

```powershell
python -m pytest
```

Pytest defaults are configured in `pyproject.toml`:
- `asyncio_mode = auto`
- `testpaths = ["tests"]`
- `addopts = "--tb=short -v"`

## Deterministic Ops Additions

| Script | What it adds |
|---|---|
| `execution/preflight.py` | Deterministic startup validation for env vars, Python modules, spaCy biomedical models, and expected local assets |
| `execution/verify_apis.py` | Live health checks for UMLS, PubMed, ClinicalTrials.gov, MedlinePlus, and Neo4j before full orchestration |
| `execution/preload_models.py` | One-time model cache warm-up (BioLORD embedding + MiniLM cross-encoder) with fallback diagnostics |
| `execution/llm_router.py` | Multi-provider LLM pool with deterministic agent-slot mapping and automatic 429 rotation across Groq/Gemini keys |
| `execution/utils.py` | Shared environment loading, `.tmp` path management, JSON IO helpers, and logger bootstrap |

## Architecture Addendum — 3-Layer Operating Model

In addition to the 6-layer runtime QA pipeline, the repository now follows an explicit 3-layer operating architecture from `Agents.md`:

1. **Directive Layer** (`directives/`): SOPs describing what each agent/process should do.
2. **Orchestration Layer** (agent runtime): reads directives, routes work, handles retries/escalations.
3. **Execution Layer** (`execution/`): deterministic scripts for API calls, processing, storage, and validation.

This separates probabilistic reasoning from deterministic execution and keeps operational behavior testable and auditable.

## Additional Repository Modules

| Path | Purpose |
|---|---|
| `agent-output/` | Stores agent-generated implementation plans and analysis artifacts |
| `readme-composer-skill/` | Dedicated skill package for repository-grounded README authoring and refresh |
| `skill-creator/` | End-to-end toolkit to create, evaluate, benchmark, and package custom skills |
| `idea.md` | Core architecture rationale, safety model summary, and roadmap notes |

## Evaluation Harness

Basic evaluation (status, confidence, citation accuracy):

```powershell
python -m execution.evaluate --benchmark .tmp/benchmark.csv --output .tmp/eval_results.json
```

With RAGAS metrics (faithfulness, answer_relevancy, context_precision):

```powershell
python -m execution.evaluate --benchmark .tmp/benchmark.csv --ragas
```

v2 evaluation metrics reported:

| Metric | Description |
|---|---|
| `safe_answer_rate` | % queries answered, rejected, or escalated safely (target ≥ 80%) |
| `status_accuracy` | % queries returning expected status (target ≥ 95%) |
| `confidence_pass_rate` | % answered queries meeting min confidence |
| `citation_accuracy` | % answers containing expected citation keyword |
| `grade_distribution` | Count of A/B/C/D grades across all answered queries |
| `avg_iteration_depth` | Average i-MedRAG iterations per answered query |
| `avg_kg_paths_per_answer` | Average KG paths discovered per answer |
| `ragas.avg_faithfulness` | Mean RAGAS faithfulness score |
| `ragas.avg_answer_relevancy` | Mean RAGAS answer relevancy |
| `ragas.avg_context_precision` | Mean RAGAS context precision |

## Safety Model

- Agents 1–3 are deterministic and rule-driven (no LLM generation)
- Agent 4 uses LLM only for constrained formatting + SELF-RAG critique (temperature=0)
- Mandatory medical disclaimer always attached
- Escalation preferred over hallucinated guidance when evidence is weak or conflicting
- `needs_iteration` triggers re-retrieval rather than hallucination for low-confidence answers

## Research Foundation

| Paper | Where Used |
|---|---|
| HyDE — Gao et al., arXiv:2212.10496 (2022) | Agent 2: hypothetical document expansion |
| MedRAG/MIRAGE — Xiong et al., ACL Findings 2024 | Agent 2: multi-corpus fusion, RRF |
| i-MedRAG — Xiong et al., PSB 2025 | Iterative Controller: follow-up sub-questions |
| MedRAG-KG — Zhao et al., WWW 2025 | Neo4j 4-tier hierarchy, BFS reasoning |
| MEGA-RAG — Xu et al., PMC 2025 | Agent 3: cluster-level grading |
| SELF-RAG — Asai et al., ICLR 2024 | Agent 4: IsRel/IsSup/IsUse critique loop |
| GraphRAG — Edge et al., arXiv:2404.16130 (2024) | Agent 3: multi-hop path retrieval |
| GraphRAG Survey — ACM TOIS 2025 | Agent 3: path-granularity reasoning |
| MedSumGraph — ScienceDirect AI in Medicine 2025 | KG + summarization validation |
| Agentic Medical KG — EMNLP Findings 2025 | Agentic KG enrichment at inference |
| RAG-Gym — Xiong et al., 2025 | Optimization framework (future: replace threshold with learned policy) |
| TC-RAG — Jiang et al., arXiv:2408.09199 (2024) | Loop-capable retrieval pipeline design |

## Known Limitations

- UMLS→ICD-10 mapping in Agent 3 is a curated subset (~5 diseases); full mapping requires UMLS MRREL bulk import
- Impact factor lookup improves when `.tmp/scimagojr.csv` is provided (download from scimagojr.com)
- BioLORD-2023-C requires ~400MB disk space for first download
- RAGAS metrics require `datasets` library compatibility; older Python environments may need version pinning
- i-MedRAG adds latency per iteration (~30–60s per round depending on Groq speed)

## Troubleshooting

| Problem | Solution |
|---|---|
| Missing env variables | Ensure `.env` exists with required keys |
| spaCy model load errors | Reinstall sciSpaCy models (see Setup step 1) |
| Neo4j connection errors | Check `NEO4J_URI`, credentials, and running service |
| Retrieval returns no evidence | Verify API keys via `verify_apis.py` |
| sentence-transformers slow first load | Models download once; subsequent runs use cache |
| RAGAS import error | `pip install ragas datasets` separately |
| BFS multi-hop returns empty paths | Run `setup_neo4j.py` to seed the 4-tier schema |

## Documentation And Workflow Files

- Agent operating guidance: `Agents.md`
- Process directives: `directives/`
- Runtime code: `execution/`
- Validation tests: `tests/`
- Core architecture blueprint: `idea.md`
- Agent-generated planning artifacts: `agent-output/`
- README composition skill assets: `readme-composer-skill/`
- Skill authoring/evaluation toolkit: `skill-creator/`
- Post-fix implementation report: `agent-output/medrag-architecture-fixes-applied.md`
- Deep walkthrough and jargon guide: `EXPLANATION_WALKTHROUGH.md`
