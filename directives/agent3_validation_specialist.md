# Agent 3 — Validation Specialist

## Goal
Fact-check each evidence item using MedlinePlus and the Neo4j Knowledge Graph. Assign deterministic evidence grades (A/B/C/D). Reject papers with contradictions or critically low credibility.

**NO LLM IS USED IN THIS AGENT.**

## Script
`execution/agent3_validation_specialist.py` → class `ValidationSpecialistAgent`

## Inputs
- `AgentMessage` with `message_type=EVIDENCE`, `payload=EvidenceSet`
- `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` in `.env`

## Processing Steps (per evidence item, concurrent)
1. **MedlinePlus check**: Map QueryIntent CUIs → ICD-10 codes → query MedlinePlus Connect API
2. **Neo4j consistency check**: Run Cypher to detect Drug+Condition contradictions
3. **Grade assignment** (deterministic rules):
   - A: PubMed + credibility ≥ 0.70
   - B: PubMed + credibility ≥ 0.50, OR ClinicalTrial
   - C: Guideline, OR PubMed + credibility ≥ 0.35
   - D: anything else
4. **Reject** if: KG contradiction found OR (non-guideline AND credibility < 0.25)
5. Emit `VALIDATION` or `REJECT`

## Outputs
| Message | Recipient | When |
|---|---|---|
| `VALIDATION` | Agent 4 | ≥1 accepted item remains |
| `REJECT` | Orchestrator | All items rejected |

## Evidence Grading Reference
| Grade | Equivalent study type | Credibility threshold |
|---|---|---|
| A | RCT / systematic review | ≥ 0.70 (PubMed) |
| B | Cohort / case-control / trial | ≥ 0.50 (PubMed), or ClinicalTrial |
| C | Expert consensus / guideline | Any guideline, or PubMed ≥ 0.35 |
| D | Case report / low quality | < 0.35 |

## Edge Cases & Notes
- **CUI → ICD-10 mapping**: `_UMLS_TO_ICD10` dict in script covers the seeded conditions. Extend as more conditions are added to Neo4j.
- **MedlinePlus limit**: Returns topics by ICD-10 code. If CUI has no ICD-10 mapping, MedlinePlus check is skipped (item still passes).
- **Neo4j contradiction heuristic**: Detects co-mention of contraindicated drugs with combined-use language. False positive rate is low; tune `combined_signals` list as needed.
- **Concurrency**: All validations run concurrently via `asyncio.gather`. Neo4j async driver is reused across calls (single driver instance per agent).
