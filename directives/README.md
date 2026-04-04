# Directives

This folder contains **SOPs (Standard Operating Procedures)** — natural language instructions that tell the AI orchestrator what to do, step by step.

## What belongs here

Each file is a directive for a specific task or workflow. A directive defines:

- **Goal** — what this task accomplishes
- **Inputs** — what data/parameters it needs
- **Tools/Scripts** — which `execution/` script(s) to run
- **Outputs** — what it produces (files, cloud docs, etc.)
- **Edge cases** — known errors, retries, rate limits, etc.

## Naming convention

Use lowercase, hyphenated names that describe the task:

```
directives/
  scrape_website.md
  generate_report.md
  enrich_leads.md
```

## Format

```markdown
# [Task Name]

## Goal
[One sentence describing what this directive accomplishes.]

## Inputs
- `input_param_1` — description
- `input_param_2` — description

## Steps
1. Run `execution/script_name.py` with inputs X and Y
2. Take the output file and pass it to `execution/next_script.py`
3. Upload result to Google Sheets via `execution/upload_sheet.py`

## Outputs
- `.tmp/output_file.csv` — intermediate data
- Google Sheet: [link or description]

## Edge Cases & Notes
- If step 1 fails with a rate limit, wait 30s and retry
- API returns empty list when no results — handle gracefully
```

## Principles

- **Directives are living documents.** Update them as you learn new edge cases, API quirks, or better approaches.
- **Don't delete directives.** They represent accumulated knowledge. Improve them instead.
- **Be specific.** Vague instructions lead to unreliable execution.
