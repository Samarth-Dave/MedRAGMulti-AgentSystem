"""
Script: utils.py
Purpose: Shared utility helpers used across execution scripts.
         Import this module at the top of any execution script.
"""

import os
import sys
import json
import logging
from pathlib import Path
from dotenv import load_dotenv

# ── Environment ────────────────────────────────────────────
# Load .env from project root (works regardless of where script is run from)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# ── Paths ──────────────────────────────────────────────────
TMP_DIR = PROJECT_ROOT / ".tmp"
TMP_DIR.mkdir(exist_ok=True)  # always ensure .tmp/ exists

# ── Logging ────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ── Helpers ────────────────────────────────────────────────

def require_env(key: str) -> str:
    """Return env var value, or exit with a clear error if missing."""
    value = os.getenv(key)
    if not value:
        log.error(f"Missing required environment variable: {key}")
        log.error(f"Add it to your .env file (see .env.example).")
        sys.exit(1)
    return value


def write_json(data, filename: str) -> Path:
    """Write data as JSON to .tmp/<filename>. Returns the file path."""
    path = TMP_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    log.info(f"Wrote {len(data) if hasattr(data, '__len__') else '?'} records → {path}")
    return path


def read_json(filename: str):
    """Read JSON from .tmp/<filename>. Returns parsed data."""
    path = TMP_DIR / filename
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def tmp_path(filename: str) -> Path:
    """Return the absolute path to a file inside .tmp/."""
    return TMP_DIR / filename
