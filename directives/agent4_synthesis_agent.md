# Agent 4 — Synthesis Agent Directive (v2.0)

## Purpose

Agent 4 is the only agent using an LLM. It applies consensus and contradiction safety gates, formats pre-validated findings into readable prose, runs a SELF-RAG critic loop (2 rounds max) to improve support scores, and emits the final Answer with confidence, KG paths, and an `needs_iteration` flag.

## Inputs

- `ValidationReport` from Agent 3 (accepted ValidationResults, cluster_grade)

## Outputs

- **ANSWER** message to Orchestrator (normal flow or iterative controller)
- **ESCALATE** message to Orchestrator (consensus failure or Grade A contradiction)

## Tools / Scripts

- `execution/agent4_synthesis_agent.py`
- Groq API: text formatting + SELF-RAG critique (requires `GROQ_API_KEY`)
- Model: `GROQ_MODEL` env var (default: `llama-3.1-8b-instant`)

## v2 Processing Flow

1. **Consensus check**: ≥2 Grade A/B sources required; if only Grade C/D, answers with caution flag
2. **Contradiction safety gate**: If accepted Grade A papers have inconsistent KG status → ESCALATE
3. **Build findings text**: Deterministic bullet-point extraction from ValidationResults (incl. KG paths and contradiction flags)
4. **LLM format (temperature=0)**: Groq formats bullets into readable prose; constrained by SYSTEM_PROMPT to formatting only
5. **SELF-RAG critic loop (v2: max 2 rounds)**:
   - Call Groq with `SELF_RAG_SYSTEM` prompt to score each sentence for `IsRel`, `IsSup`, `IsUse`
   - Identify sentences with `IsSup < 0.4` (weak support)
   - Append targeted note to findings and re-format once
   - Repeat up to 2 rounds; stop early if no weak sentences found
6. **Confidence computation**: 70% grade-based confidence + 30% avg SELF-RAG `IsSup` score
7. **needs_iteration flag**: Set to True if `confidence < 0.75` OR `cluster_grade ∈ {C, D}`
8. Assemble `Answer` with `iteration_depth`, `kg_paths`, `self_rag_critique_rounds`

## Answer Fields (v2)

| Field | Description |
|---|---|
| `iteration_depth` | How many i-MedRAG iterations were used (from message.iteration) |
| `needs_iteration` | True → iterative controller will run follow-up queries (NEW v2) |
| `kg_paths` | All KG chains from accepted ValidationResults (NEW v2) |
| `self_rag_critique_rounds` | Number of SELF-RAG rounds applied (NEW v2) |
| `confidence_score` | Blended: 0.7×grade_weight + 0.3×avg_IsSup |

## SELF-RAG Token Definitions

| Token | Meaning |
|---|---|
| `IsRel` | Is the retrieved evidence *relevant* to this specific sentence/claim? |
| `IsSup` | Is this sentence's claim *fully supported* by the evidence? |
| `IsUse` | Is this sentence *useful* for answering the original question? |

## Safety Rules (unchanged from v1)

- LLM temperature=0 for deterministic output
- LLM strictly forbidden from adding clinical conclusions not in findings
- Mandatory disclaimer always attached
- Escalation preferred over hallucinated guidance for weak evidence

## Edge Cases

- Groq formatting call fails: fall back to raw findings text
- SELF-RAG critique fails/times out: proceed with original answer, `self_rag_critique_rounds=0`
- All evidence Grade C/D: answer produced but confidence < 0.75 → `needs_iteration=True`
- consensus fails (no accepted evidence): ESCALATE

## Research Basis

- SELF-RAG (Asai et al., ICLR 2024): reflection tokens IsRel/IsSup/IsUse
- MEGA-RAG (Xu et al., PMC 2025): cluster-level validation informing synthesis
