# Medical QA Multi-Agent System

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Neo4j](https://img.shields.io/badge/graph-Neo4j-008CC1?logo=neo4j&logoColor=white)
![SQLite](https://img.shields.io/badge/storage-SQLite-003B57?logo=sqlite&logoColor=white)

A production-style medical question answering pipeline built with four specialized agents coordinated through an async message bus. The system combines deterministic evidence retrieval and validation with a constrained LLM formatter to generate safer, citation-backed responses.

## What This Project Does

- Routes user medical queries through a 4-agent pipeline.
- Rejects non-medical requests and escalates ambiguous unsafe requests.
- Retrieves evidence from PubMed, ClinicalTrials.gov, and a local guideline database.
- Scores credibility and validates consistency using MedlinePlus and Neo4j.
- Synthesizes a final answer with confidence score, citations, and a mandatory disclaimer.

## Architecture Overview

```mermaid
graph TD
    O[Orchestrator] --> A1[Agent 1: Query Analyzer]
    A1 -->|INTENT| A2[Agent 2: Retrieval Specialist]
    A2 -->|EVIDENCE| A3[Agent 3: Validation Specialist]
    A3 -->|VALIDATION| A4[Agent 4: Synthesis Agent]
    A4 -->|ANSWER| O

    A1 -->|REJECT or ESCALATE| O
    A2 -->|REJECT| O
    A3 -->|REJECT| O
    A4 -->|ESCALATE| O

    A2 --> P[(PubMed)]
    A2 --> C[(ClinicalTrials.gov)]
    A2 --> G[(SQLite Guidelines DB)]

    A3 --> M[(MedlinePlus)]
    A3 --> N[(Neo4j Knowledge Graph)]

    A4 --> L[(Groq Cloud API: formatting only)]
```

## Request Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Orchestrator
    participant A1 as Agent1
    participant A2 as Agent2
    participant A3 as Agent3
    participant A4 as Agent4

    User->>Orchestrator: query
    Orchestrator->>A1: QUERY
    A1-->>Orchestrator: REJECT or ESCALATE (if needed)
    A1->>A2: INTENT
    A2->>A3: EVIDENCE
    A3-->>Orchestrator: REJECT (if all evidence fails)
    A3->>A4: VALIDATION
    A4-->>Orchestrator: ESCALATE (if unsafe or conflicting)
    A4->>Orchestrator: ANSWER + citations + confidence + disclaimer
    Orchestrator-->>User: final JSON result
```

## Project Structure

```text
NLP_PROJECT/
|-- directives/                 # SOPs for each agent and infra setup
|-- execution/                  # deterministic runtime scripts
|   |-- orchestrator.py         # top-level runner
|   |-- message_bus.py          # async inter-agent routing
|   |-- agent1_query_analyzer.py
|   |-- agent2_retrieval_specialist.py
|   |-- agent3_validation_specialist.py
|   |-- agent4_synthesis_agent.py
|   |-- setup_neo4j.py
|   |-- setup_guidelines_db.py
|   |-- verify_apis.py
|   |-- evaluate.py
|-- tests/                      # unit + integration tests
|-- skill-creator/              # skill development and evaluation toolkit
|-- readme-composer-skill/      # generated skill to produce complete READMEs
|-- .env.example
|-- requirements.txt
|-- pyproject.toml
```

## Agent Responsibilities

1. Agent 1: Query Analyzer
- Performs biomedical NER via spaCy or sciSpaCy.
- Resolves entities to UMLS CUIs.
- Rejects non-medical queries.
- Escalates ambiguous queries requiring clarification.

2. Agent 2: Retrieval Specialist
- Pulls evidence from PubMed, ClinicalTrials.gov, and SQLite guidelines.
- Computes credibility score:
  - 0.6 x impact factor
  - 0.2 x citation count
  - 0.1 x recency
  - 0.1 x author score
- Flags low-credibility papers with challenge metadata.

3. Agent 3: Validation Specialist
- Deterministic validation only (no LLM).
- Cross-checks MedlinePlus signal and Neo4j consistency.
- Assigns grades A/B/C/D with deterministic thresholds.
- Rejects contradictory or very low-credibility evidence.

4. Agent 4: Synthesis Agent
- Applies consensus and contradiction safety gates.
- Uses LLM only for constrained formatting of pre-validated findings.
- Produces final response with citations, confidence score, and disclaimer.

## Setup Guide

### 1. Install dependencies

```powershell
pip install -r requirements.txt
```

Install biomedical spaCy models:

```powershell
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_core_sci_lg-0.5.4.tar.gz
pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz
```

### 2. Configure environment

```powershell
copy .env.example .env
```

Required values in .env:
- UMLS_API_KEY
- NCBI_API_KEY
- NEO4J_URI
- NEO4J_USER
- NEO4J_PASSWORD
- GROQ_API_KEY
- GROQ_MODEL (default llama-3.1-8b-instant)

Optional:
- GOOGLE_SHEET_ID (for downstream deliverable workflows)

### 3. Start Neo4j and seed data

```powershell
python execution/setup_neo4j.py
python execution/setup_guidelines_db.py
```

### 4. Verify external APIs

```powershell
python execution/verify_apis.py
```

## Run The System

Run one query through all agents:

```powershell
python execution/orchestrator.py --query "What are first-line treatments for type 2 diabetes?"
```

Optional flags:
- --timeout 120
- --log-level DEBUG

### Example output status values

- answered: evidence-backed answer returned
- rejected: query is out of domain or no acceptable evidence found
- escalated: system detected ambiguity or safety conflict requiring human clarification

## Testing

Run all tests:

```powershell
pytest
```

Test suite includes:
- Unit tests for each agent (tests/test_agent1.py through tests/test_agent4.py)
- Integration tests for full pipeline (tests/test_integration.py)

## Evaluation Harness

Use the benchmark runner with CSV input:

```powershell
python execution/evaluate.py --benchmark .tmp/benchmark.csv --output .tmp/eval_results.json
```

Expected benchmark CSV columns:
- query
- expected_status
- expected_min_confidence
- expected_citation_contains
- notes

## Safety Model

- Agents 1-3 are deterministic and rule-driven.
- Agent 4 uses LLM only for text formatting with temperature=0.
- Mandatory medical disclaimer is always attached to answers.
- Escalation is preferred over hallucinated guidance when evidence is weak or conflicting.

## Known Limitations

- Quality depends on availability of external APIs and keys.
- UMLS to ICD-10 mapping in validation is currently a curated mapping subset.
- Impact factor lookup improves when .tmp/scimagojr.csv is provided.
- Citation count is currently approximated for PubMed records without Semantic Scholar integration.

## Troubleshooting

- Missing environment variables:
  - Ensure .env exists and includes required keys.
- spaCy model load errors:
  - Reinstall required sciSpaCy models listed above.
- Neo4j connection errors:
  - Check NEO4J_URI, credentials, and running service.
- Retrieval returns no evidence:
  - Verify API keys using execution/verify_apis.py.

## Documentation And Workflow Files

- Agent operating guidance: Agents.md
- Process directives: directives/
- Runtime code: execution/
- Validation tests: tests/
- Skill toolkit: skill-creator/
- README generation skill: readme-composer-skill/

## Suggested Next Improvements

1. Add automatic UMLS CUI to ICD-10 mapping service integration.
2. Add Semantic Scholar or OpenAlex citation enrichment.
3. Add CI pipeline for tests and linting.
4. Add containerization for reproducible local and cloud deployment.
