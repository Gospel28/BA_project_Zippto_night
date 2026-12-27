"""Optional pure Python adapter. Inputs must be produced by the validated engine.
Use only when volume, risk screen and fee-independent costs remain fixed as fee varies.
Never use this linear shortcut across changing demand assumptions.
"""
from itertools import product
from decimal import Decimal, ROUND_CEILING
from math import isfinite

def minimum_fee(evaluate_at_25, maximum_fee):
    """Callback accepts (B,G,H,M) store counts and returns
    (orders, contribution_at_25, passes_hourly_screen). Savings are FIXED at
    the user's selected level, not optimised up to a cap. Require explicit
    retention across the entire search, including 25 and 35.
    """
    ticks = Decimal(str(maximum_fee))*10
    if not ticks.is_finite() or ticks != ticks.to_integral_value() or not 250<=ticks<=600:
        raise ValueError('Choose a fee cap of ₹25–60 in ₹0.10 steps.')
    best=None
    positive=eligible=0
    for k in product(range(1,5),repeat=4):
        n,v,within=evaluate_at_25(k)
        if not isfinite(n) or not isfinite(v) or n<0:
            raise ValueError('Invalid plan result')
        if n==0: continue
        positive+=1
        if not within: continue
        eligible+=1
        orders=Decimal(str(n))
        margin=Decimal(str(v))
        delta=max(0,int((-10*margin/orders).to_integral_value(rounding=ROUND_CEILING)))
        value=margin+orders*delta/10
        candidate=(250+delta,-value,k)
        if best is None or candidate<best: best=candidate
    if not positive:return {'reason':'No projected deliveries'}
    if not eligible:return {'reason':'Every positive-volume plan exceeds historical peak workload'}
    tick,negative_value,k=best
    if tick>ticks:return {'reason':'No eligible plan breaks even within the fee cap'}
    return dict(fee=tick/10,stores=k,contribution=float(-negative_value))
