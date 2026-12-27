# Can Zippto keep a ₹25 night fee?

Independent planning supplement • 28 nights • four cities • original v1.1 ZIP

**At ₹25 the 12-store plan needs another ₹33,311 in savings.** If Zippto can avoid 87.94% of the four closed stores' scheduled night costs rather than the assumed 75%, it can cover that gap, given no additional price-related demand loss. Verify lease, labour and operating commitments before treating savings as achievable. This is equivalent to ₹2.58 per remaining order. Do not count both savings twice.

## Trade-offs

| Assumed fee-related demand retained | Minimum fee at 75% cost avoidance | Minimum fee if up to 85% can be avoided |
|---|---:|---:|
| 100% | ₹27.60 | ₹25.60 |
| 98% | ₹28.90 | ₹26.90 |
| 95% | ₹31.00 | ₹28.90 |

The solver selected three stores per city for these cases. Fees are rounded up to the next feasible ₹0.10. These are conditional thresholds. Holding customer retention fixed while varying price is a sensitivity exercise. No customer acceptance curve has been estimated.

At ₹29, the Expected case gives +₹1,333 at 98% retention but −₹24,337 at 95%. Adding ₹2 of rider expenditure per order to the 98% case reduces contribution by about ₹25,361. At ₹25 and full fee retention, the other Expected assumptions still include loss of demand after consolidation and removal of the waiver. 'Full retention' refers only to the extra price step.

**Decision.** Keep ₹25 as the comparison. Measure demand at ₹29 and ₹35, separating price changes from store closures. Pre-specify acceptable service standards, reconcile actual costs, and avoid scaling on the basis of a near-zero expected surplus. At baseline cost avoidance, none of the tested changed plans achieves a positive floor across Expected and Moderate even with full fee retention. The alternative cost-avoidance frontier applies to Expected only.

## Reproduce

Use Python 3.11 with pandas, NumPy and SciPy (scipy.optimize.milp, HiGHS). Tested with pandas 2.2.3 and SciPy 1.17.0. Run inside this folder. Outputs overwrite the three CSVs here. The input ZIP is read locally and no row-level records are saved.

    python solve.py "D:\Downloads\1797833337810-zippto_night_owl_v1.1.zip"

- inputs.csv contains aggregate inputs. City order in configuration codes is Bengaluru, Gurugram, Hyderabad, Mumbai.
- results.csv contains 333 solves. Select a fee, fee retention, extra rider amount and final included case. Each solve chooses one allocation for all included cases. The floor is the smallest contribution across included cases. Columns for later scenarios are diagnostic only. The unit gap is the extra contribution per order required by that allocation with fixed volumes. The pilot_by_case rows alone apply the original varying ₹35 retentions.
- frontier.csv contains 84 solves. Each minimises the fee from ₹25 to ₹35, then the additional avoidable rupees at that fee. The savings cap is a fraction of scheduled costs at closed stores. A blank minimum means the threshold cannot be met in range. Retention below 100% at the ₹25 lower bound represents a standalone demand stress.

## Formulation and scope

One binary choice for each city and each count from 1 to 4. Each city selects exactly one count. Precompute each choice's orders and contribution by case. In model one, maximise continuous t subject to t being no greater than total contribution in each included case. In model two, use an integer fee increment in tenths, linearise the product with each binary choice using bounds 0–100, and constrain continuous additional savings by the closed-store cost pool. A ₹200,000 penalty per fee tick dominates the maximum ₹115,920 additional savings. Require nonnegative contribution. Both models are cross-checked against all 256 count allocations, including infeasibility checks.

The four reference cases use the reported network forecasts, scaled using city volumes 4,877 / 2,456 / 2,340 / 4,437. The rounded waiver adjustment is 6.944% times the assumed persistence. The original ₹35 pilot matches all four handover figures within ₹0.10. Model one uses 75% cost avoidance in Expected, Moderate and Cautious and 50% in Severe. Baseline rider expenditure is ₹58 plus the stated extra cost, with ₹7 packaging. Variable contribution uses historical city averages before fees. Current mixed-policy operations are outside the optimisation.

This is an independent reconstruction. The workload screen compares projected average nightly and busiest-hour orders per open store against each city's historical store-night and pooled store-hour P95, including empty hours. It assumes equal allocation and unchanged historical hourly shares. This differs from the dashboard screen and cannot verify physical capacity, travel times or coverage. The consolidation retention assumption is constant whenever any stores close in a city, which may favour aggressive closures. The model keeps all four hours, goods margins and packaging fixed. Actual staffing, contractual savings, route feasibility, and any relationship between price and demand remain unverified. No scenario probabilities or global commercial optimum are claimed.
