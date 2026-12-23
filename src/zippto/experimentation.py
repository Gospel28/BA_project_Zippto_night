"""
Reusable statistical functions for customer-level experiments.

Includes baseline balance diagnostics, treatment-effect
estimation, ratio inference, bootstrap resampling and
customer-level behavioural summaries.
"""

import numpy as np
import pandas as pd

from scipy import stats

from statsmodels.stats.proportion import (
    proportions_ztest,
    confint_proportions_2indep
)

CONFIDENCE_LEVEL = 0.95



def standardised_mean_difference(
    treatment_values,
    control_values
):

    x = np.asarray(treatment_values, dtype=float)
    y = np.asarray(control_values, dtype=float)

    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Non-finite values detected.")

    pooled_sd = np.sqrt(
        (
            np.var(x, ddof=1)
            + np.var(y, ddof=1)
        ) / 2
    )

    difference = np.mean(x) - np.mean(y)

    if pooled_sd == 0:
        return 0.0 if difference == 0 else np.nan

    return difference / pooled_sd


def classify_balance(smd):

    value = abs(smd)

    if not np.isfinite(value):
        return "Undefined - investigate"

    if value < 0.05:
        return "Very small imbalance"

    if value < 0.10:
        return "Small imbalance"

    if value < 0.20:
        return "Investigate"

    return "Potentially material imbalance"


def welch_comparison(
    treatment_values,
    control_values,
    confidence_level=0.95
):

    x = np.asarray(treatment_values, dtype=float)
    y = np.asarray(control_values, dtype=float)

    if len(x) < 2 or len(y) < 2:
        raise ValueError("Insufficient observations.")

    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Non-finite values detected.")

    nx = len(x)
    ny = len(y)

    mean_x = np.mean(x)
    mean_y = np.mean(y)

    var_x = np.var(x, ddof=1)
    var_y = np.var(y, ddof=1)

    difference = mean_x - mean_y

    component_x = var_x / nx
    component_y = var_y / ny

    standard_error = np.sqrt(
        component_x + component_y
    )

    if standard_error == 0:
        raise ValueError(
            "Both groups have zero variance."
        )

    degrees_of_freedom = (

        (component_x + component_y) ** 2

        / (

            component_x ** 2 / (nx - 1)
            + component_y ** 2 / (ny - 1)

        )

    )

    t_statistic = difference / standard_error

    p_value = 2 * stats.t.sf(
        abs(t_statistic),
        degrees_of_freedom
    )

    critical_value = stats.t.ppf(
        1 - (1 - confidence_level) / 2,
        degrees_of_freedom
    )

    margin_of_error = (
        critical_value * standard_error
    )

    return {

        "control_n": ny,
        "treatment_n": nx,

        "control_mean": mean_y,
        "treatment_mean": mean_x,

        "control_sd": np.sqrt(var_y),
        "treatment_sd": np.sqrt(var_x),

        "absolute_difference": difference,

        "standard_error": standard_error,

        "degrees_of_freedom": degrees_of_freedom,

        "t_statistic": t_statistic,

        "p_value": p_value,

        "ci_lower": difference - margin_of_error,

        "ci_upper": difference + margin_of_error,

        "smd": standardised_mean_difference(x, y)

    }


def relative_effect_pct(treatment_value, control_value):

    if control_value <= 0:
        return np.nan

    return (
        (treatment_value - control_value)
        / control_value * 100
    )


def proportion_comparison(
    treatment_values,
    control_values,
    alpha=0.05
):

    x = np.asarray(treatment_values, dtype=float)
    y = np.asarray(control_values, dtype=float)

    if not np.isin(x, [0, 1]).all():
        raise ValueError("Invalid treatment binary values.")

    if not np.isin(y, [0, 1]).all():
        raise ValueError("Invalid control binary values.")

    counts = np.array([
        int(x.sum()),
        int(y.sum())
    ])

    observations = np.array([
        len(x),
        len(y)
    ])

    z_stat, p_value = proportions_ztest(
        count=counts,
        nobs=observations,
        alternative="two-sided"
    )

    ci_lower, ci_upper = confint_proportions_2indep(

        count1=counts[0],
        nobs1=observations[0],

        count2=counts[1],
        nobs2=observations[1],

        method="newcomb",

        compare="diff",

        alpha=alpha

    )

    return {

        "control_value": y.mean(),

        "treatment_value": x.mean(),

        "absolute_difference": x.mean() - y.mean(),

        "relative_effect_pct": relative_effect_pct(
            x.mean(),
            y.mean()
        ),

        "test_statistic": z_stat,

        "p_value": p_value,

        "ci_lower": ci_lower,

        "ci_upper": ci_upper,

        "method": "Two-proportion z-test"

    }


def mean_comparison(
    treatment_values,
    control_values
):

    result = welch_comparison(
        treatment_values,
        control_values,
        confidence_level=CONFIDENCE_LEVEL
    )

    return {

        "control_value": result["control_mean"],

        "treatment_value": result["treatment_mean"],

        "absolute_difference": result["absolute_difference"],

        "relative_effect_pct": relative_effect_pct(
            result["treatment_mean"],
            result["control_mean"]
        ),

        "test_statistic": result["t_statistic"],

        "p_value": result["p_value"],

        "ci_lower": result["ci_lower"],

        "ci_upper": result["ci_upper"],

        "method": "Welch t-test"

    }


def ratio_of_sums(df, numerator, denominator):

    denominator_total = df[denominator].sum()

    if denominator_total == 0:
        return np.nan

    return (

        df[numerator].sum()

        / denominator_total

    )


