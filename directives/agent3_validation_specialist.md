# Agent 3 — Validation Specialist Directive (v2.0)

## Purpose

Agent 3 re-ranks the top-15 candidates from Agent 2 using a local cross-encoder, validates each against MedlinePlus and the Neo4j Knowledge Graph (BFS multi-hop, 3 hops), detects contradictions across documents, and computes both per-document and cluster-level GRADE.

NO LLM IS USED IN THIS AGENT. All logic is deterministic or local-model-based.

## Inputs

- `EvidenceSet` from Agent 2 (15 candidates with `rrf_score`, `cross_encoder_score`)

## Outputs

- **VALIDATION** message to Agent 4 with `ValidationReport`
- **REJECT** to Orchestrator if all items rejected

## Tools / Scripts

- `execution/agent3_validation_specialist.py`
- `sentence-transformers`: CrossEncoder `ms-marco-MiniLM-L-6-v2` (local, ~70MB)
- MedlinePlus Connect API: `https://connect.medlineplus.gov/service` (free)
- Neo4j async driver: BFS multi-hop traversal (requires running Neo4j + `NEO4J_URI/USER/PASSWORD`)
- scikit-learn TF-IDF: contradiction detection (installed as sklearn dep)

## v2 Processing Flow

1. **Cross-encoder re-ranking**: Score all 15 candidates vs original query using MiniLM → keep top 8
2. **Concurrent validation** (for each of 8 candidates):
   - MedlinePlus CUI → ICD-10 cross-check
   - Neo4j contraindication check (v1 logic retained)
   - Assign per-document GRADE (A/B/C/D)
   - Reject if KG contradiction or credibility < 0.25
3. **BFS multi-hop KG traversal**: Cypher BFS up to 3 hops from entity CUIs; collect path strings (e.g., "Metformin→TREATS→Type 2 Diabetes→HAS_SYMPTOM→Polyuria")
4. **Contradiction detection**: TF-IDF cosine similarity across accepted abstracts + polarity signals → downgrade contradicting documents by one grade
5. **Cluster-level grade**: Weighted average of top-5 accepted docs → aggregate "A"/"B"/"C"/"D"
6. Emit ValidationReport with `cluster_grade`, `cross_encoder_applied`, `kg_paths` per result

## GRADE Assignment (per document)

| Grade | Criteria |
|---|---|
| A | `source_type=pubmed` AND `credibility_score ≥ 0.70` |
| B | `source_type=pubmed AND credibility ≥ 0.50` OR `source_type=clinicaltrials` |
| C | `source_type=guideline` OR `pubmed AND credibility ≥ 0.35` |
| D | Anything else |

**Cluster grade**: Weighted average over top-5 surviving docs (A=1.0, B=0.75, C=0.5, D=0.25)

## ValidationResult Fields (v2)

| Field | Description |
|---|---|
| `kg_paths` | List of BFS path strings (NEW v2) |
| `contradiction_flag` | True if document contradicts another (NEW v2) |
| `contradiction_detail` | Description of the contradiction (NEW v2) |
| `self_rag_scores` | Populated by Agent 4 SELF-RAG critique |

## Edge Cases

- cross-encoder not installed: fall back to RRF + credibility sort, keep top 8
- Contradiction detector (sklearn) not installed: skipped gracefully
- BFS traversal fails (Neo4j error): empty `kg_paths` returned; validation continues
- All 8 candidates rejected: REJECT to Orchestrator

## Research Basis

- MEGA-RAG (Xu et al., PMC 2025): cluster-level grading over evidence pool
- GraphRAG Survey (ACM TOIS 2025): multi-hop path granularity retrieval
- MedRAG-KG (Zhao et al., WWW 2025): 4-tier hierarchy for BFS reasoning
