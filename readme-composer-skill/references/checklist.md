# README Evidence Checklist

Use this checklist to ensure coverage before writing final README content.

## Identity
- Project name and one-line value statement
- Intended users (developers, researchers, operators)

## Runtime architecture
- Entry point script and CLI flags
- Agent/component responsibilities
- Message flow and terminal states

## Data and storage
- Temporary files location
- SQLite artifacts
- Neo4j schema and seed data

## Dependencies
- Python packages and model downloads
- Optional dependencies explicitly marked optional

## Configuration
- All required environment variables
- Where to obtain each key

## Execution
- Setup order from clean machine
- Command to run one query
- Example query and expected output shape

## Validation
- Unit and integration test command(s)
- Evaluation harness command
- API health check command

## Guardrails
- Safety disclaimers
- Rejection/escalation behavior
- Known limitations and failure modes

## Visuals
- Mermaid architecture diagram
- Mermaid request flow diagram

## Final pass
- No broken paths
- No contradictory setup instructions
- No claims that are absent from code
