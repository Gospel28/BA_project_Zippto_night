# Night Owl | Stage 9 integration build

Run these commands at D:\Accio_hackathon after copying the supplied files. Keep your existing theme if you already have .streamlit/config.toml.

    uv run python verify_stage9.py
    uv run python -m nightowl.build
    uv run python verify_stage9.py
    uv run streamlit run streamlit_app.py

The initial snapshot comes from Zippto_Night_Owl.zip, results/trends.csv and results/repeat.csv. It provides one exact repeat rate for each of 405 permitted selections. The builder replaces it only after local checks pass. On failure the existing snapshot stays intact. Check the visible source label. The local build uses a read-only connection, local timestamps, grouping sets by customer followed by counts of active and returning buyers. No customer identifiers are exported. Day starts at 04:00 IST. Fixed expense is ₹2,300 per eligible store-night, allocated by night order share within city-week for the experiment filter. Group CM is descriptive. The separate experiment uses all assigned customers and variable contribution.

## Files

- streamlit_app.py handles navigation and cached loading.
- nightowl/data.py and build.py inspect pinned report runs and create the summary.
- nightowl/metrics.py, model.py and engine.py contain independent calculations. engine.py is the reusable function from the earlier Zippto archive.
- nightowl/filters.py, ui.py, charts.py and views/ implement the interface.
- nightowl/groups.csv and effects.csv are archived aggregate estimates. screen.csv is the 95th percentile of daily city night deliveries divided by four stores. It screens average throughput only.
- verify_stage9.py exercises the SQL against a fixture and checks aggregate rollups, arithmetic and navigation. Run without Python optimisation.

## Delivery times, store workload, service risk and plan screening

- nightowl/build_operations.py (local only) reads the database read-only and writes delivery_summary.parquet, delivery_shape.parquet and delivery_groups.parquet. It stops unless they match the Stage 2 exports. No identifiers are exported and every published group has at least 10 orders. Run: uv run python -m nightowl.build_operations
- nightowl/delivery.py loads these files and tests whether groups differ (chi-square). It reports differences, not causes.
- nightowl/feasibility.py compares a plan with recorded store-hours, works out service-risk limits and screens 1,024 set-ups. All plan figures come from nightowl/scenario.py.
- nightowl/views/planning.py shows these inside the Simulator under "Look closer".
- verify_operations.py checks them against Stage 2 and Stage 8. Run it with verify_stage9.py, verify_stage10.py and verify_financials.py.

The usual peak (95th percentile of recorded store-hours) is a screening benchmark, not a measured capacity. Recorded data does not show how delivery times would react to fewer, busier stores.

## Handover and outstanding checks

Compare the printed local Stage 4 table to the archive checkpoints in metrics.py. The checks cover delivered count in build.py and selected Q3–Q8 metrics. They do not certify all twelve answers. Confirm the pinned experiment exports and replace handover forecast constants with the Stage 7 export when its headers are available. Check Stage 8 export integrity and compare simulation.py with model.py before treating presets as validated. The archived paid fee is ₹25. City order is Bengaluru, Gurugram, Hyderabad, Mumbai. The simulator, plan comparison and Executive Overview share nightowl/scenario.py, which applies the Stage 7 city split and the Stage 8 demand, fee, closure, service and cost assumptions. Run verify_financials.py to compare them with the saved Stage 8 results. model.simulate keeps neutral defaults for historical benchmarks. Fees other than ₹0, ₹25 and ₹35 use a demand response set by the user. Fixed costs remain for open stores. The stress cases vary demand by 10% each way. A positive scenario requires operational validation. Stage 10 can consume metrics.select and metrics.drill.

## Scoped commit after review

    git add -- streamlit_app.py verify_stage9.py STAGE9.md .streamlit/config.toml nightowl/*.py nightowl/views/*.py nightowl/summary.parquet nightowl/groups.csv nightowl/effects.csv nightowl/screen.csv
    git diff --cached --stat
    git commit --only -m "Add Night Owl dashboard and aggregate selection checks" -- streamlit_app.py verify_stage9.py STAGE9.md .streamlit/config.toml nightowl/*.py nightowl/views/*.py nightowl/summary.parquet nightowl/groups.csv nightowl/effects.csv nightowl/screen.csv

Omit the theme from both commands if keeping an existing file. Do not commit the database, private inventory or raw data. Keep the repository private. For final Streamlit Community Cloud submission use Python 3.11, the project dependencies and streamlit_app.py. The online runtime reads only the packaged aggregate files. Review the full tracked file list for sensitive data before any public release. Verify public access in a signed-out browser after deployment.
