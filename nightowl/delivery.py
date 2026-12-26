"""Recorded delivery times: loads the aggregated exports and tests whether groups really differ.

The exports come from nightowl/build_operations.py and are reconciled there with Stage 2. No calculation here is a
forecast, and nothing here explains why an order was late: the data records delivery times, not causes.
"""
from functools import lru_cache

import numpy as np
import pandas as pd

from .data import KEY, OUT

Z = 1.959964          # 95% interval
LEVEL = .05


@lru_cache(maxsize=3)
def _read(name):
    return pd.read_parquet(OUT.with_name(f'delivery_{name}.parquet'))


def summary(city, band, wk, arm):
    """Delivery measures for one dashboard selection."""
    return _read('summary').set_index(KEY).loc[(city, band, wk, arm)]


def shape(city, band):
    """Orders by minutes before (−) or after (+) the promised time, all weeks and both groups."""
    d = _read('shape')
    return d[(d.city == city) & (d.band == band)].sort_values('gap')


def groups(level, city, band):
    """level: 'store', 'hour' or 'workload'. All weeks and both groups. Stores of every city when city is All."""
    d = _read('groups')
    d = d[(d.level == level) & ((d.city == city) if city != 'All' or level != 'store' else True)]
    d = d[d.band == band] if band != 'All' or level == 'store' else d
    if level == 'hour':
        return d.assign(order=d.name.astype(int)).sort_values('order')
    return d.sort_values(['city', 'name'])


def with_interval(d):
    """On-time share with a 95% Wilson interval. d needs orders and late."""
    n, p = d.orders, 1 - d.late / d.orders
    centre = (p + Z**2 / (2 * n)) / (1 + Z**2 / n)
    half = Z * (p * (1 - p) / n + Z**2 / (4 * n**2)) ** .5 / (1 + Z**2 / n)
    return d.assign(share=p, low=centre - half, high=centre + half)


def _p_value(late, orders):
    """The p-value of scipy.stats.chi2_contingency on late and on-time orders, without loading scipy.stats (about 1 s of start-up).

    verify_priority5.py compares the two for every selection on the page.
    """
    from scipy.special import chdtrc
    late_all, n = late.sum(), orders.sum()
    stat = 0
    for seen, total in ((late, late_all), (orders - late, n - late_all)):
        due = orders * total / n
        gap = abs(seen - due)
        if len(orders) == 2:                               # Yates correction for a 2 × 2 table, as in scipy
            gap = gap - np.minimum(.5, gap)
        stat += (gap ** 2 / due).sum()
    return float(chdtrc(len(orders) - 1, stat))


def compare(d):
    """Chi-square test of equal on-time shares. Returns lowest, highest, gap in points, p and whether it is reliable."""
    share = 1 - d.late / d.orders
    p = _p_value(d.late.to_numpy(float), d.orders.to_numpy(float))
    return {'lowest': share.idxmin(), 'highest': share.idxmax(), 'low': share.min(), 'high': share.max(),
            'gap': 100 * (share.max() - share.min()), 'p': p, 'reliable': p < LEVEL}
