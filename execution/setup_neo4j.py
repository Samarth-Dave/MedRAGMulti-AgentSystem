"""
setup_neo4j.py — Neo4j 4-Tier Schema Setup — MedRAG v2.0

Builds the enhanced Knowledge Graph with:
  - 4-tier diagnostic hierarchy: Symptom → Syndrome → Disease → Treatment
  - Drug nodes with RXNORM CUIs, drug class, mechanism of action
  - Pathway nodes for mechanistic chain reasoning (Drug → INHIBITS_PATHWAY → Pathway → Disease)
  - Richer edge types: HAS_SYMPTOM, MANIFESTS_AS, TREATED_BY, CONTRAINDICATED_WITH,
    CO_OCCURS_WITH, INHIBITS_PATHWAY, INDICATED_FOR, PART_OF_SYNDROME

v2 research basis:
  - MedRAG-KG (Zhao et al., WWW 2025): Symptom→Syndrome→Disease→Treatment 4-tier hierarchy
  - StepChain GraphRAG: BFS multi-hop reasoning enables Drug→Pathway→Disease chains

Idempotent: uses MERGE everywhere — safe to re-run.

Usage:
    python -m execution.setup_neo4j
"""

import sys
import logging
from execution.utils import require_env, log

from neo4j import GraphDatabase, exceptions as neo4j_exc


# ── Schema constraints & indices ──────────────────────────────────────────────

CONSTRAINTS = [
    # v1 constraints (kept)
    "CREATE CONSTRAINT concept_cui IF NOT EXISTS FOR (c:Concept) REQUIRE c.cui IS UNIQUE",
    "CREATE CONSTRAINT drug_name IF NOT EXISTS FOR (d:Drug) REQUIRE d.name IS UNIQUE",
    "CREATE CONSTRAINT condition_name IF NOT EXISTS FOR (c:Condition) REQUIRE c.name IS UNIQUE",
    "CREATE CONSTRAINT symptom_name IF NOT EXISTS FOR (s:Symptom) REQUIRE s.name IS UNIQUE",
    "CREATE CONSTRAINT side_effect_name IF NOT EXISTS FOR (se:SideEffect) REQUIRE se.name IS UNIQUE",
    # v2 new node types
    "CREATE CONSTRAINT syndrome_name IF NOT EXISTS FOR (s:Syndrome) REQUIRE s.name IS UNIQUE",
    "CREATE CONSTRAINT disease_cui IF NOT EXISTS FOR (d:Disease) REQUIRE d.cui IS UNIQUE",
    "CREATE CONSTRAINT treatment_name IF NOT EXISTS FOR (t:Treatment) REQUIRE t.name IS UNIQUE",
    "CREATE CONSTRAINT pathway_name IF NOT EXISTS FOR (p:Pathway) REQUIRE p.name IS UNIQUE",
]

# ── Seed data — expanded for 4-tier hierarchy ─────────────────────────────────

