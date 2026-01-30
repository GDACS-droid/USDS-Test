# FEEDBACK

## High-level feedback
This was a straightforward and realistic take-home that mirrors real migration validation work: ingesting large flat files, normalizing schema differences, quantifying drift (missing/extra records, field-level mismatches, payment deltas), and producing a reviewer-friendly report.

## Approach I took
- Built a local CLI tool using Python + DuckDB to handle multi-GB CSVs without loading everything into memory.
- Created small representative sample extracts early in the process to iterate quickly on comparison logic and reporting, then validated the same pipeline on the full carrier files.
- Generated outputs as Markdown + CSV/JSON so results are easy to review and easy to diff across runs.

## What I would add in a production setting (not included here)
- Orchestration and repeatable scheduled runs (Airflow/Prefect) with incremental processing.
- Containerization (Docker) + CI to run tests and lightweight smoke comparisons on every change.
- Cloud storage integration (e.g., S3) and partition-aware reads, plus metadata/catalog integration as needed.
- Observability: structured logging, metrics, and alerts (e.g., discrepancy thresholds) into CloudWatch/Datadog.
- Data quality contracts: schema/version checks and expectation-style tests (e.g., Great Expectations) to prevent silent drift.

## Time to complete
~5 hours total
- Initial design + setup: ~1 hour
- Implementation + debugging: ~3 hours
- Full-scale run + report refinement: ~1 hour

## Frontend / UI
Not applicable. I intentionally kept the solution as a CLI with generated Markdown/CSV outputs to minimize dependencies and make it easy to run locally.
