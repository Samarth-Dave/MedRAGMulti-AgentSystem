# Agent 1 — Query Analyzer

## Goal
Parse a raw user query into a structured `QueryIntent` object, or reject/escalate it if the query is out-of-domain or ambiguous.

## Script
`execution/agent1_query_analyzer.py` → class `QueryAnalyzerAgent`

## Inputs
- `AgentMessage` with `message_type=QUERY`, `payload=str` (raw user query)
- `UMLS_API_KEY` in `.env`

## Processing Steps
1. **NER**: Run spaCy (`en_ner_bc5cdr_md` preferred, falls back to `en_core_sci_lg`)
2. **UMLS Lookup**: For each NER entity, query UMLS REST API to resolve CUI
3. **Domain Check**: If < 1 entity resolves to a valid CUI → emit `REJECT`
4. **Ambiguity Check**: Apply heuristics (too short, vague pronouns, no relation words between entities)
5. **Emit**: `INTENT` (to Agent 2) | `REJECT` (to Orchestrator) | `ESCALATE` (to Orchestrator)

## Outputs
| Message | Recipient | When |
|---|---|---|
| `INTENT` | Agent 2 | Valid, unambiguous medical query |
| `REJECT` | Orchestrator | No medical entities found |
| `ESCALATE` | Orchestrator | Ambiguous query with clarification needed |

## Edge Cases & Notes
- UMLS API is rate-limited to ~20 req/s. Concurrent lookups use `asyncio.gather`.
- spaCy model `en_ner_bc5cdr_md` covers chemicals and diseases best. `en_core_sci_lg` covers broader biomedical entities.
- Very short queries (< 5 words with no entities) are flagged as ambiguous, not rejected — user may rephrase.
- Non-English queries: spaCy will return 0 entities → REJECT path (acceptable behaviour for v1).