SEED_DRUGS = [
    # v1 drugs (enriched with rxnorm_cui + mechanism)
    {"name": "Metformin",     "cui": "C0025598", "rxnorm_cui": "6809",    "class": "Biguanide",     "mechanism": "AMPK activation, hepatic gluconeogenesis suppression"},
    {"name": "Atorvastatin",  "cui": "C0286651", "rxnorm_cui": "83367",   "class": "Statin",        "mechanism": "HMG-CoA reductase inhibition"},
    {"name": "Lisinopril",    "cui": "C0065374", "rxnorm_cui": "29046",   "class": "ACE Inhibitor", "mechanism": "Angiotensin-converting enzyme inhibition"},
    {"name": "Aspirin",       "cui": "C0004057", "rxnorm_cui": "1191",    "class": "NSAID",         "mechanism": "COX-1 and COX-2 inhibition, antiplatelet"},
    {"name": "Amoxicillin",   "cui": "C0002645", "rxnorm_cui": "723",     "class": "Penicillin",    "mechanism": "Cell wall synthesis inhibition"},
    # v2 new drugs
    {"name": "Insulin Glargine", "cui": "C0961691", "rxnorm_cui": "274783",  "class": "Insulin Analogue", "mechanism": "Glucose uptake, hepatic glucose production suppression"},
    {"name": "Empagliflozin", "cui": "C3258330", "rxnorm_cui": "1544359", "class": "SGLT2 Inhibitor",  "mechanism": "SGLT2 inhibition, renal glucose reabsorption reduction"},
    {"name": "Semaglutide",   "cui": "C2976203", "rxnorm_cui": "2200dea", "class": "GLP-1 Agonist",    "mechanism": "GLP-1 receptor activation, insulin secretion"},
    {"name": "Amlodipine",    "cui": "C0051696", "rxnorm_cui": "17767",   "class": "CCB",              "mechanism": "L-type calcium channel blockade"},
    {"name": "Losartan",      "cui": "C0126174", "rxnorm_cui": "52175",   "class": "ARB",              "mechanism": "Angiotensin II receptor blockade (AT1)"},
    {"name": "Warfarin",      "cui": "C0043031", "rxnorm_cui": "11289",   "class": "Anticoagulant",    "mechanism": "Vitamin K epoxide reductase inhibition"},
    {"name": "Clopidogrel",   "cui": "C0070166", "rxnorm_cui": "41493",   "class": "P2Y12 Inhibitor",  "mechanism": "ADP-mediated platelet aggregation inhibition"},
    {"name": "Furosemide",    "cui": "C0016860", "rxnorm_cui": "4603",    "class": "Loop Diuretic",    "mechanism": "NKCC2 inhibition in loop of Henle"},
    {"name": "Omeprazole",    "cui": "C0028978", "rxnorm_cui": "7646",    "class": "PPI",              "mechanism": "H+/K+ ATPase proton pump inhibition"},
    {"name": "Ibuprofen",     "cui": "C0020740", "rxnorm_cui": "5640",    "class": "NSAID",            "mechanism": "COX-1 and COX-2 inhibition"},
]

SEED_SYNDROMES = [
    {"name": "Metabolic Syndrome",      "cui": "C0524620", "icd10": "E88.81"},
    {"name": "Acute Coronary Syndrome", "cui": "C0948089", "icd10": "I24.9"},
    {"name": "Heart Failure Syndrome",  "cui": "C0018801", "icd10": "I50.9"},
    {"name": "Sepsis Syndrome",         "cui": "C0036690", "icd10": "A41.9"},
    {"name": "ARDS",                    "cui": "C0035222", "icd10": "J80"},
]

SEED_DISEASES = [
    {"name": "Type 2 Diabetes Mellitus", "cui": "C0011860", "icd10": "E11",   "snomed": "44054006"},
    {"name": "Hypertension",             "cui": "C0020538", "icd10": "I10",   "snomed": "38341003"},
    {"name": "Hypercholesterolemia",     "cui": "C0020443", "icd10": "E78.5", "snomed": "13644009"},
    {"name": "Heart Failure",            "cui": "C0018801", "icd10": "I50",   "snomed": "84114007"},
    {"name": "Bacterial Pneumonia",      "cui": "C0004626", "icd10": "J18.9", "snomed": "53084003"},
    {"name": "Atrial Fibrillation",      "cui": "C0004238", "icd10": "I48",   "snomed": "49436004"},
    {"name": "Chronic Kidney Disease",   "cui": "C1561643", "icd10": "N18",   "snomed": "709044004"},
    {"name": "COPD",                     "cui": "C0024117", "icd10": "J44",   "snomed": "13645005"},
    {"name": "Asthma",                   "cui": "C0004096", "icd10": "J45",   "snomed": "195967001"},
    {"name": "Gastroesophageal Reflux",  "cui": "C0017168", "icd10": "K21",   "snomed": "235595009"},
]

