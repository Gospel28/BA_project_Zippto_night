import pandas as pd

from zippto.simulation import (
    calculate_financials,
    commercial_economics,
    simulate_consolidation,
)


CITIES = [
    "Bengaluru",
    "Gurugram",
    "Hyderabad",
    "Mumbai",
]


PRESETS = {
    "Observed policy": ("4444", None),
    "Universal free delivery": ("4444", 0),
    "Universal paid delivery": ("4444", 25),
    "3333 stores with ₹35 fee": ("3333", 35),
    "3223 stores with ₹35 fee": ("3223", 35),
}


def simulate(
    base,
    sites,
    fee,
    volume,
    days,
    retain=1,
    basket=1,
    discount=0,
    rider=0,
    hours=4,
    avoid=1,
    *,
    city_demand=None,
    policy_factor=1,
    price_response=1,
    service_retention=1,
    extra_cost=0,
    hours_retention=None,
    throughput=None,
):
    """City results for one plan. Every keyword-only input is neutral by default.

    Stage 8 assumptions are supplied by nightowl.scenario, never set here.
    retain: one share for all cities, or a dict by city.
    city_demand: demand split by city (default: recorded night orders).
    hours_retention: share of night orders by city (default: hours / 4).
    throughput: peak_multiplier, p95 and highest by city (default: daily average screen).
    The baseline uses the same demand with 16 stores and today's fees, and ignores all plan inputs.
    """

    rows = []

    split = (
        base.orders if city_demand is None
        else pd.Series(city_demand)
    )

    for city, count in zip(CITIES, sites, strict=True):

        r = base.loc[city]

        n = volume * split[city] / split[CITIES].sum()

        rate = r.fixed / (4 * 56)

        observed = calculate_financials(
            n,
            4,
            days,
            rate,
            (r.cm + r.fixed) / r.orders,
        )

        policy = commercial_economics(
            baseline_orders=n,
            basket_value=r.aov,
            existing_discount=r.discounts / r.orders,
            delivery_fee=(
                r.fees / r.orders
                if fee is None else fee
            ),
            rider_cost=r.riders / r.orders + rider,
            packaging_cost=r.packaging / r.orders,
            merchandise_margin=0.22,
            additional_discount=discount,
            basket_change=basket - 1,
            additional_delivery_cost=extra_cost,
            policy_factor=policy_factor,
            price_response=price_response,
            hours_retention=(
                hours / 4 if hours_retention is None
                else hours_retention[city]
            ),
            service_retention=service_retention,
        )

        screen = throughput[city] if throughput else None

        plan = simulate_consolidation(
            policy["orders"],
            4,
            count,
            retain[city] if isinstance(retain, dict) else retain,
            avoid,
            days,
            rate,
            policy["variable_cm"],
            hours,
            screen["peak_multiplier"] if screen else 1.0,
        )

        baseline = observed["net_contribution"]

        result = plan["net_contribution"]

        hourly = plan["required_hourly_throughput"]

        usual = screen["p95"] if screen else r.p95 / 4

        busiest = plan["estimated_peak_hourly"]

        rows.append({
            "city": city,
            "stores": count,
            "orders": plan["orders"],
            "baseline": baseline,
            "scenario": result,
            "improvement": result - baseline,
            "fixed": plan["fixed_cost"],
            "variable": plan["variable_contribution"],
            "orders_per_store_hour": hourly,
            "p95_per_hour": usual,
            "exceeds_p95": busiest > usual,
            **({
                "busiest_hour": busiest,
                "highest_recorded": screen["highest"],
                "beyond_peak": busiest > screen["highest"],
            } if screen else {}),
        })

    return pd.DataFrame(rows)