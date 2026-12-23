# Experiment reproduction

## Environment

Run uv sync from the project root.

Use the project Python environment in VS Code.

## Required inputs

- data/database/zippto.duckdb
- reports/eda/20261223_172442_961577/
- reports/economics/20261223_183614_948393/
- reports/business_questions/20261223_203248_466044/

## Execution

Open notebooks/08_experiment_analysis.ipynb.

Run the notebook sequentially using a fresh kernel.

A new run directory is generated automatically.

Keep the DuckDB connection open for temporary views.

Financial views reuse Stage 3 SQL definitions.

Customer-level datasets remain local.

## SQL replay

Execute numbered SQL files in ascending order.

Before SQL file 15, execute the Stage 3 financial SQL
within the same DuckDB connection.

Set the DuckDB timezone to Asia/Kolkata.

## Statistical reproducibility

Control seed — 42

Treatment seed — 43

Bootstrap replications — 5000

Confidence level — 0.95

Reusable module — src/zippto/experimentation.py

## Export verification

The export_manifest.csv contains relative paths,
file sizes and SHA-256 checksums.

The manifest excludes itself.

Verify each exported artifact against its checksum.