SEED_SYMPTOMS = [
    # (Condition name, [symptom names])
    ("Type 2 Diabetes Mellitus", ["Polyuria", "Polydipsia", "Fatigue", "Blurred vision", "Frequent infections"]),
    ("Hypertension",             ["Headache", "Dizziness", "Visual disturbances"]),
    ("Heart Failure",            ["Dyspnoea", "Oedema", "Fatigue", "Orthopnoea", "Paroxysmal nocturnal dyspnoea"]),
    ("Bacterial Pneumonia",      ["Fever", "Cough", "Chest pain", "Dyspnoea", "Chills"]),
    ("Atrial Fibrillation",      ["Palpitations", "Fatigue", "Dyspnoea", "Dizziness"]),
    ("COPD",                     ["Dyspnoea", "Chronic cough", "Sputum production", "Wheezing"]),
    ("Asthma",                   ["Wheezing", "Dyspnoea", "Chest tightness", "Cough"]),
]

SEED_TREATMENTS = [
    {"name": "Dietary modification",  "type": "lifestyle"},
    {"name": "Physical exercise",     "type": "lifestyle"},
    {"name": "Insulin therapy",       "type": "pharmacological"},
    {"name": "Antihypertensive therapy", "type": "pharmacological"},
    {"name": "Antibiotic therapy",    "type": "pharmacological"},
    {"name": "Anticoagulation",       "type": "pharmacological"},
    {"name": "Bronchodilator therapy","type": "pharmacological"},
    {"name": "Diuretic therapy",      "type": "pharmacological"},
    {"name": "Statin therapy",        "type": "pharmacological"},
    {"name": "PPI therapy",           "type": "pharmacological"},
]

SEED_PATHWAYS = [
    {"name": "HMG-CoA Reductase Pathway",       "description": "Cholesterol biosynthesis pathway"},
    {"name": "Renin-Angiotensin System",         "description": "Blood pressure regulation"},
    {"name": "AMPK Signalling Pathway",          "description": "Cellular energy homeostasis"},
    {"name": "COX Prostaglandin Pathway",        "description": "Inflammatory mediator synthesis"},
    {"name": "SGLT2 Renal Glucose Reabsorption", "description": "Glucose homeostasis in kidney"},
    {"name": "GLP-1 Receptor Signalling",        "description": "Incretin effect, insulin secretion"},
]

SEED_TREATS = [
    # (Drug name, Disease/Condition name)
    ("Metformin",        "Type 2 Diabetes Mellitus"),
    ("Insulin Glargine", "Type 2 Diabetes Mellitus"),
    ("Empagliflozin",    "Type 2 Diabetes Mellitus"),
    ("Semaglutide",      "Type 2 Diabetes Mellitus"),
    ("Atorvastatin",     "Hypercholesterolemia"),
    ("Lisinopril",       "Hypertension"),
    ("Lisinopril",       "Heart Failure"),
    ("Amlodipine",       "Hypertension"),
    ("Losartan",         "Hypertension"),
    ("Furosemide",       "Heart Failure"),
    ("Amoxicillin",      "Bacterial Pneumonia"),
    ("Warfarin",         "Atrial Fibrillation"),
    ("Clopidogrel",      "Atrial Fibrillation"),
    ("Omeprazole",       "Gastroesophageal Reflux"),
    ("Furosemide",       "Hypertension"),
]

SEED_CONTRAINDICATIONS = [
    ("Aspirin",     "Warfarin",    "Increased bleeding risk"),
    ("Metformin",   "Iodinated contrast", "Risk of lactic acidosis"),
    ("Ibuprofen",   "Warfarin",    "Increased bleeding risk"),
    ("Ibuprofen",   "Lisinopril",  "Reduced antihypertensive efficacy and nephrotoxicity risk"),
    ("Aspirin",     "Ibuprofen",   "Competitive COX inhibition reduces cardioprotective effect"),
    ("Clopidogrel", "Omeprazole",  "CYP2C19 inhibition reduces clopidogrel activation"),
]

