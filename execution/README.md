# Execution Scripts

This folder contains **deterministic Python scripts** — the reliable, testable workhorses of the system.

## What belongs here

Each script handles one well-defined task:

- API calls (scraping, enrichment, LLM calls)
- Data processing and transformation
- File operations (parse, convert, export)
- Database interactions
- Cloud uploads (Google Sheets, Slides, etc.)

## Naming convention

Use lowercase + underscores. Name scripts after what they *do*:

```
execution/
  scrape_single_site.py
  enrich_lead.py
  upload_to_sheets.py
  parse_pdf.py
```

## Script conventions

Every script should follow this pattern:

```python
"""
Script: script_name.py
Purpose: One-line description of what this script does.
Inputs:  Describe CLI args or env vars it reads
Outputs: Describe what files/data it produces
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

def main():
    # Parse inputs
    # Do the work
    # Write outputs
    pass

if __name__ == "__main__":
    main()
```

## Rules

1. **One responsibility per script.** Don't combine scraping + enrichment + upload in one file.
2. **Read secrets from `.env`**, never hardcode credentials.
3. **Write intermediates to `.tmp/`**, never to the project root.
4. **Exit with non-zero code on failure** so the orchestrator can detect errors.
5. **Comment well.** Scripts are read and maintained over time.
6. **Test before shipping.** Run locally with sample data.

## Dependencies

Install project dependencies with:

```bash
pip install -r requirements.txt
```

Add new dependencies to `requirements.txt` as you go.
