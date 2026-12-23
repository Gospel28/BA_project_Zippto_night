"""Reusable business scenario simulation functions."""

from math import ceil, isfinite


def calculate_break_even(fixed_cost, variable_cm):

    if not all(isfinite(x) for x in (fixed_cost, variable_cm)):
        raise ValueError("Inputs must be finite.")

    if fixed_cost < 0:
        raise ValueError("Fixed cost cannot be negative.")

    if fixed_cost == 0:
        return 0

    if variable_cm <= 0:
        return None

    return ceil(fixed_cost / variable_cm)


def calculate_financials(
    orders,
    operating_stores,
    operating_nights,
    fixed_cost_per_store_night,
    variable_cm,
    additional_fixed_cost=0,
):

    inputs = [
        orders,
        operating_stores,
        operating_nights,
        fixed_cost_per_store_night,
        additional_fixed_cost,
    ]

    if not all(isfinite(x) and x >= 0 for x in inputs):
        raise ValueError("Invalid operating inputs.")

    if not isfinite(variable_cm):
        raise ValueError("Invalid variable contribution.")

    if not all(
        float(x).is_integer()
        for x in (operating_stores, operating_nights)
    ):
        raise ValueError("Stores and nights must be integers.")

    if orders > 0 and (
        operating_stores == 0 or operating_nights == 0
    ):
        raise ValueError("Orders require active operations.")

    store_nights = operating_stores * operating_nights

    fixed_cost = (
        store_nights * fixed_cost_per_store_night
        + additional_fixed_cost
    )

    variable_contribution = orders * variable_cm

    net_contribution = variable_contribution - fixed_cost

    break_even_orders = calculate_break_even(
        fixed_cost,
        variable_cm,
    )

    return {
        "orders": orders,
        "operating_stores": operating_stores,
        "operating_nights": operating_nights,
        "store_nights": store_nights,
        "variable_cm_per_order": variable_cm,
        "variable_contribution": variable_contribution,
        "fixed_cost": fixed_cost,
        "net_contribution": net_contribution,
        "net_cm_per_order": (
            net_contribution / orders if orders else None
        ),
        "required_variable_cm": (
            fixed_cost / orders if orders else None
        ),
        "break_even_orders": break_even_orders,
        "break_even_gap": (
            break_even_orders - orders
            if break_even_orders is not None
            else None
        ),
        "orders_per_store_night": (
            orders / store_nights if store_nights else None
        ),
        "break_even_orders_per_store_night": (
            break_even_orders / store_nights
            if store_nights and break_even_orders is not None
            else None
        ),
        "profitable": net_contribution > 0,
    }


def simulate_consolidation(
    baseline_orders,
    baseline_stores,
    operating_stores,
    retention,
    avoidable_fraction,
    operating_nights,
    fixed_cost_per_store_night,
    variable_cm,
    hours_per_night,
    peak_multiplier=1.0,
):

    if not 0 <= retention <= 1:
        raise ValueError("Invalid demand retention")

    if not 0 <= avoidable_fraction <= 1:
        raise ValueError("Invalid avoidable cost fraction")

    if not 0 <= operating_stores <= baseline_stores:
        raise ValueError("Invalid store configuration")

    if hours_per_night <= 0 or peak_multiplier < 0:
        raise ValueError("Invalid throughput inputs")

    if operating_stores == 0:
        retention = 0

    closed_stores = baseline_stores - operating_stores

    baseline_fixed = (
        baseline_stores
        * operating_nights
        * fixed_cost_per_store_night
    )

    savings = (
        closed_stores
        * operating_nights
        * fixed_cost_per_store_night
        * avoidable_fraction
    )

    residual_cost = (
        closed_stores
        * operating_nights
        * fixed_cost_per_store_night
        * (1 - avoidable_fraction)
    )

    orders = baseline_orders * retention

    result = calculate_financials(
        orders,
        operating_stores,
        operating_nights,
        fixed_cost_per_store_night,
        variable_cm,
        additional_fixed_cost=residual_cost,
    )

    baseline_net = (
        baseline_orders * variable_cm - baseline_fixed
    )

    hourly = (
        orders / (
            operating_stores
            * operating_nights
            * hours_per_night
        )
        if operating_stores else None
    )

    potential_cm = baseline_orders * variable_cm

    result.update({
        "baseline_orders": baseline_orders,
        "baseline_stores": baseline_stores,
        "closed_stores": closed_stores,
        "retention": retention,
        "avoidable_fraction": avoidable_fraction,
        "fixed_cost_savings": savings,
        "residual_fixed_cost": residual_cost,
        "baseline_net": baseline_net,
        "incremental_contribution": (
            result["net_contribution"] - baseline_net
        ),
        "orders_lost": baseline_orders - orders,
        "orders_per_store": (
            orders / operating_stores
            if operating_stores else None
        ),
        "required_hourly_throughput": hourly,
        "estimated_peak_hourly": (
            hourly * peak_multiplier
            if hourly is not None else None
        ),
        "break_even_retention": (
            result["fixed_cost"] / potential_cm
            if potential_cm > 0 and operating_stores
            else None
        ),
        "retention_to_match_baseline": (
            max(0, 1 - savings / potential_cm)
            if potential_cm > 0 and operating_stores
            else None
        ),
    })

    return result