def ratio_linearisation(
    dataframe,
    numerator,
    denominator
):

    y = dataframe[numerator].to_numpy(dtype=float)

    x = dataframe[denominator].to_numpy(dtype=float)

    if not np.isfinite(y).all() or not np.isfinite(x).all():
        raise ValueError("Non-finite ratio inputs.")

    if x.mean() <= 0:
        raise ValueError("Invalid ratio denominator.")

    ratio = y.sum() / x.sum()

    linearised = (

        y - ratio * x

    ) / x.mean()

    variance = (

        np.var(linearised, ddof=1)

        / len(dataframe)

    )

    return ratio, variance


def ratio_comparison(
    treatment_data,
    control_data,
    numerator,
    denominator,
    alpha=0.05
):

    treatment_ratio, treatment_variance = (
        ratio_linearisation(
            treatment_data,
            numerator,
            denominator
        )
    )

    control_ratio, control_variance = (
        ratio_linearisation(
            control_data,
            numerator,
            denominator
        )
    )

    difference = treatment_ratio - control_ratio

    standard_error = np.sqrt(

        treatment_variance + control_variance

    )

    if standard_error <= 1e-12:

        raise ValueError(
            "Ratio has effectively zero sampling variance."
        )

    z_statistic = difference / standard_error

    p_value = 2 * stats.norm.sf(
        abs(z_statistic)
    )

    critical_value = stats.norm.ppf(
        1 - alpha / 2
    )

    return {

        "control_value": control_ratio,

        "treatment_value": treatment_ratio,

        "absolute_difference": difference,

        "relative_effect_pct": relative_effect_pct(
            treatment_ratio,
            control_ratio
        ),

        "standard_error": standard_error,

        "test_statistic": z_statistic,

        "p_value": p_value,

        "ci_lower": (
            difference - critical_value * standard_error
        ),

        "ci_upper": (
            difference + critical_value * standard_error
        ),

        "method": "Customer-level delta method"

    }


def customer_bootstrap(

    dataframe,

    mean_metrics,

    ratio_metrics,

    n_bootstrap=5000,

    batch_size=40,

    seed=42

):

    rng = np.random.default_rng(seed)

    required_columns = list(

        dict.fromkeys(

            list(mean_metrics)

            + [

                column

                for pair in ratio_metrics.values()

                for column in pair

            ]

        )

    )

    matrix = dataframe[
        required_columns
    ].to_numpy(dtype=np.float64)

    if not np.isfinite(matrix).all():
        raise ValueError("Invalid bootstrap inputs.")

    n = len(matrix)

    column_positions = {

        column: position

        for position, column in enumerate(required_columns)

    }

    output = {

        metric: np.empty(n_bootstrap)

        for metric in (

            list(mean_metrics)

            + list(ratio_metrics.keys())

        )

    }

    for start in range(0, n_bootstrap, batch_size):

        stop = min(
            start + batch_size,
            n_bootstrap
        )

        current_size = stop - start

        # Each row contains customer resampling frequencies

        weights = rng.multinomial(

            n,

            np.full(n, 1 / n),

            size=current_size

        )

        totals = np.einsum(

            "bi,ij->bj",

            weights,

            matrix,

            optimize=False

        )

        for metric in mean_metrics:

            position = column_positions[metric]

            output[metric][start:stop] = (

                totals[:, position] / n

            )

        for metric, pair in ratio_metrics.items():

            numerator, denominator = pair

            numerator_values = totals[
                :, column_positions[numerator]
            ]

            denominator_values = totals[
                :, column_positions[denominator]
            ]

            if np.any(denominator_values <= 0):

                raise ValueError(
                    f"Invalid bootstrap denominator: {metric}"
                )

            output[metric][start:stop] = (

                numerator_values / denominator_values

            )

    return pd.DataFrame(output)


def calculate_itt_metrics(
    control_data,
    treatment_data,
    metrics
):

    results = []

    for metric, description in metrics.items():

        control_mean = control_data[metric].mean()

        treatment_mean = treatment_data[metric].mean()

        difference = treatment_mean - control_mean

        relative_effect = (

            difference / control_mean * 100

            if control_mean > 0

            else np.nan

        )

        results.append({

            "metric": metric,

            "description": description,

            "control_n": len(control_data),

            "treatment_n": len(treatment_data),

            "control_mean": control_mean,

            "treatment_mean": treatment_mean,

            "absolute_difference": difference,

            "relative_effect_pct": relative_effect

        })

    return pd.DataFrame(results)


def summarise_daytime_behaviour(data, groups):

    return (

        data.groupby(groups, as_index=False)

        .agg(

            customers=("customer_id", "size"),

            pre_day_orders=("pre_day_orders", "mean"),

            post_day_orders=("day_orders", "mean"),

            day_order_change=("day_order_change", "mean"),

            pre_day_gmv=("pre_day_gmv", "mean"),

            post_day_gmv=("day_gmv", "mean"),

            day_gmv_change=("day_gmv_change", "mean"),

            pre_day_conversion=("pre_day_buyer", "mean"),

            post_day_conversion=("day_buyer", "mean"),

            night_orders=("night_orders", "mean"),

            total_orders=("total_orders", "mean"),

            day_contribution=(
                "day_variable_contribution", "mean"
            ),

            night_contribution=(
                "night_variable_contribution", "mean"
            ),

            total_contribution=(
                "total_variable_contribution", "mean"
            )

        )

    )
