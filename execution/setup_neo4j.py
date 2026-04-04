"""
setup_neo4j.py — Create Neo4j schema and seed core medical knowledge graph nodes.

Reads from .env:
    NEO4J_URI      e.g. bolt://localhost:7687
    NEO4J_USER     e.g. neo4j
    NEO4J_PASSWORD e.g. your_password

Idempotent: uses MERGE so safe to re-run.

Usage:
    python execution/setup_neo4j.py
"""

import sys
import logging
from execution.utils import require_env, log

from neo4j import GraphDatabase, exceptions as neo4j_exc


# ── Schema constraints & indices ──────────────────────────────────────────────

CONSTRAINTS = [
    "CREATE CONSTRAINT concept_cui IF NOT EXISTS FOR (c:Concept) REQUIRE c.cui IS UNIQUE",
    "CREATE CONSTRAINT drug_name IF NOT EXISTS FOR (d:Drug) REQUIRE d.name IS UNIQUE",
    "CREATE CONSTRAINT condition_name IF NOT EXISTS FOR (c:Condition) REQUIRE c.name IS UNIQUE",
    "CREATE CONSTRAINT symptom_name IF NOT EXISTS FOR (s:Symptom) REQUIRE s.name IS UNIQUE",
    "CREATE CONSTRAINT side_effect_name IF NOT EXISTS FOR (s:SideEffect) REQUIRE s.name IS UNIQUE",
]

# ── Seed data — small curated set for bootstrap ───────────────────────────────
# In production, replace with a UMLS MRCONSO/MRREL bulk import.

SEED_DRUGS = [
    {"name": "Metformin",    "cui": "C0025598", "class": "Biguanide"},
    {"name": "Atorvastatin", "cui": "C0286651", "class": "Statin"},
    {"name": "Lisinopril",   "cui": "C0065374", "class": "ACE Inhibitor"},
    {"name": "Aspirin",      "cui": "C0004057", "class": "NSAID"},
    {"name": "Amoxicillin",  "cui": "C0002645", "class": "Penicillin"},
]

SEED_CONDITIONS = [
    {"name": "Type 2 Diabetes Mellitus", "cui": "C0011860"},
    {"name": "Hypertension",             "cui": "C0020538"},
    {"name": "Hypercholesterolemia",     "cui": "C0020443"},
    {"name": "Heart Failure",            "cui": "C0018801"},
    {"name": "Bacterial Pneumonia",      "cui": "C0004626"},
]

SEED_TREATS = [
    ("Metformin",    "Type 2 Diabetes Mellitus"),
    ("Atorvastatin", "Hypercholesterolemia"),
    ("Lisinopril",   "Hypertension"),
    ("Lisinopril",   "Heart Failure"),
    ("Amoxicillin",  "Bacterial Pneumonia"),
]

SEED_CONTRAINDICATIONS = [
    # (Drug A, Drug B, reason)
    ("Aspirin", "Warfarin", "Increased bleeding risk"),
    ("Metformin", "Iodinated contrast", "Risk of lactic acidosis"),
]

SEED_SYMPTOMS = [
    ("Type 2 Diabetes Mellitus", ["Polyuria", "Polydipsia", "Fatigue"]),
    ("Hypertension",             ["Headache", "Dizziness"]),
    ("Heart Failure",            ["Dyspnoea", "Oedema", "Fatigue"]),
    ("Bacterial Pneumonia",      ["Fever", "Cough", "Chest pain"]),
]


# ── Database functions ────────────────────────────────────────────────────────

def apply_constraints(session) -> None:
    for stmt in CONSTRAINTS:
        try:
            session.run(stmt)
        except Exception as e:
            log.warning(f"Constraint may already exist: {e}")
    log.info("Constraints applied.")


def seed_drugs(session) -> None:
    for d in SEED_DRUGS:
        session.run(
            "MERGE (drug:Drug {name: $name}) "
            "SET drug.cui = $cui, drug.class = $class",
            name=d["name"], cui=d["cui"], **{"class": d["class"]},
        )
    log.info(f"Seeded {len(SEED_DRUGS)} drugs.")


def seed_conditions(session) -> None:
    for c in SEED_CONDITIONS:
        session.run(
            "MERGE (cond:Condition {name: $name}) SET cond.cui = $cui",
            name=c["name"], cui=c["cui"],
        )
    log.info(f"Seeded {len(SEED_CONDITIONS)} conditions.")


def seed_treats(session) -> None:
    for drug_name, cond_name in SEED_TREATS:
        session.run(
            "MATCH (d:Drug {name: $drug}), (c:Condition {name: $cond}) "
            "MERGE (d)-[:TREATS]->(c)",
            drug=drug_name, cond=cond_name,
        )
    log.info(f"Seeded {len(SEED_TREATS)} TREATS relationships.")


def seed_contraindications(session) -> None:
    for drug_a, drug_b, reason in SEED_CONTRAINDICATIONS:
        session.run(
            "MATCH (a:Drug {name: $a}), (b:Drug {name: $b}) "
            "MERGE (a)-[r:CONTRAINDICATED_WITH]->(b) SET r.reason = $reason",
            a=drug_a, b=drug_b, reason=reason,
        )
    log.info(f"Seeded {len(SEED_CONTRAINDICATIONS)} contraindication relationships.")


def seed_symptoms(session) -> None:
    for cond_name, symptoms in SEED_SYMPTOMS:
        for symptom in symptoms:
            session.run(
                "MERGE (s:Symptom {name: $symptom}) "
                "WITH s "
                "MATCH (c:Condition {name: $cond}) "
                "MERGE (c)-[:HAS_SYMPTOM]->(s)",
                symptom=symptom, cond=cond_name,
            )
    log.info("Seeded symptom relationships.")


def main() -> None:
    uri      = require_env("NEO4J_URI")
    user     = require_env("NEO4J_USER")
    password = require_env("NEO4J_PASSWORD")

    log.info(f"Connecting to Neo4j at {uri} …")
    try:
        driver = GraphDatabase.driver(uri, auth=(user, password))
        driver.verify_connectivity()
    except neo4j_exc.ServiceUnavailable as e:
        log.error(f"Cannot connect to Neo4j: {e}")
        log.error("Is Neo4j running? Start it with: neo4j console")
        sys.exit(1)

    with driver.session() as session:
        apply_constraints(session)
        seed_drugs(session)
        seed_conditions(session)
        seed_treats(session)
        seed_contraindications(session)
        seed_symptoms(session)

    driver.close()
    log.info("Neo4j setup complete ✓")


if __name__ == "__main__":
    main()
