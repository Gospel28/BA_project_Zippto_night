# Zippto Night Owl — Stage 3

## Unit economics, profitability and break-even analysis

### Execution reference

- Notebook — notebooks/06_unit_economics.ipynb
- Financial module — src/zippto/economics.py
- Export utilities — src/zippto/eda_export.py
- Database — data/database/zippto.duckdb
- Output snapshot — reports/economics/20261223_183614_948393
- Stage 2 snapshot — reports/eda/20261223_172442_961577
- Timezone — Asia/Kolkata
- Launch — 28 September 2026

## 1. Objective

Evaluate the financial sustainability of nighttime operations,
identify financial loss drivers and establish mathematical
break-even requirements for future decision-support analysis.

## 2. Data sources

- core.delivered_orders
- core.cost_rider_by_hour
- core.store_night_grid
- core.stores
- core.refund_reconciliation
- core.experiment_assignment
- Original cost_sheet.json
- Stage 2 analytical exports

## 3. Financial definitions

Night covers 00:00 inclusive to 04:00 exclusive IST.

Net revenue = 0.22 × (GMV − Discount) + Delivery fee

Variable cost = Rider expense + Packaging expense

Variable contribution = Net revenue − Variable cost

Final contribution = Variable contribution − Fixed expense

Packaging expense equals ₹7 per delivered order.

Fixed expense equals ₹2,300 per eligible store-night.

Daytime operations receive no incremental nighttime fixed expense.

## 4. Financial model

Order economics contains one record per delivered order
since launch.

Store-night economics contains every eligible store-night,
including zero-demand records.

Fixed expenses are authoritative at store-night level.

Order-level allocation supports attribution across hours,
customer groups and other dimensions.

Unallocated zero-order expenses remain in store-night totals.
The observed snapshot contains no zero-order store-nights.

Financial amounts are calculated using DuckDB decimal arithmetic
where supported. Division and allocated measures use floating
point with independent reconciliation.

## 5. Official competition answers

Q6 — Day contribution per order ₹97.17.

Q6 — Night contribution per order −₹21.52.

Q7 — Hyderabad −₹52.14 per night order.

Standalone SQL files are available in the sql directory.

## 6. Network financial results

- Night delivered orders — 29,343
- Eligible store-nights — 896
- Night GMV — ₹13,940,154.26
- Net revenue — ₹3,336,581.5704
- Rider expenditure — ₹1,701,894
- Packaging expenditure — ₹205,401
- Variable contribution — ₹1,429,286.5704
- Fixed expenditure — ₹2,060,800
- Final contribution — −₹631,513.4296
- Fixed-cost recovery — 69.36%

## 7. Analytical dimensions

City, store, hour, operating-hour band, week,
weekday, weekend, descriptive experiment groups,
basket bands, discount status, promotion codes,
delivery fees, delivery performance and demand density.

Relationships are descriptive and do not establish causality.

## 8. Break-even methodology

Break-even volume = Fixed cost / Variable contribution per order

Break-even AOV =
(Rider cost + Packaging + Fixed cost per order − Delivery fee)
divided by merchandise margin rate, plus discount per order.

Break-even fee =
Variable expenses + Fixed expense per order − Merchandise margin.

Maximum rider expense =
Net revenue per order − Packaging − Fixed expense per order.

Margin of safety =
(Actual volume − Exact break-even volume) / Actual volume.

Non-positive variable contribution has no finite positive
volume break-even when fixed expenses are positive.

Network results use pooled observed order economics.

Individual thresholds hold remaining components constant.

## 9. Break-even results

- Current orders per store-night — 32.75
- Exact break-even volume — 47.22
- Minimum whole orders — 48
- Total break-even orders — 42,308
- Additional orders — 12,965
- Break-even AOV — ₹572.90
- Break-even delivery fee — ₹33.10
- Maximum sustainable rider cost — ₹36.48
- Margin of safety — −44.18%

## 10. Store classification

- Fixed expenses recovered — 1
- Intermittently profitable — 8
- No profitable nights — 7

SBEN01 was the only store recovering aggregate fixed expenses.

Hyderabad and Gurugram contributed approximately 83.81%
of total nighttime contribution losses.

Consolidation screening ranks financial candidates.
It does not establish optimal closures.

## 11. Refund sensitivity

Refunds are attributed using original delivery identifiers.

Official night contribution per order was −₹21.52.

A 22% merchandise-margin reversal produced −₹24.36.

Full recorded refund burden produced −₹34.44.

Both adjusted calculations represent hypothetical sensitivities.
Actual liability requires accounting confirmation.

## 12. Reproducibility

Execute the notebook sequentially against the validated database.

For SQL reuse, open DuckDB and execute
sql/00_financial_views.sql before dependent queries.

Q6_standalone.sql and Q7_standalone.sql include their
own required financial view definitions.

CSV outputs use the existing checked export utility.

Order-level financial detail is stored in compressed Parquet.

The export manifest records dataset paths, dimensions,
SQL references and SHA-256 checksums.

## 13. Validation

- Source-to-model financial reconciliation
- Store-night fixed expense reconciliation
- Cross-dimensional aggregation reconciliation
- Independent break-even threshold checks
- Refund reconciliation
- Independent SQL reproduction
- Export integrity checks
- Final financial benchmarks

## 14. Future decision-support requirements

Future operating alternatives require demand retention,
customer catchments, travel distance, picking capacity,
inventory availability, rider schedules, avoidable expenses,
pricing elasticity and service constraints.

Observed maximum throughput does not establish capacity.

Reducing rider headcount does not automatically reduce
the configured rider expense per delivered order.

## 15. Scope boundaries

Formal experiment inference, causal estimation, forecasting,
optimisation, operating scenario simulation and dashboard
implementation remain outside Stage 3.