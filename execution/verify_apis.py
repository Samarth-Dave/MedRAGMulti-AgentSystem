"""
verify_apis.py — Health-check all external APIs required by the Medical QA system.

Exit codes:
  0 — all APIs reachable and keys valid
  1 — one or more APIs failed

Usage:
    python execution/verify_apis.py
"""

import sys
import asyncio
import httpx
from execution.utils import require_env, log


# ── Individual checks ─────────────────────────────────────────────────────────

async def check_umls(client: httpx.AsyncClient, api_key: str) -> bool:
    """UMLS REST API — search for a known concept."""
    url = "https://uts-ws.nlm.nih.gov/rest/search/current"
    params = {"string": "diabetes mellitus", "apiKey": api_key, "returnIdType": "concept", "pageSize": 1}
    try:
        r = await client.get(url, params=params, timeout=15)
        if r.status_code == 200:
            results = r.json().get("result", {}).get("results", [])
            if results:
                log.info(f"  ✓ UMLS API — found CUI: {results[0].get('ui')}")
                return True
        log.error(f"  ✗ UMLS API — unexpected response {r.status_code}: {r.text[:200]}")
        return False
    except Exception as e:
        log.error(f"  ✗ UMLS API — {e}")
        return False


async def check_pubmed(client: httpx.AsyncClient, ncbi_key: str) -> bool:
    """NCBI E-utilities — ESearch for a test query."""
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    params = {
        "db": "pubmed", "term": "diabetes mellitus treatment",
        "retmax": 1, "retmode": "json", "api_key": ncbi_key,
    }
    try:
        r = await client.get(url, params=params, timeout=15)
        if r.status_code == 200:
            count = r.json().get("esearchresult", {}).get("count", "0")
            log.info(f"  ✓ PubMed API — {count} results for test query")
            return True
        log.error(f"  ✗ PubMed API — {r.status_code}: {r.text[:200]}")
        return False
    except Exception as e:
        log.error(f"  ✗ PubMed API — {e}")
        return False


async def check_clinicaltrials(client: httpx.AsyncClient) -> bool:
    """ClinicalTrials.gov v2 API — no key required."""
    url = "https://clinicaltrials.gov/api/v2/studies"
    params = {"query.term": "diabetes", "pageSize": 1}
    headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "application/json",
    "Connection": "close"
    }
    try:
        r = await client.get(url, params=params, headers=headers, timeout=15)
        if r.status_code == 200:
            total = r.json().get("totalCount", 0)
            log.info(f"  ✓ ClinicalTrials.gov API — {total} studies found")
            return True

        # Fallback: retry with a minimal query payload in case fields/options are restricted.
        fallback_params = {"query.term": "diabetes"}
        r2 = await client.get(url, params=fallback_params, headers=headers, timeout=15)
        if r2.status_code == 200:
            total = r2.json().get("totalCount", 0)
            log.info(f"  ✓ ClinicalTrials.gov API (fallback) — {total} studies found")
            return True

        log.error(
            "  ✗ ClinicalTrials.gov API — "
            f"primary={r.status_code}, fallback={r2.status_code}, "
            f"body={r2.text[:200]}"
        )
        return False
    except Exception as e:
        log.error(f"  ✗ ClinicalTrials.gov API — {e}")
        return False


async def check_medlineplus(client: httpx.AsyncClient) -> bool:
    """MedlinePlus Connect API — no key required."""
    url = "https://connect.medlineplus.gov/service"
    params = {"mainSearchCriteria.v.cs": "2.16.840.1.113883.6.90", "mainSearchCriteria.v.c": "E11",
              "informationRecipient": "PROV", "knowledgeResponseType": "application/json"}
    try:
        r = await client.get(url, params=params, timeout=15)
        if r.status_code == 200:
            log.info("  ✓ MedlinePlus Connect API")
            return True
        log.error(f"  ✗ MedlinePlus API — {r.status_code}")
        return False
    except Exception as e:
        log.error(f"  ✗ MedlinePlus API — {e}")
        return False


async def check_neo4j() -> bool:
    """Neo4j — lightweight connectivity check via bolt driver."""
    try:
        from neo4j import AsyncGraphDatabase
        uri      = require_env("NEO4J_URI")
        user     = require_env("NEO4J_USER")
        password = require_env("NEO4J_PASSWORD")
        driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
        await driver.verify_connectivity()
        await driver.close()
        log.info(f"  ✓ Neo4j — connected at {uri}")
        return True
    except Exception as e:
        log.error(f"  ✗ Neo4j — {e}")
        return False


# ── Main ──────────────────────────────────────────────────────────────────────

async def run_checks() -> bool:
    umls_key  = require_env("UMLS_API_KEY")
    ncbi_key  = require_env("NCBI_API_KEY")

    results: dict[str, bool] = {}
    async with httpx.AsyncClient() as client:
        log.info("Running API health checks …")
        results["UMLS"]             = await check_umls(client, umls_key)
        results["PubMed"]           = await check_pubmed(client, ncbi_key)
        results["ClinicalTrials"]   = await check_clinicaltrials(client)
        results["MedlinePlus"]      = await check_medlineplus(client)

    results["Neo4j"] = await check_neo4j()

    log.info("\n── Summary ──────────────────────────────")
    all_ok = True
    for name, ok in results.items():
        status = "✓" if ok else "✗ FAILED"
        log.info(f"  {status}  {name}")
        if not ok:
            all_ok = False
    log.info("─────────────────────────────────────────")
    return all_ok


def main() -> None:
    ok = asyncio.run(run_checks())
    if not ok:
        log.error("One or more API checks failed. Fix credentials in .env before proceeding.")
        sys.exit(1)
    log.info("All checks passed ✓")


if __name__ == "__main__":
    main()
