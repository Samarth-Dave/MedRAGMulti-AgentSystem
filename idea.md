# Medical QA System - Core Idea and Execution Blueprint

## 1. Core Idea
The project is designed around a strict principle: medical answers must be evidence-backed, auditable, and safety-gated. Instead of sending a user query directly to an LLM, the system uses a multi-agent deterministic pipeline where retrieval, validation, and safety checks happen before any language generation.

The LLM is intentionally constrained to formatting validated findings into readable text. It is not used as the source of truth for medical reasoning.

## 2. Why This Architecture Exists
Medical QA has asymmetric risk:
1. Hallucinated answers can cause harm.
2. Unverifiable answers are not operationally acceptable.
3. Model-only systems are hard to audit after the fact.

This architecture addresses those risks by splitting responsibilities into specialized agents and enforcing terminal safety states:
- answered: evidence is sufficient and passes validation
- rejected: query is out-of-domain or no acceptable evidence exists
- escalated: ambiguity or safety conflict requires human clarification

## 3. System Pipeline
### Stage 0 - Orchestration
The orchestrator creates the first message and runs the async message bus until a terminal response is produced.

### Stage 1 - Agent 1: Query Analyzer
Responsibilities:
1. Extract biomedical entities from user text using spaCy/sciSpaCy.
2. Resolve entities to UMLS CUIs.
3. Detect non-medical or ambiguous inputs.

Outputs:
- INTENT to Agent 2 for valid medical queries.
- REJECT for non-medical queries.
- ESCALATE for ambiguous queries.

### Stage 2 - Agent 2: Retrieval Specialist
Responsibilities:
1. Query PubMed, ClinicalTrials.gov, and local SQLite guidelines.
2. Score credibility of each evidence item.
3. Flag low-credibility items with challenge metadata.

Credibility model:
- 0.6 x impact factor
- 0.2 x citation count
- 0.1 x recency
- 0.1 x author score

Output:
- EVIDENCE to Agent 3, sorted by credibility.
- REJECT if no evidence is available.

### Stage 3 - Agent 3: Validation Specialist
Responsibilities:
1. Cross-check CUI-derived signal with MedlinePlus.
2. Check consistency against Neo4j knowledge graph.
3. Assign deterministic evidence grades A/B/C/D.
4. Reject contradictory or critically weak evidence.

Output:
- VALIDATION report to Agent 4 when at least one item is accepted.
- REJECT if all evidence is rejected.

### Stage 4 - Agent 4: Synthesis Agent
Responsibilities:
1. Apply consensus and contradiction safety gates.
2. Build deterministic findings from accepted evidence.
3. Use LLM at temperature=0 only for formatting.
4. Return structured answer with citations, confidence score, and mandatory disclaimer.

Output:
- ANSWER when safe.
- ESCALATE when evidence is unsafe or conflicting.

## 4. Message Contract
The system uses a typed message envelope so agents communicate through explicit states rather than direct calls. This enforces boundary safety and traceability.

Core message types:
- QUERY
- INTENT
- EVIDENCE
- VALIDATION
- ANSWER
- REJECT
- ESCALATE

## 5. Safety Strategy
1. Deterministic-first pipeline: Agents 1 to 3 are non-LLM and rule-driven.
2. Bounded LLM role: Agent 4 formats; it does not introduce new medical conclusions.
3. Mandatory disclaimer: Every answered response includes a medical caution statement.
4. Abstention over guesswork: escalation and rejection are first-class outcomes.

## 6. What Was Improved in This Implementation Cycle
1. Added deterministic preflight checks for environment readiness at execution/preflight.py.
2. Hardened ClinicalTrials health-check and retrieval with explicit headers plus fallback behavior.
3. Fixed integration test harness syntax so the full test suite executes.
4. Reduced noisy Neo4j contradiction-query warnings by schema-aware relationship checks in Agent 3.
5. Validated the entire project inside conda environment nlp_env311.

## 7. Current Operational State (Validated)
1. Preflight passes in nlp_env311.
2. API health checks pass for UMLS, PubMed, ClinicalTrials, MedlinePlus, and Neo4j.
3. Test suite passes: 39 passed.
4. End-to-end orchestrator query returns answered output with citation and disclaimer.

## 8. Remaining Gaps
1. Coverage depth: Neo4j and CUI-to-ICD10 mappings are still curated subsets.
2. Evidence richness: citation counts and author quality are partly approximated.
3. Benchmark depth: broader scenario datasets are needed for stronger reliability claims.
4. Telemetry maturity: additional structured metrics should be added for production observability.

## 9. Near-Term Execution Roadmap
1. Expand clinical coverage in mappings and seed graph.
2. Add citation enrichment integration (Semantic Scholar or OpenAlex).
3. Add CI workflow for preflight, tests, and smoke query runs.
4. Add structured normal/debug telemetry for each pipeline stage.
5. Add containerized deployment path with reproducible runtime setup.

## 10. One-Paragraph Product Summary
This project is a safety-first medical question answering system that combines deterministic biomedical extraction, multi-source evidence retrieval, knowledge-graph validation, and constrained LLM formatting. Its central idea is to treat LLM generation as a presentation layer rather than a reasoning authority, so every answer is grounded in validated evidence and every uncertainty is explicitly rejected or escalated instead of hallucinated.
