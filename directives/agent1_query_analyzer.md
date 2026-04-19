# Agent 1 — Query Analyzer Directive (v2.0)

## Purpose

Agent 1 is the entry point for all user queries. It classifies medical intent, extracts entities, expands synonyms, and decomposes complex queries into atomic sub-questions for downstream retrieval.

## Inputs

- Raw user query string (via QUERY message from Orchestrator)

## Outputs

- **INTENT** message to Agent 2 with a populated `QueryIntent` object (if medical and unambiguous)
- **REJECT** message to Orchestrator (if no medical entities found)
- **ESCALATE** message to Orchestrator (if ambiguous and unresolvable)

## Tools / Scripts

- `execution/agent1_query_analyzer.py`
- spaCy NER: `en_ner_bc5cdr_md` (preferred), `en_core_sci_lg`, `en_core_web_sm` (fallback)
- UMLS REST API: `https://uts-ws.nlm.nih.gov/rest/search/current` (requires `UMLS_API_KEY`)
- NCBI RxNav API: `https://rxnav.nlm.nih.gov/REST/rxcui.json` (free, no key)
- Groq API: sub-query decomposition via CoT (requires `GROQ_API_KEY`)

## v2 Processing Flow

1. Run spaCy biomedical NER on raw query → extract entity {text, label} pairs
2. Concurrent UMLS CUI resolution + RXNORM synonym expansion for each entity
3. Multi-intent classifier (deterministic rule-based) → one of: `clinical_question | drug_query | safety_query | diagnostic_query`
4. Groq CoT sub-query decomposition → 1–4 atomic, independently-searchable sub-questions
5. Domain check: if no entities have resolved UMLS CUIs → REJECT
6. Ambiguity check: short query with no entities, vague pronouns, or unclear multi-entity relationships → ESCALATE
7. Emit INTENT with `sub_queries`, `intent_type`, `rxnorm_synonyms` populated

## QueryIntent Output Fields (v2)

| Field | Description |
|---|---|
| `raw_query` | Original query string |
| `entities` | List of MedicalEntity (text, label, cui, preferred_name, rxnorm_synonyms) |
| `primary_cuis` | Top-level UMLS CUI list |
| `domain_tags` | ["clinical", "pharmacology", "lab"] |
| `sub_queries` | List of 1–4 atomic sub-questions (NEW v2) |
| `intent_type` | Classified intent category (NEW v2) |
| `rxnorm_synonyms` | {entity_text: [synonym1, ...]} (NEW v2) |

## Edge Cases

- Query with only generic terms (no UMLS CUIs): REJECT
- Very short query (<5 words, no entities): ESCALATE
- Groq CoT decomposition timeout/failure: fall back to `[raw_query]` as the single sub-query
- RXNORM API failure: gracefully returns empty synonym lists; UMLS CUIs still used for retrieval
- Multiple entities with no relationship word: ESCALATE with clarification message
