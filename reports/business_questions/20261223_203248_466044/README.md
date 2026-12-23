# Stage 4 — Reproducibility Guide

## Project

Zippto Night Owl
India AI Open Round 2

Run ID: 20261223_203248_466044

## Source references

- Stage 2 commit: 67ac0ec
- Stage 3 commit: 231d673
- Notebook: notebooks/07_business_questions.ipynb
- Database: data/database/zippto.duckdb
- Dataset: data/raw/extracted
- EDA snapshot: reports/eda/20261223_172442_961577
- Economics snapshot: reports/economics/20261223_183614_948393

## Runtime

- Python: 3.11.14
- DuckDB: 2.0.1
- Pandas: 3.1.2
- Timezone: Asia/Kolkata

## Reproduce the complete analysis

1. Open the project root in VS Code.
2. Restore dependencies using uv sync.
3. Select the project virtual environment as the notebook kernel.
4. Ensure the original v1.1 dataset is extracted.
5. Restore or rebuild the validated Stage 1E DuckDB database.
6. Ensure the Stage 2 and Stage 3 report snapshots are present.
7. Adjust ROOT in Cell 2 if the project location has changed.
8. Execute notebooks/07_business_questions.ipynb in order.
9. Confirm all analytical and SQL replay checks pass.
10. Verify the SHA-256 export manifest.

## Individual query execution

Execute saved SQL files from the project root against the
validated DuckDB database.

Each query includes its timezone configuration.

Q10 and Q11 additionally require the original orders.csv file.
Q6 and Q7 reuse the Stage 3 standalone financial calculations.

## Output directory structure

- sql/ — Twelve executable SQL queries.
- results/ — Individual question results.
- summary/ — Official answer tables and Markdown reference.
- source/ — Original questions and analytical inventories.
- validation/ — Analytical and SQL replay checks.
- export_manifest.csv — File inventory and SHA-256 hashes.

## Interpretation

Refunds are attributed to original orders.
Monetary totals retain their original decimal precision.
Displayed monetary answers are rounded to two decimal places.
Experiment lift is descriptive.
Formal hypothesis testing is outside Stage 4.

The export manifest excludes itself to avoid circular hashing.