def commercial_economics(
    baseline_orders,
    basket_value,
    existing_discount,
    delivery_fee,
    rider_cost,
    packaging_cost,
    merchandise_margin,
    additional_discount=0,
    basket_change=0,
    additional_delivery_cost=0,
    policy_factor=1,
    price_response=1,
    eligibility_factor=1,
    hours_retention=1,
    consolidation_retention=1,
    service_retention=1,
):

    values = [
        baseline_orders,
        basket_value,
        existing_discount,
        delivery_fee,
        rider_cost,
        packaging_cost,
        additional_discount,
        additional_delivery_cost,
        policy_factor,
        price_response,
    ]

    if not all(isfinite(x) and x >= 0 for x in values):
        raise ValueError("Invalid commercial inputs")

    for x in [
        merchandise_margin,
        eligibility_factor,
        hours_retention,
        consolidation_retention,
        service_retention,
    ]:
        if not 0 <= x <= 1:
            raise ValueError("Invalid fraction")

    if not isfinite(basket_change) or basket_change < -1:
        raise ValueError("Invalid basket change")

    adjusted_basket = basket_value * (1 + basket_change)

    discount = existing_discount + additional_discount

    if discount > adjusted_basket:
        raise ValueError("Discount exceeds basket")

    merchandise_cm = (
        adjusted_basket - discount
    ) * merchandise_margin

    variable_cm = (
        merchandise_cm
        + delivery_fee
        - rider_cost
        - packaging_cost
        - additional_delivery_cost
    )

    orders = (
        baseline_orders
        * policy_factor
        * price_response
        * eligibility_factor
        * hours_retention
        * consolidation_retention
        * service_retention
    )

    return {
        "orders": orders,
        "adjusted_basket": adjusted_basket,
        "total_discount": discount,
        "merchandise_cm": merchandise_cm,
        "variable_cm": variable_cm,
        "variable_contribution": orders * variable_cm,
    }

def evaluate_scenario_grid(df):

    import numpy as np

    result = df.copy()

    result["orders"] = (
        result["forecast_orders"]
        * result["policy_factor"]
        * result["price_response"]
        * result["retention"]
        * result["hours_retention"]
        * result["service_retention"]
    )

    result["adjusted_aov"] = (
        result["aov"] * (1 + result["basket_change"])
    )

    result["variable_cm"] = (
        (
            result["adjusted_aov"]
            - result["existing_discount"]
            - result["discount"]
        )
        * result["margin"]
        + result["fee"]
        - result["rider_cost"]
        - result["packaging"]
        - result["extra_cost"]
    )

    result["fixed_cost"] = (
        result["nights"]
        * result["fixed_rate"]
        * (
            result["stores"]
            + (
                result["baseline_stores"] - result["stores"]
            ) * (1 - result["avoidable"])
        )
    )

    result["variable_contribution"] = (
        result["orders"] * result["variable_cm"]
    )

    result["net_contribution"] = (
        result["variable_contribution"]
        - result["fixed_cost"]
    )

    result["net_cm"] = (
        result["net_contribution"]
        / result["orders"].replace(0, np.nan)
    )

    result["break_even_orders"] = np.ceil(
        result["fixed_cost"]
        / result["variable_cm"].where(
            result["variable_cm"] > 0
        )
    )

    result["break_even_gap"] = (
        result["break_even_orders"] - result["orders"]
    )

    result["hourly_orders"] = (
        result["orders"]
        / (
            result["stores"]
            * result["nights"]
            * result["hours"]
        ).replace(0, np.nan)
    )

    result["estimated_peak"] = (
        result["hourly_orders"] * result["peak_multiplier"]
    )

    result["above_p95"] = (
        result["estimated_peak"] > result["historical_p95"]
    )

    result["beyond_peak"] = (
        result["estimated_peak"] > result["historical_peak"]
    )

    result["profitable"] = result["net_contribution"] > 0

    result["incremental_contribution"] = (
        result["net_contribution"]
        - result["baseline_contribution"]
    )

    return result