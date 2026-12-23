# Zippto Night Owl — Stage 7 Demand Forecasting

Run ID — 20261223_224932_770230

## Objective

Produce a four-week network and city-level forecast of
delivered night orders for 23 November to 20 December 2026.

## Historical inputs

- Historical period — 28 September to 22 November 2026
- Daily observations — 56
- Delivered night orders — 29,343
- Cities — 4
- Night-enabled stores — 16
- Night operating window — 00:00 to 04:00 IST

## Modelling

The forecasting module is stored at
src/zippto/forecasting.py.

Eleven candidate methods were evaluated through a
28-day chronological holdout and five expanding-window
seven-day validations.

The selected model is WMA 7.

The latest seven observations receive linearly increasing
weights from one to seven.

Forecast levels remain constant throughout the horizon.

## Model performance

- Holdout WAPE — 2.949%
- Holdout MAE — 15.038 orders
- Holdout RMSE — 20.503 orders
- Holdout volume error — minus 15 orders
- Mean rolling WAPE — 3.988%

## Forecast results

- Daily demand — 503.929
- Weekly demand — 3,527.500
- Four-week demand — 14,110
- Lower planning range — 13,208
- Upper planning range — 15,012

## City forecasts

- Bengaluru — 4,877 orders (34.56%)
- Gurugram — 2,456 orders (17.41%)
- Hyderabad — 2,340 orders (16.58%)
- Mumbai — 4,437 orders (31.45%)


## Economic interpretation

The equivalent four-week break-even requirement is
21,154 orders under unchanged observed
unit economics.

The expected demand shortfall is
7,044 orders.

Required incremental demand is
49.92%.

All evaluated candidate models remain below the
existing break-even requirement.

## Experimental interpretation

Historical promotional lift is retained as evidence.

The forecast does not impose incremental promotional
uplift or an assumed demand reduction from withdrawal.

Paid-delivery economics require explicit scenario analysis.

## Uncertainty methodology

Daily planning ranges use the 90th percentile of absolute
daily errors from seven-day rolling forecasts.

Weekly planning ranges use the largest observed absolute
seven-day aggregate forecast error.

Four-week planning ranges use the largest observed
absolute aggregate error across eight feasible overlapping
28-day validation windows.

These are empirical sensitivity ranges with uncalibrated
coverage.

## Limitations

- Short post-launch history.
- Overlapping temporal validation windows.
- No independent final test sample after model selection.
- No explicit holiday or external-event adjustments.
- Constant expected daily forecast level.
- City-level uncertainty exceeds network uncertainty.
- Delivered demand may be constrained by operating capacity.

## Reproduction

1. Use the existing project Python environment.
2. Open notebooks/09_demand_forecasting.ipynb.
3. Connect to data/database/zippto.duckdb in read-only mode.
4. Execute notebook cells sequentially.
5. Review validation reports and export manifest.

## Downstream use

The observed-policy forecast supports subsequent store,
pricing, operating-hour, rider and profitability assessments.