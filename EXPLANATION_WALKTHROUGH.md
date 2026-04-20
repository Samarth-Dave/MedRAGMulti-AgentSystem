# MedRAG v2.0 - Full Walkthrough And Jargon Explanation

This document explains the system end-to-end in practical terms:
- what happens from user query to final answer,
- which file is responsible for each step,
- what each dependency does,
- why components such as Neo4j are needed,
- and what key technical jargon means.

## 1) System Walkthrough (End-to-End)

### Step 0: Entry point
- File: `execution/orchestrator.py`
- What happens:
  - Parses CLI arguments (`--query`, `--timeout`, `--log-level`, `--no-iterate`).
  - Configures logging and suppresses noisy third-party output.
  - Preloads embedding and cross-encoder models.
  - Builds the LLM pool (`execution/llm_router.py`).
  - Starts the pipeline by sending QUERY to Agent 1.
- Why this exists:
  - Keeps startup deterministic and clean.
  - Ensures model setup happens before async workflow to avoid Windows/event-loop edge cases.

### Step 1: Query understanding and intent formation
- File: `execution/agent1_query_analyzer.py`
- Input: raw user query string.
- What Agent 1 does:
  1. Runs biomedical NER with spaCy/sciSpaCy.
  2. Attempts UMLS CUI resolution for extracted entities.
  3. Expands terms with RxNorm synonyms.
  4. Checks whether query is medical (robust gate now trusts spaCy labels even when UMLS fails).
  5. Classifies intent type.
  6. Decomposes complex query into sub-queries using LLM.
  7. Runs ambiguity detection (after decomposition).
  8. Emits one of:
     - `INTENT` -> Agent 2,
     - `REJECT` -> Orchestrator,
     - `ESCALATE` -> Orchestrator.
- Output model: `QueryIntent` (defined in `execution/models.py`).

### Step 2: Evidence retrieval and ranking
- File: `execution/agent2_retrieval_specialist.py`
- Input: `QueryIntent`.
- What Agent 2 does:
  1. Uses HyDE guide generation before retrieval (one guide abstract per sub-query) to enrich PubMed search terms.
  2. Retrieves from:
     - PubMed,
     - ClinicalTrials.gov,
     - SQLite guidelines DB.
  3. Builds ranking channels:
     - Dense semantic similarity (sentence embeddings),
     - BM25 lexical ranking,
     - Credibility score channel.
  4. Fuses rankings with RRF.
  5. Enriches top docs with Semantic Scholar citation counts.
  6. Marks low-credibility evidence as challenged.
  7. Sends `EVIDENCE` to Agent 3.
- Output model: `EvidenceSet`.

### Step 3: Validation and contradiction checks
- File: `execution/agent3_validation_specialist.py`
- Input: `EvidenceSet`.
- What Agent 3 does:
  1. Re-ranks with cross-encoder (high-precision relevance scoring).
  2. Performs MedlinePlus consistency checks.
  3. Traverses Neo4j knowledge graph (multi-hop BFS) to find mechanistic/clinical paths.
  4. Detects contradictions between retrieved papers using TF-IDF/polarity heuristics.
  5. Assigns per-document GRADE (A/B/C/D).
  6. Computes cluster-level grade for the evidence bundle.
  7. Emits `VALIDATION` to Agent 4 (or `REJECT` to Orchestrator if everything is rejected).
- Output model: `ValidationReport`.

### Step 4: Synthesis, safety gate, and critique
- File: `execution/agent4_synthesis_agent.py`
- Input: `ValidationReport`.
- What Agent 4 does:
  1. Applies consensus/safety checks.
  2. Formats deterministic findings using constrained LLM generation.
  3. Runs SELF-RAG critique loop over answer sentences (`IsRel`, `IsSup`, `IsUse`).
  4. Computes final confidence and `needs_iteration` flag.
  5. Emits final `ANSWER` (or `ESCALATE` on unsafe/insufficient cases).
- Output model: `Answer`.

### Step 5: Iterative improvement loop
- File: `execution/iterative_controller.py`
- Input: first terminal answer from Agent 4.
- What happens:
  - If confidence is below threshold or quality suggests improvement, controller generates follow-up sub-questions.
  - Re-runs Agents 2 -> 3 -> 4.
  - Merges citations/evidence and returns improved final answer.
  - Uses `MessageBus.reset()` between iterative runs to prevent stale queue bleed-over.

### Step 6: Final user output
- File: `execution/orchestrator.py`
- What user receives:
  - Clean JSON in normal mode.
  - Internal pipeline metadata only under `_debug` when running with `--log-level DEBUG`.

## 2) Why Neo4j Is Needed

Neo4j is used in Agent 3 for graph-based validation and reasoning.

Without Neo4j:
- retrieval is mostly text similarity + metadata,
- mechanistic relationships are not explicitly checked,
- cross-document consistency is weaker.

With Neo4j:
- you can validate relationships like Drug -> Pathway -> Disease over multi-hop paths,
- you can detect contradiction patterns and implausible combinations,
- the answer can include evidence-backed knowledge paths for explainability.

In short: Neo4j provides structured, relation-aware safety and explainability that plain vector/keyword retrieval cannot provide alone.

## 3) Which File Uses What (By Agent)

### Agent 1 (Query Analyzer)
- Main file: `execution/agent1_query_analyzer.py`
- Uses:
  - spaCy/sciSpaCy for biomedical NER,
  - UMLS API for medical concept IDs,
  - RxNav API for synonym expansion,
  - LLM pool for decomposition.
