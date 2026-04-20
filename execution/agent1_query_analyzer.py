"""
agent1_query_analyzer.py — Query Analyzer Agent (Agent 1) — MedRAG v2.0

Responsibilities:
  1. Receive raw user query via AgentMessage (QUERY)
  2. Run spaCy biomedical NER to extract medical entities
  3. Map entities to UMLS CUIs via the REST API
  4. Expand CUIs to RXNORM synonyms via NCBI RxNav (free, no key required)
  5. Decompose multi-intent queries into 1–4 atomic sub-questions (Groq CoT)
  6. Classify intent: clinical_question | drug_query | safety_query | diagnostic_query
  7. Decide: is the query medical? Is it ambiguous?
  8. Emit:
     - INTENT message (QueryIntent) to Agent 2 if valid
     - REJECT message to Orchestrator if non-medical
     - ESCALATE message to Orchestrator if ambiguous and unresolvable

Reads from .env:
  UMLS_API_KEY
  GROQ_API_KEY
  GROQ_MODEL  (default: llama-3.1-8b-instant)

v2 additions:
  - RXNORM synonym expansion via NCBI RxNav API
  - Groq CoT sub-query decomposition (MedAgents-style)
  - Multi-intent classifier
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import httpx
import spacy

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    MedicalEntity, QueryIntent, IntentType,
)
from execution.llm_router import get_pool

log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────

UMLS_SEARCH_URL  = "https://uts-ws.nlm.nih.gov/rest/search/current"
RXNAV_URL        = "https://rxnav.nlm.nih.gov/REST/rxcui.json"
RXNAV_SYNS_URL   = "https://rxnav.nlm.nih.gov/REST/rxcui/{rxcui}/related.json"
UMLS_PAGE_SIZE   = 5
MIN_ENTITIES_FOR_MEDICAL = 1
AMBIGUITY_THRESHOLD = 3

# Max sub-queries to generate; keep short to avoid latency
MAX_SUB_QUERIES = 4

# ── spaCy model loading ───────────────────────────────────────────────────────

def _load_nlp():
    """Load sciSpaCy NER model. Falls back gracefully if not installed."""
    model_priority = ["en_ner_bc5cdr_md", "en_core_sci_lg", "en_core_web_sm"]
    for model in model_priority:
        try:
            nlp = spacy.load(model)
            log.debug(f"[Agent1] spaCy model loaded: {model}")
            return nlp
        except OSError:
            continue
    raise RuntimeError(
        "No spaCy medical model found. Run:\n"
        "  pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/"
        "releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz"
    )

_nlp = None

def get_nlp():
    global _nlp
    if _nlp is None:
        _nlp = _load_nlp()
    return _nlp


# ── UMLS API ──────────────────────────────────────────────────────────────────

async def lookup_umls(entity_text: str, api_key: str) -> list[dict]:
    """
    Search UMLS for a given entity string.
    Returns list of {ui, name, rootSource} dicts (top UMLS_PAGE_SIZE results).
    """
    params = {
        "string": entity_text,
        "apiKey": api_key,
        "returnIdType": "concept",
        "pageSize": UMLS_PAGE_SIZE,
    }
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(UMLS_SEARCH_URL, params=params, timeout=10)
            r.raise_for_status()
            return r.json().get("result", {}).get("results", [])
        except Exception as e:
            log.warning(f"[Agent1] UMLS lookup failed for '{entity_text}': {e}")
            return []


# ── RXNORM Synonym Expansion (v2 NEW) ─────────────────────────────────────────

async def get_rxnorm_synonyms(entity_text: str) -> list[str]:
    """
    Expand a drug/condition name to RXNORM synonyms via the free NCBI RxNav API.
    No API key required.
    Returns a list of synonym strings (empty if not found or non-drug entity).
    """
    synonyms: list[str] = []
    async with httpx.AsyncClient() as client:
        try:
            # Step 1: Get RxCUI
            r = await client.get(
                RXNAV_URL,
                params={"name": entity_text, "search": 2},
                timeout=8,
            )
            r.raise_for_status()
            ids = r.json().get("idGroup", {}).get("rxnormId", [])
            if not ids:
                return []
            rxcui = ids[0]

            # Step 2: Get related names (synonyms) for that RxCUI
            r2 = await client.get(
                RXNAV_SYNS_URL.format(rxcui=rxcui),
                params={"rela": "tradeName,synonym"},
                timeout=8,
            )
            r2.raise_for_status()
            concept_groups = r2.json().get("relatedGroup", {}).get("conceptGroup", [])
            for group in concept_groups:
                for prop in group.get("conceptProperties", []):
                    name = prop.get("name", "")
                    if name and name.lower() != entity_text.lower():
                        synonyms.append(name)
        except Exception as e:
            log.debug(f"[Agent1] RXNORM synonym lookup failed for '{entity_text}': {e}")
    return synonyms[:10]  # cap at 10 synonyms per entity


# ── Intent Classification (v2 NEW) ────────────────────────────────────────────

def classify_intent(raw_query: str, entities: list[MedicalEntity]) -> IntentType:
    """
    Classify the query into a coarse intent type based on keywords and entity labels.
    Deterministic rule-based classifier — no LLM required.
    """
    q = raw_query.lower()

    # Safety signals
    safety_terms = {"interact", "interaction", "contraindicated", "overdose",
                    "side effect", "adverse", "allergy", "toxic", "safe to take"}
    if any(t in q for t in safety_terms):
        return IntentType.SAFETY_QUERY

    # Drug query signals
    drug_labels = {"CHEMICAL", "DRUG"}
    has_drug_entity = any(e.label in drug_labels for e in entities)
    drug_terms = {"dose", "dosage", "prescribe", "medication", "drug", "treatment",
                  "therapy", "mg", "tablet", "injection"}
    if has_drug_entity or any(t in q for t in drug_terms):
        return IntentType.DRUG_QUERY

    # Diagnostic signals
    diag_terms = {"diagnose", "diagnosis", "symptom", "sign", "test", "screening",
                  "differential", "present", "complains"}
    if any(t in q for t in diag_terms):
        return IntentType.DIAGNOSTIC_QUERY

    # Default: clinical question
    return IntentType.CLINICAL_QUESTION


# ── Sub-query Decomposition via Groq CoT (v2 NEW) ─────────────────────────────

_SUB_QUERY_SYSTEM = """You are a medical question decomposer.
Your task: break a complex medical question into 1–4 specific, atomic sub-questions.
Each sub-question should be independently searchable in PubMed.
Output ONLY a JSON array of strings, e.g.:
["What is the mechanism of action of metformin?", "What are contraindications of metformin?"]
No explanation, no markdown, just the JSON array."""

async def decompose_query(raw_query: str) -> list[str]:
    """
    Use LLM CoT prompting to decompose a multi-intent query into atomic sub-questions.
    Uses the pool at agent_idx=0 (Agent 1 slot). Falls back to [raw_query] on failure.
    """
    try:
        response = await get_pool().complete(
            messages=[
                {"role": "system", "content": _SUB_QUERY_SYSTEM},
                {"role": "user", "content": f"Decompose this medical question:\n{raw_query}"},
            ],
            agent_idx=0,
            temperature=0,
            max_tokens=300,
        )
        content = response.choices[0].message.content.strip()
        # Extract JSON array from response
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
                sub_queries = [q.strip() for q in parsed if q.strip()]
                log.debug(f"[Agent1] Decomposed into {len(sub_queries)} sub-queries.")
                return sub_queries[:MAX_SUB_QUERIES]
    except Exception as e:
        log.warning(f"[Agent1] Sub-query decomposition failed: {e}")
    return [raw_query]


# ── NER ───────────────────────────────────────────────────────────────────────

def extract_entities(text: str) -> list[dict]:
    """Run spaCy NER on the query text. Returns list of {text, label} dicts."""
    nlp = get_nlp()
    doc = nlp(text)
    entities = []
    for ent in doc.ents:
        entities.append({"text": ent.text, "label": ent.label_})
    log.debug(f"[Agent1] NER found {len(entities)} entities: {entities}")
    return entities


# ── Domain classification ─────────────────────────────────────────────────────

# Broad keyword fallback — catches medical queries when spaCy NER returns 0 entities
# (e.g. when the model is loaded in a subprocess with a different working directory)
_MEDICAL_KEYWORDS = {
    # conditions
    "diabetes", "cancer", "hypertension", "infection", "tumour", "tumor",
    "stroke", "asthma", "arthritis", "pneumonia", "sepsis", "anemia", "anaemia",
    "hepatitis", "cirrhosis", "fibrosis", "carcinoma", "lymphoma", "leukemia",
    "dementia", "alzheimer", "parkinson", "epilepsy", "migraine", "lupus",
    "psoriasis", "eczema", "thyroid", "obesity", "depression", "anxiety",
    # drugs / pharmacology
    "metformin", "insulin", "aspirin", "warfarin", "statin", "antibiotic",
    "vaccine", "medication", "drug", "dose", "dosage", "mg", "tablet", "injection",
    "chemotherapy", "immunotherapy", "steroid", "opioid", "analgesic",
    # clinical terms
    "treatment", "therapy", "diagnosis", "symptom", "prognosis", "surgery",
    "clinical", "medical", "patient", "disease", "disorder", "syndrome",
    "condition", "chronic", "acute", "pathology", "etiology", "epidemiology",
    "complication", "contraindication", "side effect", "adverse",
    # body / anatomy
    "heart", "lung", "liver", "kidney", "brain", "blood", "bone", "muscle",
    "nerve", "artery", "vein", "immune", "hormone", "enzyme", "receptor",
}


def _keyword_medical_check(raw_query: str) -> bool:
    """Keyword-based fallback: returns True if query contains known medical terms."""
    q = raw_query.lower()
    return any(kw in q for kw in _MEDICAL_KEYWORDS)


def is_medical_query(entities: list[MedicalEntity], raw_query: str = "") -> bool:
    """
    Returns True if the query contains medical entities.
    Accepts entities identified by spaCy NER (bc5cdr labels) even if
    UMLS CUI resolution timed out.
    Falls back to keyword matching when NER returns no entities (e.g. subprocess context).
    """
    medical_labels = {
        "DISEASE",
        "CHEMICAL",
        "GENE",
        "PROTEIN",
        "PROCEDURE",
        "DRUG",
        "BODY_PART",
        "SIGN_SYMPTOM",
    }
    ner_confirmed = [e for e in entities if e.label.upper() in medical_labels]
    if len(ner_confirmed) >= MIN_ENTITIES_FOR_MEDICAL:
        return True

    resolved = [e for e in entities if e.cui is not None]
    if len(resolved) >= MIN_ENTITIES_FOR_MEDICAL:
        return True

    # Fallback: keyword check (handles cases where NER finds 0 entities)
    if raw_query and _keyword_medical_check(raw_query):
        log.debug("[Agent1] NER found 0 entities but keyword check passed — treating as medical.")
        return True

    return False


def detect_ambiguity(raw_query: str, entities: list[MedicalEntity]) -> tuple[bool, str | None]:
    """
    Detect ambiguity in the query.
    Only escalate queries that are genuinely impossible to process:
    - Extremely short with zero medical context
    - Pure pronoun/vague reference with no entities at all
    Multi-entity queries are intentionally NOT escalated.
    """
    tokens = raw_query.lower().split()

    # Too short AND no entities at all
    if len(tokens) < 4 and not entities:
        return True, "The query is too brief. Please describe your medical question in more detail."

    # Pure vague pronoun with zero entities (e.g. "what about it?")
    vague_terms = {"it", "this", "that", "they", "them"}
    if all(t in vague_terms for t in tokens if not t.startswith("?")):
        if not entities:
            return True, "The query contains only vague references. Please specify the exact condition or medication."

    return False, None


# ── Agent handler ─────────────────────────────────────────────────────────────

class QueryAnalyzerAgent:
    """Agent 1 — Query Analyzer (v2: adds sub-query decomposition, RXNORM synonyms, intent classification)."""

    def __init__(self) -> None:
        self.api_key = require_env("UMLS_API_KEY")
        # LLM calls go through the shared pool (agent_idx=0)
        # No direct Groq client needed here.

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        """
        Entry point called by the MessageBus when a QUERY message arrives.
        Returns a reply AgentMessage (INTENT, REJECT, or ESCALATE).
        """
        if message.message_type != MessageType.QUERY:
            log.warning(f"[Agent1] Unexpected message type: {message.message_type}")
            return None

        raw_query: str = message.payload
        log.debug(f"[Agent1] Processing query: '{raw_query[:80]}'")

        # ── Step 1: NER ───────────────────────────────────────────────────────
        raw_entities = extract_entities(raw_query)

        # ── Step 2: UMLS CUI resolution + RXNORM synonym expansion (concurrent) ─
        umls_tasks  = [lookup_umls(e["text"], self.api_key) for e in raw_entities]
        rxnorm_tasks = [get_rxnorm_synonyms(e["text"]) for e in raw_entities]

        umls_results, rxnorm_results = await asyncio.gather(
            asyncio.gather(*umls_tasks),
            asyncio.gather(*rxnorm_tasks),
        )

        medical_entities: list[MedicalEntity] = []
        primary_cuis: list[str] = []
        domain_tags: set[str] = set()
        rxnorm_map: dict[str, list[str]] = {}

        for ent_dict, umls_hits, synonyms in zip(raw_entities, umls_results, rxnorm_results):
            cui = None
            preferred_name = None
            if umls_hits:
                top = umls_hits[0]
                cui = top.get("ui")
                preferred_name = top.get("name")
                root = top.get("rootSource", "").lower()
                if "snomedct" in root or "msh" in root:
                    domain_tags.add("clinical")
                if "rxnorm" in root or "ndfrt" in root:
                    domain_tags.add("pharmacology")
                if "loinc" in root:
                    domain_tags.add("lab")

            me = MedicalEntity(
                text=ent_dict["text"],
                label=ent_dict["label"],
                cui=cui,
                preferred_name=preferred_name,
                rxnorm_synonyms=synonyms,
            )
            medical_entities.append(me)
            if cui:
                primary_cuis.append(cui)
            if synonyms:
                rxnorm_map[ent_dict["text"]] = synonyms

        # ── Step 3: Domain check — REJECT if not medical ─────────────────────
        if not is_medical_query(medical_entities, raw_query):
            log.info("[Agent1] REJECT — no medical entities found.")
            return AgentMessage(
                sender=AgentID.QUERY_ANALYZER,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.REJECT,
                payload=raw_query,
                reason=(
                    "This query does not appear to be a medical question. "
                    "The system only answers questions within the medical/healthcare domain. "
                    "Please rephrase with a specific medical condition, drug, or procedure."
                ),
            )

        # ── Step 4: Intent classification (v2) ───────────────────────────────
        intent_type = classify_intent(raw_query, medical_entities)
        log.debug(f"[Agent1] Intent classified as: {intent_type.value}")

        # ── Step 5: Sub-query decomposition via LLM CoT (v2) ─────────────────
        sub_queries = await decompose_query(raw_query)

        # ── Step 6: Ambiguity check — AFTER decomposition ────────────────────
        is_ambiguous, clarification = detect_ambiguity(raw_query, medical_entities)

        intent = QueryIntent(
            raw_query=raw_query,
            entities=medical_entities,
            is_medical=True,
            is_ambiguous=is_ambiguous,
            clarification_needed=clarification,
            primary_cuis=primary_cuis,
            domain_tags=list(domain_tags),
            sub_queries=sub_queries,
            intent_type=intent_type,
            rxnorm_synonyms=rxnorm_map,
        )

        if is_ambiguous:
            log.info(f"[Agent1] ESCALATE — query is ambiguous: {clarification}")
            return AgentMessage(
                sender=AgentID.QUERY_ANALYZER,
                recipient=AgentID.ORCHESTRATOR,
                message_type=MessageType.ESCALATE,
                payload=intent,
                reason=clarification,
            )

        log.info(
            f"[Agent1] INTENT — {len(medical_entities)} entities, "
            f"{len(primary_cuis)} CUIs, {len(sub_queries)} sub-queries, "
            f"intent={intent_type.value}, domains={domain_tags}"
        )
        return AgentMessage(
            sender=AgentID.QUERY_ANALYZER,
            recipient=AgentID.RETRIEVAL,
            message_type=MessageType.INTENT,
            payload=intent,
        )
