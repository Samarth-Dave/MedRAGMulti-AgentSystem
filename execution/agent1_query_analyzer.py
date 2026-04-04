"""
agent1_query_analyzer.py — Query Analyzer Agent (Agent 1)

Responsibilities:
  1. Receive raw user query via AgentMessage (QUERY)
  2. Run spaCy biomedical NER to extract medical entities
  3. Map entities to UMLS CUIs via the REST API
  4. Decide: is the query medical? Is it ambiguous?
  5. Emit:
     - INTENT message (QueryIntent) to Agent 2 if valid
     - REJECT message to Orchestrator if non-medical
     - ESCALATE message to Orchestrator if ambiguous and unresolvable

Reads from .env:
  UMLS_API_KEY
"""

from __future__ import annotations

import asyncio
import logging
import httpx
import spacy

from execution.utils import require_env
from execution.models import (
    AgentID, AgentMessage, MessageType,
    MedicalEntity, QueryIntent,
)

log = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────

UMLS_SEARCH_URL = "https://uts-ws.nlm.nih.gov/rest/search/current"
UMLS_PAGE_SIZE = 5     # top N concepts per entity
MIN_ENTITIES_FOR_MEDICAL = 1    # query needs at least this many med entities
AMBIGUITY_THRESHOLD = 3         # if top CUI match count > this, flag as ambiguous

# ── spaCy model loading ───────────────────────────────────────────────────────

def _load_nlp():
    """Load sciSpaCy NER model. Falls back gracefully if not installed."""
    model_priority = ["en_ner_bc5cdr_md", "en_core_sci_lg", "en_core_web_sm"]
    for model in model_priority:
        try:
            nlp = spacy.load(model)
            log.info(f"[Agent1] spaCy model loaded: {model}")
            return nlp
        except OSError:
            continue
    raise RuntimeError(
        "No spaCy medical model found. Run:\n"
        "  pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/"
        "releases/v0.5.4/en_ner_bc5cdr_md-0.5.4.tar.gz"
    )

# Lazy-load at module level so it's only loaded once per process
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


# ── NER ───────────────────────────────────────────────────────────────────────

def extract_entities(text: str) -> list[dict]:
    """
    Run spaCy NER on the query text.
    Returns list of {text, label} dicts.
    """
    nlp = get_nlp()
    doc = nlp(text)
    entities = []
    for ent in doc.ents:
        entities.append({"text": ent.text, "label": ent.label_})
    log.debug(f"[Agent1] NER found {len(entities)} entities: {entities}")
    return entities


# ── Domain classification ─────────────────────────────────────────────────────

def is_medical_query(entities: list[MedicalEntity]) -> bool:
    """
    Returns True if the query contains at least MIN_ENTITIES_FOR_MEDICAL
    medical entities with resolved UMLS CUIs.
    """
    resolved = [e for e in entities if e.cui is not None]
    return len(resolved) >= MIN_ENTITIES_FOR_MEDICAL


def detect_ambiguity(raw_query: str, entities: list[MedicalEntity]) -> tuple[bool, str | None]:
    """
    Detect ambiguity in the query.
    Returns (is_ambiguous, clarification_message).

    Heuristics:
    - Query is very short (< 5 words) with no entities
    - Query contains pronouns without referents ("it", "this condition")
    - Multiple entities but no clear relationship word
    """
    tokens = raw_query.lower().split()

    # Too short with no entities
    if len(tokens) < 5 and not entities:
        return True, "The query is too brief. Please describe your medical question in more detail."

    # Vague pronoun references
    vague_terms = {"it", "this", "that", "they", "them", "the condition", "the disease", "the drug"}
    if any(t in vague_terms for t in tokens) and len(entities) < 2:
        return True, "The query contains vague references. Please specify the exact condition or medication."

    # No relationship word between entities (when ≥2 entities)
    relation_words = {"treat", "cause", "interact", "prevent", "diagnose", "dose", "effect",
                      "side", "for", "with", "versus", "vs", "compare", "alternative"}
    if len(entities) >= 2 and not any(t in relation_words for t in tokens):
        return True, (
            f"Found multiple medical terms ({', '.join(e.text for e in entities[:2])}) "
            "but the relationship is unclear. Please rephrase your question."
        )

    return False, None


# ── Agent handler ─────────────────────────────────────────────────────────────

class QueryAnalyzerAgent:
    """Agent 1 — Query Analyzer."""

    def __init__(self) -> None:
        self.api_key = require_env("UMLS_API_KEY")

    async def handle(self, message: AgentMessage) -> AgentMessage | None:
        """
        Entry point called by the MessageBus when a QUERY message arrives.
        Returns a reply AgentMessage (INTENT, REJECT, or ESCALATE).
        """
        if message.message_type != MessageType.QUERY:
            log.warning(f"[Agent1] Unexpected message type: {message.message_type}")
            return None

        raw_query: str = message.payload
        log.info(f"[Agent1] Processing query: '{raw_query[:80]}'")

        # ── Step 1: NER ───────────────────────────────────────────────────────
        raw_entities = extract_entities(raw_query)

        # ── Step 2: UMLS CUI resolution (concurrent) ─────────────────────────
        tasks = [lookup_umls(e["text"], self.api_key) for e in raw_entities]
        umls_results = await asyncio.gather(*tasks)

        medical_entities: list[MedicalEntity] = []
        primary_cuis: list[str] = []
        domain_tags: set[str] = set()

        for ent_dict, umls_hits in zip(raw_entities, umls_results):
            cui = None
            preferred_name = None
            if umls_hits:
                top = umls_hits[0]
                cui = top.get("ui")
                preferred_name = top.get("name")
                # Extract semantic group hints for domain tagging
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
            )
            medical_entities.append(me)
            if cui:
                primary_cuis.append(cui)

        # ── Step 3: Domain check — REJECT if not medical ─────────────────────
        if not is_medical_query(medical_entities):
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

        # ── Step 4: Ambiguity check ───────────────────────────────────────────
        is_ambiguous, clarification = detect_ambiguity(raw_query, medical_entities)

        intent = QueryIntent(
            raw_query=raw_query,
            entities=medical_entities,
            is_medical=True,
            is_ambiguous=is_ambiguous,
            clarification_needed=clarification,
            primary_cuis=primary_cuis,
            domain_tags=list(domain_tags),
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

        # ── Step 5: Emit INTENT to Agent 2 ───────────────────────────────────
        log.info(
            f"[Agent1] INTENT — {len(medical_entities)} entities, "
            f"{len(primary_cuis)} CUIs, domains: {domain_tags}"
        )
        return AgentMessage(
            sender=AgentID.QUERY_ANALYZER,
            recipient=AgentID.RETRIEVAL,
            message_type=MessageType.INTENT,
            payload=intent,
        )
