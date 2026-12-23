"""Apply volume and unit cost assumptions to any service network."""
from math import ceil

def scenario(volume, unit_margin, sites, periods, fixed_cost, demand_change=0,
             retained_share=1, unit_change=0):
    if min(volume,sites,periods,fixed_cost)<0 or not 0<=retained_share<=1 or demand_change < -1:
        raise ValueError("Check volume, demand, retention and fixed costs")
    orders = volume*(1+demand_change)*retained_share if sites else 0
    unit = unit_margin+unit_change
    fixed = sites*periods*fixed_cost
    return dict(orders=orders, contribution=orders*unit-fixed, fixed=fixed,
                per_order=unit-fixed/orders if orders else None,
                break_even=ceil(fixed/unit) if unit>0 else None)
