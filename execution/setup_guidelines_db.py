"""
setup_guidelines_db.py — Create and seed the Medical Guidelines SQLite database.

Creates .tmp/guidelines.db with:
  - guidelines(id, title, body, source, year, doi)
  - guideline_entities(guideline_id, cui, entity_text)

Seed data is a curated set of commonly referenced guidelines.
For production, replace / extend with bulk JSON from WHO, CDC, NIH, NICE:
  - WHO: https://www.who.int/publications/guidelines
  - NIH: https://www.ncbi.nlm.nih.gov/books/NBK11820/
  - NICE: https://www.nice.org.uk/guidance (API: https://api.nice.org.uk)
  - ACC/AHA: https://www.ahajournals.org/guidelines

Usage:
    python execution/setup_guidelines_db.py
"""

import sqlite3
from pathlib import Path
from execution.utils import TMP_DIR, log

DB_PATH = TMP_DIR / "guidelines.db"

# ── DDL ───────────────────────────────────────────────────────────────────────

CREATE_GUIDELINES = """
CREATE TABLE IF NOT EXISTS guidelines (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    title   TEXT NOT NULL,
    body    TEXT NOT NULL,
    source  TEXT NOT NULL,     -- e.g. ADA, ACC/AHA, WHO
    year    INTEGER,
    doi     TEXT
);
"""

CREATE_GUIDELINE_ENTITIES = """
CREATE TABLE IF NOT EXISTS guideline_entities (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    guideline_id  INTEGER NOT NULL REFERENCES guidelines(id),
    cui           TEXT,          -- UMLS CUI if resolved
    entity_text   TEXT NOT NULL
);
"""

