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
):

    rows = []

    for city, count in zip(CITIES, sites, strict=True):

        r = base.loc[city]

        n = volume * r.orders / base.orders.sum()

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
            hours_retention=hours / 4,
        )

        plan = simulate_consolidation(
            policy["orders"],
            4,
            count,
            retain,
            avoid,
            days,
            rate,
            policy["variable_cm"],
            hours,
        )

        baseline = observed["net_contribution"]

        result = plan["net_contribution"]

        hourly = plan["required_hourly_throughput"]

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
            "p95_per_hour": r.p95 / 4,
            "exceeds_p95": hourly > r.p95 / 4,
        })

    return pd.DataFrame(rows)