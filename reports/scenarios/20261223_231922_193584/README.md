# Zippto Night Owl — Stage 8

## Multivariable Business Scenario Analysis and Decision Simulation

Run ID: 20261223_231922_193584

## Objective

Identify combinations of commercial and operational conditions
under which night delivery can generate positive contribution.

## Architecture

- Notebook: notebooks/10_scenario_simulation.ipynb
- Module: src/zippto/simulation.py
- Database: data/database/zippto.duckdb
- Outputs: reports/scenarios/20261223_231922_193584/
- Simulation method: scenario enumeration and sensitivity analysis
- Dashboard-independent reusable calculation functions

## Validated baseline

| Metric | Value |
|---|---:|
| Forecast orders | 14,110 |
| Operating stores | 16 |
| Forecast nights | 28 |
| Variable CM per order | 48.7036 |
| Fixed expenditure | 1,030,400.00 |
| Net contribution | -343,192.89 |
| Break-even orders | 21,157 |

## Methodology

### 8A — Financial reconstruction

Reconciled historical network economics against forecast-weighted
city economics using full-precision financial inputs.

### 8B — Store consolidation

Evaluated zero to four operating stores per city, demand retention,
avoidable fixed costs and historical hourly throughput.

Historical throughput provides a screening reference.
Physical capacity remains unverified.

### 8C — Pricing and promotions

Evaluated free delivery, paid delivery, alternative delivery fees,
minimum baskets, discounts and basket changes.

The central paid-policy demand estimate uses a 50% transfer
of historical policy differences. This is a planning assumption.

Fees above INR 25 require additional experimental validation.

### 8D — Operating economics

Evaluated rider payment rates, additional delivery expenses,
service deterioration and operating windows.

Rider expenditure remains order-dependent.
Shorter hours generate fixed-cost savings only when explicitly assumed.

### 8E — Combined simulation

Generated 575,424 city scenarios
and 46,656 screened network comparisons.

Network screening selects city configurations under common
commercial assumptions. The initial screening restricts some
mixed four-store and consolidated configurations.

### 8F — Decision support

Evaluated 12 fixed alternatives across
7 stress conditions.

Completed 84 network stress tests.

## Configuration order

Bengaluru, Gurugram, Hyderabad, Mumbai.

## Planning assumptions

- Merchandise margin of 22%
- Rider expenditure of INR 58 per order
- Packaging expenditure of INR 7 per order
- Fixed expenditure of INR 2300 per store-night
- Operating window from midnight to 04:00
- Consolidated demand retention of 95%
- Avoidable closed-store fixed expenditure of 75%
- Additional demand retention of 95% at INR 35 delivery fee
- No additional service deterioration in the planning case

## Decision recommendation

### Priority pilot — 3333 at INR 35

Operate three stores per city.

Estimated four-week contribution of INR 49,416.
No planning-case city exceeds historical P95 throughput.
Profitable in two of seven stress conditions.

### Secondary pilot — 3223 at INR 35

Estimated four-week contribution of INR 146,016.
Two cities exceed historical P95 throughput.

### Further investigation — 2223 at INR 35

Estimated four-week contribution of INR 194,316.
Three cities exceed historical P95 throughput.

### Deferred configuration — 2222

Planning demand exceeds the observed historical peak
in at least one city under the tested fee alternatives.

## Pilot requirements

1. Validate INR 35 demand response experimentally.
2. Verify avoidable expenditure with finance.
3. Map delivery catchments and geographical overlap.
4. Validate rider availability and fulfilment capacity.
5. Monitor delivery time, cancellation and customer retention.
6. Compare realised contribution against the paid reference.
7. Establish rollback conditions before deployment.

## Limitations

- Historical throughput is not maximum physical capacity.
- Alternative pricing elasticity is hypothetical.
- Forecast policy adjustments are sensitivity assumptions.
- Fixed expenditure avoidability requires confirmation.
- Geographical coverage has not been established.
- Stress scenarios have no assigned probabilities.
- Scenario profitability counts are not success probabilities.
- Break-even fee thresholds hold demand constant.
- Reported contribution excludes unmodelled corporate expenditure.
- Commercial simulations follow the existing Stage 3 margin convention.

## Stage 9 integration

Reusable functions:

- calculate_break_even
- calculate_financials
- simulate_consolidation
- commercial_economics
- evaluate_scenario_grid

Dashboard controls can consume business configuration,
scenario parameters, Parquet grids and decision tables.

## Validation

Total checks: 88
Passed: 88
Failed: 0

## Deliverables

- Baseline reconciliation
- Store consolidation models
- Pricing sensitivity
- Operating sensitivity
- Combined Parquet scenario grids
- Stress testing
- Decision matrix
- Break-even thresholds
- Interactive Plotly charts
- Reusable SQL
- Assumptions register
- Findings register
- Validation reports
- Export integrity manifest