- Why:
  - Converts raw text into a structured `QueryIntent` that downstream retrieval can use reliably.

### Agent 2 (Retrieval Specialist)
- Main file: `execution/agent2_retrieval_specialist.py`
- Uses:
  - PubMed via Entrez,
  - ClinicalTrials.gov API,
  - local SQLite guidelines DB,
  - sentence-transformers embeddings,
  - BM25 lexical ranking,
  - Semantic Scholar citation enrichment,
  - LLM pool for HyDE guide generation.
- Why:
  - Maximizes recall and ranking quality by combining lexical, semantic, and credibility signals.

### Agent 3 (Validation Specialist)
- Main file: `execution/agent3_validation_specialist.py`
- Uses:
  - cross-encoder re-ranker,
  - Neo4j graph traversal,
  - MedlinePlus validation,
  - contradiction detector logic.
- Why:
  - Filters weak/inconsistent evidence and upgrades clinical reliability.

### Agent 4 (Synthesis Agent)
- Main file: `execution/agent4_synthesis_agent.py`
- Uses:
  - constrained LLM formatting,
  - SELF-RAG critique and support scoring,
  - confidence blending and safety gating.
- Why:
  - Produces readable but controlled final text, with safety-first behavior.

### Controller + Messaging + Routing
- `execution/iterative_controller.py`: iterative refinement loop.
- `execution/message_bus.py`: asynchronous inter-agent message routing.
- `execution/llm_router.py`: provider/key pool and 429-aware rotation strategy.
- `execution/models.py`: typed shared contracts between all agents.

## 4) Why Each Major External Dependency Exists

- UMLS: standardized concept grounding for medical entities.
- RxNorm/RxNav: drug synonym expansion to improve retrieval recall.
- PubMed: primary biomedical evidence source.
- ClinicalTrials.gov: trial-level evidence source.
- Semantic Scholar: citation-count enrichment signal.
- MedlinePlus: external consistency/reference check.
- Neo4j: relation-based multi-hop validation layer.
- SQLite: deterministic local guidelines lookup.
- sentence-transformers: dense semantic representation for retrieval.
- cross-encoder: precise query-document relevance scoring.
- Groq/Gemini via LLM pool: decomposition, HyDE generation, synthesis formatting, critique.

## 5) Jargon Glossary (In Depth)

### Agent
A specialized processing unit with a focused responsibility. Here, each agent owns one stage (analyze, retrieve, validate, synthesize).

### NER (Named Entity Recognition)
A model task that extracts medically meaningful spans (e.g., diseases, drugs) from text.

### UMLS CUI
Concept Unique Identifier from UMLS. It normalizes different surface forms to one canonical medical concept.

### RxNorm Synonyms
Drug-name variants and related names used to broaden retrieval queries.

### HyDE (Hypothetical Document Embeddings)
Technique that generates a plausible pseudo-document first, then uses it to guide retrieval toward semantically relevant literature.

### BM25
A lexical ranking method based on token matching and term statistics. Strong for exact term overlap.

### Dense Embeddings
Vector representations where semantic similarity corresponds to geometric closeness in vector space.

### RRF (Reciprocal Rank Fusion)
A robust rank-aggregation method that combines multiple rank lists (dense, BM25, credibility) without requiring score normalization.

### Cross-Encoder
A relevance model that reads query + document jointly to produce a stronger precision ranking than independent embedding comparison.

### KG (Knowledge Graph)
Graph of entities and relationships. Here it supports multi-hop medical reasoning and consistency checks.

### BFS Multi-Hop Traversal
Breadth-first graph walk up to N hops (here N=3) to find relation chains connecting clinical entities.

### Contradiction Detection
Heuristic check for high semantic similarity but opposing claim polarity across sources.

### SELF-RAG
Self-critique mechanism that scores whether each answer sentence is relevant, supported, and useful.

### i-MedRAG
Iterative medical RAG loop that asks follow-up sub-questions when confidence is low.

### 429 Rate Limit
HTTP response meaning too many requests in a time window. The router rotates keys/providers when possible.

### Escalate vs Reject
- Reject: query/evidence does not meet basic domain or evidence requirements.
- Escalate: system cannot safely provide a definitive answer and requests clarification/specialist handling.

## 6) Important Post-Fix Behavior Changes (What To Expect)

- Valid multi-entity medical queries are far less likely to be incorrectly escalated.
- Decomposition now has a chance to resolve complexity before ambiguity escalation.
- HyDE behavior is less bursty; rate-limit crashes are reduced.
- Iterative runs are isolated from stale queue messages.
- Normal output is cleaner; internals appear only in DEBUG mode.
- Internal logs are quieter by default (DEBUG holds fine-grained pipeline details).

## 7) Quick Debug And Operations Notes

- Use `--log-level DEBUG` when diagnosing retrieval/ranking behavior.
- Run `python -m execution.preflight` before first full run.
- Run `python -m execution.verify_apis` to detect API-side issues quickly.
- If model downloads fail on first run, run `python -m execution.preload_models` once.
- Seed required stores before QA runs:
  - `python -m execution.setup_neo4j`
  - `python -m execution.setup_guidelines_db`

## 8) Related Documents

- Main project overview: `README.md`
- Applied patch report: `agent-output/medrag-architecture-fixes-applied.md`
- Runtime directives: `directives/`
- Core execution code: `execution/`