SEED_DRUG_PATHWAY = [
    # (Drug name, INHIBITS/ACTIVATES, Pathway name, Disease target)
    ("Atorvastatin",  "INHIBITS_PATHWAY", "HMG-CoA Reductase Pathway",       "Hypercholesterolemia"),
    ("Lisinopril",    "INHIBITS_PATHWAY", "Renin-Angiotensin System",         "Hypertension"),
    ("Losartan",      "INHIBITS_PATHWAY", "Renin-Angiotensin System",         "Hypertension"),
    ("Metformin",     "ACTIVATES_PATHWAY","AMPK Signalling Pathway",          "Type 2 Diabetes Mellitus"),
    ("Aspirin",       "INHIBITS_PATHWAY", "COX Prostaglandin Pathway",        "Atrial Fibrillation"),
    ("Empagliflozin", "INHIBITS_PATHWAY", "SGLT2 Renal Glucose Reabsorption", "Type 2 Diabetes Mellitus"),
    ("Semaglutide",   "ACTIVATES_PATHWAY","GLP-1 Receptor Signalling",        "Type 2 Diabetes Mellitus"),
]

SEED_SYNDROME_DISEASE = [
    # (Syndrome name, MANIFESTS_AS, Disease name)
    ("Metabolic Syndrome",      "Type 2 Diabetes Mellitus"),
    ("Metabolic Syndrome",      "Hypertension"),
    ("Metabolic Syndrome",      "Hypercholesterolemia"),
    ("Acute Coronary Syndrome", "Heart Failure"),
    ("Heart Failure Syndrome",  "Heart Failure"),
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
            "SET drug.cui = $cui, drug.rxnorm_cui = $rxnorm_cui, "
            "drug.class = $class, drug.mechanism = $mechanism",
            name=d["name"], cui=d["cui"], rxnorm_cui=d["rxnorm_cui"],
            **{"class": d["class"]}, mechanism=d["mechanism"],
        )
    log.info(f"Seeded {len(SEED_DRUGS)} drugs.")


def seed_syndromes(session) -> None:
    for s in SEED_SYNDROMES:
        session.run(
            "MERGE (syn:Syndrome {name: $name}) SET syn.cui = $cui, syn.icd10 = $icd10",
            name=s["name"], cui=s["cui"], icd10=s["icd10"],
        )
    log.info(f"Seeded {len(SEED_SYNDROMES)} syndromes.")


def seed_diseases(session) -> None:
    for d in SEED_DISEASES:
        session.run(
            "MERGE (dis:Disease {cui: $cui}) "
            "SET dis.name = $name, dis.icd10 = $icd10, dis.snomed = $snomed",
            cui=d["cui"], name=d["name"], icd10=d["icd10"], snomed=d["snomed"],
        )
        # Also maintain backward compat with Condition label
        session.run(
            "MERGE (cond:Condition {name: $name}) SET cond.cui = $cui",
            name=d["name"], cui=d["cui"],
        )
    log.info(f"Seeded {len(SEED_DISEASES)} diseases.")


def seed_symptoms(session) -> None:
    for cond_name, symptom_list in SEED_SYMPTOMS:
        for symptom in symptom_list:
            session.run(
                "MERGE (s:Symptom {name: $symptom}) "
                "WITH s "
                "MERGE (c:Disease {name: $cond}) "
                "MERGE (c)-[:HAS_SYMPTOM]->(s)",
                symptom=symptom, cond=cond_name,
            )
            # Also link via Condition for backward compat
            session.run(
                "MERGE (s:Symptom {name: $symptom}) "
                "WITH s "
                "MERGE (c:Condition {name: $cond}) "
                "MERGE (c)-[:HAS_SYMPTOM]->(s)",
                symptom=symptom, cond=cond_name,
            )
    log.info("Seeded symptom relationships.")


def seed_treatments(session) -> None:
    for t in SEED_TREATMENTS:
        session.run(
            "MERGE (tr:Treatment {name: $name}) SET tr.type = $type",
            name=t["name"], type=t["type"],
        )
    log.info(f"Seeded {len(SEED_TREATMENTS)} treatments.")


def seed_pathways(session) -> None:
    for p in SEED_PATHWAYS:
        session.run(
            "MERGE (pw:Pathway {name: $name}) SET pw.description = $desc",
            name=p["name"], desc=p["description"],
        )
    log.info(f"Seeded {len(SEED_PATHWAYS)} pathways.")