CREATE_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS guidelines_fts
USING fts5(title, body, content='guidelines', content_rowid='id');
"""

CREATE_FTS_TRIGGERS = [
    """
    CREATE TRIGGER IF NOT EXISTS guidelines_ai AFTER INSERT ON guidelines BEGIN
        INSERT INTO guidelines_fts(rowid, title, body) VALUES (new.id, new.title, new.body);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS guidelines_ad AFTER DELETE ON guidelines BEGIN
        INSERT INTO guidelines_fts(guidelines_fts, rowid, title, body)
        VALUES('delete', old.id, old.title, old.body);
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS guidelines_au AFTER UPDATE ON guidelines BEGIN
        INSERT INTO guidelines_fts(guidelines_fts, rowid, title, body)
        VALUES('delete', old.id, old.title, old.body);
        INSERT INTO guidelines_fts(rowid, title, body) VALUES (new.id, new.title, new.body);
    END;
    """,
]

# ── Seed data ─────────────────────────────────────────────────────────────────

SEED_GUIDELINES = [
    {
        "title": "ADA Standards of Medical Care in Diabetes",
        "body": (
            "Metformin is the preferred initial pharmacologic agent for type 2 diabetes mellitus, "
            "unless contraindicated. Lifestyle intervention including weight loss and physical activity "
            "is recommended for all patients. HbA1c targets should be individualised. SGLT2 inhibitors "
            "and GLP-1 receptor agonists are recommended for patients with established cardiovascular "
            "disease or high cardiovascular risk."
        ),
        "source": "ADA",
        "year": 2024,
        "doi": "10.2337/dc24-S009",
        "entities": [
            {"cui": "C0025598", "entity_text": "Metformin"},
            {"cui": "C0011860", "entity_text": "Type 2 Diabetes Mellitus"},
        ],
    },
    {
        "title": "ACC/AHA Guideline on the Treatment of Blood Cholesterol",
        "body": (
            "High-intensity statin therapy is recommended for patients with LDL-C ≥190 mg/dL or "
            "clinical ASCVD. For primary prevention in patients aged 40-75 years with LDL-C 70-189 mg/dL "
            "and 10-year ASCVD risk ≥10%, moderate-to-high intensity statin therapy is recommended. "
            "Lifestyle therapy is foundational for all patients."
        ),
        "source": "ACC/AHA",
        "year": 2019,
        "doi": "10.1161/CIR.0000000000000625",
        "entities": [
            {"cui": "C0286651", "entity_text": "Statin"},
            {"cui": "C0020443", "entity_text": "Hypercholesterolemia"},
        ],
    },
    {
        "title": "JNC 8 Hypertension Management Guidelines",
        "body": (
            "For patients aged 60 years or older, initiate pharmacologic treatment to lower blood pressure "
            "at systolic BP ≥150 mmHg or diastolic BP ≥90 mmHg. Thiazide-type diuretics, CCBs, ACE "
            "inhibitors, or ARBs are recommended as first-line agents for most patients. For patients "
            "with CKD, ACE inhibitors or ARBs are recommended regardless of race."
        ),
        "source": "JNC8",
        "year": 2014,
        "doi": "10.1001/jama.2013.284427",
        "entities": [
            {"cui": "C0020538", "entity_text": "Hypertension"},
            {"cui": "C0065374", "entity_text": "Lisinopril"},
        ],
    },
    {
        "title": "IDSA Guidelines for Community-Acquired Pneumonia",
        "body": (
            "For outpatient treatment of CAP, a macrolide (strong recommendation) or doxycycline is "
            "appropriate for healthy adults. For inpatients, beta-lactam plus macrolide, or respiratory "
            "fluoroquinolone monotherapy, is recommended. Severity assessment using PSI or CURB-65 "
            "should guide site-of-care decisions."
        ),
        "source": "IDSA/ATS",
        "year": 2019,
        "doi": "10.1093/cid/ciz310",
        "entities": [
            {"cui": "C0004626", "entity_text": "Bacterial Pneumonia"},
            {"cui": "C0002645", "entity_text": "Amoxicillin"},
        ],
    },
    {
        "title": "AHA/ACC Heart Failure Guidelines",
        "body": (
            "All patients with HFrEF should receive ACE inhibitors (or ARBs if intolerant), "
            "evidence-based beta-blockers, and MRAs unless contraindicated. SGLT2 inhibitors (dapagliflozin, "
            "empagliflozin) reduce hospitalisation and CV death in HFrEF. Diuretics are recommended "
            "for fluid retention. LVEF < 35% despite GDMT warrants consideration of ICD or CRT."
        ),
        "source": "AHA/ACC",
        "year": 2022,
        "doi": "10.1016/j.jacc.2021.12.012",
        "entities": [
            {"cui": "C0018801", "entity_text": "Heart Failure"},
            {"cui": "C0065374", "entity_text": "Lisinopril"},
        ],
    },
]


# ── Setup functions ───────────────────────────────────────────────────────────

def create_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(CREATE_GUIDELINES + CREATE_GUIDELINE_ENTITIES + CREATE_FTS)
    for trigger in CREATE_FTS_TRIGGERS:
        try:
            cur.executescript(trigger)
        except sqlite3.OperationalError:
            pass  # triggers already exist
    conn.commit()
    log.info("Schema created.")


def seed_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    inserted = 0
    for g in SEED_GUIDELINES:
        # Skip if already present (idempotent)
        exists = cur.execute(
            "SELECT id FROM guidelines WHERE title = ?", (g["title"],)
        ).fetchone()
        if exists:
            continue
        cur.execute(
            "INSERT INTO guidelines (title, body, source, year, doi) VALUES (?,?,?,?,?)",
            (g["title"], g["body"], g["source"], g["year"], g["doi"]),
        )
        guideline_id = cur.lastrowid
        for ent in g.get("entities", []):
            cur.execute(
                "INSERT INTO guideline_entities (guideline_id, cui, entity_text) VALUES (?,?,?)",
                (guideline_id, ent.get("cui"), ent["entity_text"]),
            )
        inserted += 1
    conn.commit()
    log.info(f"Seeded {inserted} new guidelines (skipped existing).")


def main() -> None:
    log.info(f"Setting up guidelines DB at {DB_PATH} …")
    conn = sqlite3.connect(DB_PATH)
    try:
        create_schema(conn)
        seed_data(conn)
    finally:
        conn.close()
    log.info("Guidelines DB setup complete ✓")


if __name__ == "__main__":
    main()
