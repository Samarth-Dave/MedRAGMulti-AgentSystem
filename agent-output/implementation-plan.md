# Implementation Plan - Medical QA Multi-Agent System

Date: 2026-04-07
Environment: conda `nlp_env311`
Status: Phase 1 and 2 Completed, Phase 4 Completed, Phase 3 Partially Completed

## Goal
Close the highest-risk runtime gaps identified in analysis and make the system reproducible, testable, and easier to operate.

## Phase 1 - Runtime Reliability (Highest Priority)
1. Add deterministic preflight checks for dependencies, env vars, and optional assets.
2. Harden ClinicalTrials connectivity checks/retrieval path and improve diagnostics.
3. Validate orchestrator startup path in `nlp_env311`.

Success criteria:
- `python -m execution.preflight` returns pass/fail matrix with clear actions.
- ClinicalTrials path does not fail silently and returns actionable error context.
- Orchestrator can run at least to dependency-complete startup in target env.

## Phase 2 - Testability and Baseline Validation
1. Ensure test runner is executable in `nlp_env311`.
2. Run unit and integration suite.
3. Capture benchmark harness readiness.

Success criteria:
- `python -m pytest` runs.
- Failing tests (if any) are attributable and documented.

## Phase 3 - Observability
1. Add structured stage-level telemetry fields for key pipeline states.
2. Preserve current human-readable logs while adding machine-parseable metadata.

Success criteria:
- Logs expose stage, status, and reason in stable format.

## Phase 4 - Documentation and Product Idea
1. Create a detailed `idea.md` with project idea, pipeline, agent roles, constraints, and roadmap.
2. Ensure narrative reflects actual implementation (not aspirational-only claims).
3. Link operating commands to `nlp_env311` usage.

Success criteria:
- `idea.md` exists and is comprehensive.
- Docs are consistent with current code behavior.

## Current Execution Log
- [DONE] Plan created and execution started.
- [DONE] Added `execution/preflight.py` for deterministic runtime checks.
- [DONE] Hardened ClinicalTrials checks in `execution/verify_apis.py` and `execution/agent2_retrieval_specialist.py`.
- [DONE] Fixed test collection syntax in `tests/test_integration.py`.
- [DONE] Added Neo4j relationship-type guard in `execution/agent3_validation_specialist.py` to reduce warning noise.
- [DONE] Updated runtime commands in `README.md` to align with conda `nlp_env311` and module invocation.
- [DONE] Created product idea docs: `idea.md` and `agent-output/idea-creator.md`.
- [DONE] Validation in target env:
	- `conda run -n nlp_env311 python -m execution.preflight` -> passed
	- `conda run -n nlp_env311 python -m execution.verify_apis` -> passed
	- `conda run -n nlp_env311 python -m pytest` -> 39 passed
	- `conda run -n nlp_env311 python -m execution.orchestrator --query ...` -> answered

## Deferred Items
1. Full structured telemetry standardization across all agents (Phase 3 complete scope).
2. CI automation for preflight + tests + smoke run.
3. Evidence enrichment and domain-coverage expansion.
