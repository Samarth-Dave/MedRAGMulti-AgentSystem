"""
preflight.py - Deterministic environment and dependency preflight checks.

Usage:
    python -m execution.preflight
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

from execution.utils import PROJECT_ROOT, TMP_DIR, log

REQUIRED_ENV_VARS = [
    "UMLS_API_KEY",
    "NCBI_API_KEY",
    "NEO4J_URI",
    "NEO4J_USER",
    "NEO4J_PASSWORD",
    "GROQ_API_KEY",
]

OPTIONAL_ENV_VARS = ["GROQ_MODEL", "GOOGLE_SHEET_ID"]

REQUIRED_MODULES = [
    "httpx",
    "pydantic",
    "spacy",
    "Bio",
    "neo4j",
    "groq",
    "pytest",
]

SPACY_MODELS = ["en_ner_bc5cdr_md", "en_core_sci_lg"]


def check_env_vars() -> dict:
    data = {"required": {}, "optional": {}}
    for key in REQUIRED_ENV_VARS:
        data["required"][key] = bool(os.getenv(key))
    for key in OPTIONAL_ENV_VARS:
        data["optional"][key] = bool(os.getenv(key))
    return data


def check_modules() -> dict:
    out = {}
    for module_name in REQUIRED_MODULES:
        try:
            importlib.import_module(module_name)
            out[module_name] = True
        except Exception:
            out[module_name] = False
    return out


def check_spacy_models() -> dict:
    result = {}
    try:
        import spacy
    except Exception:
        return {name: False for name in SPACY_MODELS}

    for model_name in SPACY_MODELS:
        try:
            spacy.load(model_name)
            result[model_name] = True
        except Exception:
            result[model_name] = False
    return result


def check_filesystem() -> dict:
    guidelines_db = TMP_DIR / "guidelines.db"
    scimago_csv = TMP_DIR / "scimagojr.csv"
    return {
        "project_root_exists": PROJECT_ROOT.exists(),
        "tmp_exists": TMP_DIR.exists(),
        "guidelines_db_exists": guidelines_db.exists(),
        "scimago_csv_exists": scimago_csv.exists(),
        "env_file_exists": (PROJECT_ROOT / ".env").exists(),
        "env_example_exists": (PROJECT_ROOT / ".env.example").exists(),
    }


def summarize(report: dict) -> tuple[bool, list[str]]:
    issues: list[str] = []

    for k, ok in report["env"]["required"].items():
        if not ok:
            issues.append(f"Missing required env var: {k}")

    for k, ok in report["modules"].items():
        if not ok:
            issues.append(f"Missing required Python module: {k}")

    if not any(report["spacy_models"].values()):
        issues.append("No biomedical spaCy model installed (en_ner_bc5cdr_md or en_core_sci_lg)")

    if not report["filesystem"]["guidelines_db_exists"]:
        issues.append("Guidelines DB missing at .tmp/guidelines.db (run execution/setup_guidelines_db.py)")

    is_ok = len(issues) == 0
    return is_ok, issues


def main() -> None:
    report = {
        "python_executable": sys.executable,
        "python_version": sys.version,
        "env": check_env_vars(),
        "modules": check_modules(),
        "spacy_models": check_spacy_models(),
        "filesystem": check_filesystem(),
    }

    is_ok, issues = summarize(report)
    report["ok"] = is_ok
    report["issues"] = issues

    print(json.dumps(report, indent=2))

    if not is_ok:
        log.error("Preflight failed. Resolve listed issues before full runtime execution.")
        sys.exit(1)

    log.info("Preflight passed.")


if __name__ == "__main__":
    main()
