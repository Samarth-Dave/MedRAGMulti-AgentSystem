# Agent 4 — Synthesis Agent

## Goal
Check consensus across validated evidence, apply a safety gate, then call the LLM (constrained) to format the findings into a readable answer. Assemble final Answer with citations, confidence score, and mandatory disclaimer.

## Script
`execution/agent4_synthesis_agent.py` → class `SynthesisAgent`

## Inputs
- `AgentMessage` with `message_type=VALIDATION`, `payload=ValidationReport`
- `GROQ_API_KEY` in `.env`
- `GROQ_MODEL` in `.env` (default: `llama-3.1-8b-instant`)

## Processing Steps

### 1. Consensus check (deterministic)
- Count accepted Grade A/B items
- If 0 accepted → `ESCALATE` (cannot answer)
- If < 2 Grade A/B → answer with lower confidence (no escalation)

### 2. Contradiction safety gate (deterministic)
- If multiple Grade A papers and any have `kg_consistent=False` → `ESCALATE`
- "The system will abstain rather than guess when top-tier evidence conflicts."

### 3. Deterministic findings extraction
- Build numbered bullet list from accepted ValidationResults
- Each bullet: `[Grade X] Title (PMID/DOI, Year): <abstract snippet>`
- **This is the only content the LLM receives.** No raw query reasoning is added.

### 4. Constrained LLM call
- `temperature=0` (deterministic output)
- `max_tokens=400`
- System prompt explicitly prohibits: adding medical conclusions, inventing citations, advising on treatment decisions
- LLM only formats bullet points → readable paragraph

### 5. Answer assembly
- Append all citations (PMID/DOI/NCT ID)
- Compute `confidence_score` = weighted avg of accepted item grades
- Hardcode mandatory disclaimer (cannot be removed or bypassed)

## Outputs
| Message | Recipient | When |
|---|---|---|
| `ANSWER` | Orchestrator | Consensus reached, answer formatted |
| `ESCALATE` | Orchestrator | No consensus, all rejected, or Grade A contradiction |

## Safety Rules (non-negotiable)
1. Disclaimer is ALWAYS appended. No agent can suppress it.
2. LLM receives only pre-validated bullet points, never the raw query alone.
3. `temperature=0` always.
4. If LLM call fails, fall back to raw bullet list (no answer is suppressed on LLM error).

## Edge Cases & Notes
- If only Grade C/D evidence: answer is produced but confidence_score will be low (< 0.5). Consider surfacing this visually.
- Confidence score formula: weighted average of grade weights (A=1.0, B=0.75, C=0.5, D=0.25).
- The LLM model is configurable (`GROQ_MODEL`). `llama-3.1-8b-instant` is recommended for speed/cost. `llama3-70b-8192` for higher quality.
- To swap to a local model (Ollama), replace the `AsyncGroq` client with an `httpx.AsyncClient` pointing to `http://localhost:11434/api/chat`.
