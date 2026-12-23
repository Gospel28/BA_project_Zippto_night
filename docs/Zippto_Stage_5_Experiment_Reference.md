# Zippto Night Owl — Experiment Evaluation

## Scope

Stage 5 and the experimental daytime behaviour component
of Stage 6.

Run ID — 20261223_204917_844542

Notebook — notebooks/08_experiment_analysis.ipynb

Reusable module — src/zippto/experimentation.py

## Experimental design

The experimental unit is the assigned customer.

- Assigned customers — 42,000
- Control customers — 20,902
- Free-delivery customers — 21,098
- Experiment duration — 56 days
- Launch — 28 September 2026
- Closing date — 22 November 2026
- Night window — 00:00 to 04:00 IST, excluding 04:00
- Bootstrap replications — 5,000
- Random seed — 42

All customers were retained using Intent-to-Treat analysis.

## Experiment integrity

The SRM p-value under assumed equal allocation was
0.338879.

The city independence p-value was 0.492489.

Cramér's V was 0.007569.

Maximum absolute behavioural SMD was
0.030584.

Pre-launch participation showed a small statistically
significant imbalance.

Baseline-adjusted regression was included as sensitivity
analysis.

Observed fee-policy implementation was complete among
delivered night orders.

## Statistical methods

- Pearson chi-square allocation and association tests.
- Standardised mean differences.
- Welch independent customer-level comparisons.
- Two-proportion z-tests and Newcombe confidence intervals.
- Customer-level ratio linearisation.
- Customer-level percentile bootstrap.
- Holm family-wise error correction.
- HC3 robust regression sensitivity analysis.
- Customer-level early-late contrasts and weekly slopes.

The primary outcome was chosen after descriptive analysis
and before formal inference.

Individual 95% confidence intervals are reported separately
from multiplicity-adjusted significance decisions.

## Primary result

Night orders per assigned customer increased by
14.8550%.

The absolute difference was
0.096577.

The individual confidence interval was
[0.066960,
0.126193].

## Incremental economics

- Incremental night orders — 2,037.57
- Incremental GMV — ₹982,563.40
- Delivery fees sacrificed — ₹342,910.63
- Incremental rider expense — ₹118,179.33
- Incremental packaging expense — ₹14,263.02
- Incremental night contribution — ₹-263,247.90
- Cost per incremental order — ₹129.20

Bootstrap cost interval — ₹86.77 to ₹213.60.

## Novelty and persistence

The weekly treatment effect weakened significantly.

The Week 1 order lift was
36.57%.

The Week 8 order lift was
-0.03%.

The observed pattern is consistent with promotional novelty.
No post-incentive observation period is available.

## Policy comparison

Universal paid-delivery night contribution was estimated
at ₹-368,265.53.

Universal free-delivery night contribution was estimated
at ₹-892,315.77.

Both policies assume unchanged shared fixed expenditure of
₹2,060,800.00.

These are eight-week static policy comparisons.

## Daytime behaviour

The randomised daytime order difference was
0.032630.

No statistically detectable daytime order displacement
was established.

Daytime GMV change was significantly higher in treatment.

Daytime participation change was significantly lower
relative to control, although baseline participation differed.

Night buyer comparisons remain observational.

## Limitations

- Equal assignment probability is an assumed design parameter.
- Assignment timestamp timezone convention requires confirmation.
- Customer-level independence is assumed.
- Shared operational capacity may create spillover effects.
- Conditional outcomes may reflect changing buyer composition.
- Universal rollout may alter operational conditions.
- No durable habit formation claim is supported.
- Operating economics follow the Stage 3 contribution definition.
- Separate refund sensitivities remain documented in Stage 3.
- Overall contribution inference is sensitive to adjustment.

## Recommendation

Retain paid delivery as the reference policy.

Investigate targeted promotional designs and cost reduction
opportunities through subsequent analysis.

Avoid assuming universal free delivery is sustainable under
current operating economics.

## Analytical evidence

Results directory — reports/experiment/20261223_204917_844542/

Principal tables:

- 22_itt_statistical_inference.csv
- 23_ratio_statistical_inference.csv
- 26_bootstrap_confidence_intervals.csv
- 27_baseline_adjusted_inference.csv
- 31_statistical_decision_table.csv
- 35_weekly_decision_table.csv
- 37_treatment_effect_decay.csv
- 39_incremental_economics.csv
- 41_incremental_order_cost_uncertainty.csv
- 43_universal_policy_comparison.csv
- 44_universal_policy_uncertainty.csv
- 50_cannibalisation_evidence.csv

Validation results are maintained in the validation directory.
