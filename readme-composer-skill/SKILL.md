---
name: readme-composer-skill
description: Build or refresh a complete project README from real repository evidence (code, directives, tests, setup scripts, and configs). Use this skill whenever the user asks for project documentation, a polished README, onboarding docs, architecture overview, or asks to summarize what has been built so far. Trigger even if the user does not say README explicitly but requests complete project documentation with structure, setup, run steps, and visuals.
---

# README Composer Skill

Create high-quality README files that are accurate, complete, and easy to use.

## Why this skill exists
A README is often the first interface of a project. It should help someone:
- understand the purpose in under a minute,
- install and run the system without guesswork,
- trust the implementation because claims are tied to code.

This skill prioritizes evidence over assumptions.

## Core workflow
1. Discover project facts from source-of-truth files.
2. Build a documentation outline that matches the repository shape.
3. Write a polished README with clear setup and execution paths.
4. Add visual graphics (Mermaid diagrams) for architecture and runtime flow.
5. Verify commands, paths, and dependencies before finalizing.

## Evidence-first policy
Always gather facts from:
- top-level configuration: pyproject.toml, requirements.txt, .env.example
- implementation: execution/
- process docs: directives/
- quality signals: tests/

Never invent capabilities that are not present in code or directives.

## Required output structure
Use this structure unless the user requests another format:
1. Title and one-paragraph summary
2. Key capabilities
3. Architecture graphic (Mermaid)
4. Project structure
5. How it works (pipeline steps)
6. Setup and prerequisites
7. Environment variables
8. Running the system
9. Testing and evaluation
10. Safety and limitations
11. Troubleshooting
12. Future improvements

## Graphics requirements
Include at least:
- one architecture diagram (components + interactions)
- one sequence/flow diagram (request lifecycle)

Use Mermaid syntax to keep graphics version-controlled and editable.

## Tone and formatting rules
- Use practical, concise wording.
- Keep headings action-oriented.
- Prefer checklists and short command blocks.
- Keep commands copy-paste friendly.
- Call out optional vs required dependencies.

## Quality checks before final output
- All referenced files/commands exist in repo.
- Env vars in README match .env.example.
- Setup order is executable end-to-end.
- README reflects current tests and evaluation scripts.

## Project-specific addendum
When used in this repository:
- Describe the 4-agent medical QA pipeline accurately.
- Mention deterministic logic in agents 1-3 and constrained LLM formatting in agent 4.
- Document infrastructure setup via setup_neo4j.py and setup_guidelines_db.py.
- Include evaluate.py and pytest usage.
- Mention seeded data and external APIs exactly as implemented.

## Reference
Read references/checklist.md when writing or reviewing the README.