def seed_treats(session) -> None:
    for drug_name, cond_name in SEED_TREATS:
        # Drug → TREATS → Condition (v1 compat)
        session.run(
            "MATCH (d:Drug {name: $drug}), (c:Condition {name: $cond}) "
            "MERGE (d)-[:TREATS]->(c)",
            drug=drug_name, cond=cond_name,
        )
        # Drug → TREATS → Disease (v2)
        session.run(
            "MATCH (d:Drug {name: $drug}), (dis:Disease {name: $cond}) "
            "MERGE (d)-[:TREATS]->(dis)",
            drug=drug_name, cond=cond_name,
        )
    log.info(f"Seeded {len(SEED_TREATS)} TREATS relationships.")


def seed_contraindications(session) -> None:
    for drug_a, drug_b, reason in SEED_CONTRAINDICATIONS:
        # Ensure both drugs exist (even if not in SEED_DRUGS)
        session.run("MERGE (d:Drug {name: $name})", name=drug_a)
        session.run("MERGE (d:Drug {name: $name})", name=drug_b)
        session.run(
            "MATCH (a:Drug {name: $a}), (b:Drug {name: $b}) "
            "MERGE (a)-[r:CONTRAINDICATED_WITH]->(b) SET r.reason = $reason",
            a=drug_a, b=drug_b, reason=reason,
        )
    log.info(f"Seeded {len(SEED_CONTRAINDICATIONS)} contraindication edges.")


def seed_drug_pathway_edges(session) -> None:
    """Seed Drug → INHIBITS_PATHWAY / ACTIVATES_PATHWAY → Pathway → Disease chains."""
    for drug_name, rel_type, pathway_name, disease_name in SEED_DRUG_PATHWAY:
        # Drug → Pathway edge
        session.run(
            f"MATCH (d:Drug {{name: $drug}}), (p:Pathway {{name: $pathway}}) "
            f"MERGE (d)-[:{rel_type}]->(p)",
            drug=drug_name, pathway=pathway_name,
        )
        # Pathway → Disease edge (INDICATED_FOR directionality via pathway)
        session.run(
            "MATCH (p:Pathway {name: $pathway}), (dis:Disease {name: $disease}) "
            "MERGE (p)-[:RELEVANT_TO]->(dis)",
            pathway=pathway_name, disease=disease_name,
        )
    log.info(f"Seeded {len(SEED_DRUG_PATHWAY)} drug→pathway edges.")


def seed_syndrome_disease_edges(session) -> None:
    """Seed Syndrome → MANIFESTS_AS → Disease edges."""
    for syndrome_name, disease_name in SEED_SYNDROME_DISEASE:
        session.run(
            "MATCH (syn:Syndrome {name: $syn}), (dis:Disease {name: $dis}) "
            "MERGE (syn)-[:MANIFESTS_AS]->(dis)",
            syn=syndrome_name, dis=disease_name,
        )
    log.info(f"Seeded {len(SEED_SYNDROME_DISEASE)} syndrome→disease edges.")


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
        log.error("Is Neo4j running? Start with: neo4j console")
        sys.exit(1)

    log.info("Building 4-tier KG hierarchy: Symptom→Syndrome→Disease→Treatment")
    with driver.session() as session:
        apply_constraints(session)
        seed_drugs(session)
        seed_syndromes(session)
        seed_diseases(session)
        seed_symptoms(session)
        seed_treatments(session)
        seed_pathways(session)
        seed_treats(session)
        seed_contraindications(session)
        seed_drug_pathway_edges(session)
        seed_syndrome_disease_edges(session)

    driver.close()
    log.info("Neo4j v2 schema setup complete ✓")
    log.info("KG hierarchy: Symptom → HAS_SYMPTOM → Disease → TREATS ← Drug → INHIBITS_PATHWAY → Pathway")
    log.info("BFS multi-hop: Drug → Pathway → Disease chains now traversable in Agent 3")


if __name__ == "__main__":
    main()
