"""Local CSV snapshots for Zippto notebook 05. No database or network access."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import hashlib
import json
import pandas as pd

# Explicit names prevent exporting unrelated notebook variables.
GROUPS = {
    "demand": (
        "aov_decomposition",
        "business_metric_changes",
        "business_overview",
        "business_overview_display",
        "city_business_summary",
        "city_coverage",
        "city_daytime_changes",
        "city_demand",
        "city_frequency",
        "city_hour_matrix",
        "city_night_changes",
        "city_night_hour",
        "city_night_ranking",
        "city_weekend_changes",
        "daily_business_changes",
        "daily_demand",
        "daily_launch_comparison",
        "daily_trend",
        "day_of_week_demand",
        "daytime_weekday_changes",
        "daytype_growth",
        "demand_variability",
        "early_morning_activity",
        "evening_demand",
        "growth_decomposition",
        "hourly_comparison",
        "hourly_demand",
        "launch_comparison",
        "night_adoption",
        "night_four_week_changes",
        "night_four_week_summary",
        "night_gmv_decomposition",
        "night_heatmap_data",
        "night_heatmap_index",
        "night_hour_changes",
        "night_hour_concentration",
        "night_order_decomposition",
        "night_weekday",
        "night_weekday_hour",
        "weekday_weekend",
        "weekly_demand",
        "weekly_growth",
        "weekly_night",
    ),
    "customers": (
        "adoption_daytime_change",
        "basket_bands",
        "basket_distribution",
        "basket_distribution_change",
        "basket_time_comparison",
        "cohort_matrix",
        "concentration_curve",
        "customer_concentration",
        "customer_daytime_transitions",
        "customer_growth_decomposition",
        "customer_overview",
        "customer_transitions",
        "delivery_fee_distribution",
        "frequency_distribution",
        "frequency_stats",
        "night_cohort",
        "night_decline_decomposition",
        "night_intensity",
        "night_repeat",
        "night_retention",
        "night_retention_kpi",
        "promo_codes",
        "promotion_summary",
        "purchasing_segments",
        "repeat_customers",
        "transition_matrix",
        "transition_matrix_data",
    ),
    "operations": (
        "cancellation_summary",
        "city_delivery",
        "city_rider_summary",
        "city_rider_workload",
        "delivery_benchmarks",
        "delivery_performance",
        "night_cancellations",
        "night_delivery_hour",
        "night_refunds",
        "night_service_change",
        "operational_outcomes",
        "operational_rates",
        "refund_summary",
        "rider_activity",
        "rider_city_alignment",
        "rider_workload",
        "rider_workload_distribution",
        "store_night_overview",
        "store_night_performance",
        "store_nights",
        "store_overview",
    ),
    "relationships": (
        "basket_refund_comparison",
        "basket_refunds",
        "delay_refunds",
        "demand_variance",
        "incentive_interaction",
        "refund_standardisation",
        "service_retention",
        "store_correlations",
        "workload_quality",
    ),
    "support": (
        "basket_summary",
        "city_change_plot",
        "cohort_plot",
        "data",
        "growth_data",
        "night_periods",
        "night_transition_summary",
        "period_data",
        "period_summary",
        "post_basket_distribution",
        "post_launch_daily",
    ),
}

def _flat_table(frame):
    """Give pivot levels and meaningful row labels ordinary CSV headers."""
    table = frame.copy()
    idx = table.index
    implicit = isinstance(idx, pd.RangeIndex) and idx.name is None and idx.equals(pd.RangeIndex(len(idx)))
    headers = []
    for key in table.columns:
        if isinstance(key, tuple):
            headers.append("__".join(map(str, key)))
        elif table.columns.name in ("order_hour", "week_offset"):
            headers.append(f"{table.columns.name}_{key}")
        else:
            headers.append(str(key))
    table.columns = headers
    labels = []
    if not implicit:
        labels = [str(n) if n is not None else f"row_label_{i}"
                  for i, n in enumerate(idx.names)]
        table.index = idx.set_names(labels)
        table = table.reset_index()
    if not table.columns.is_unique:
        raise ValueError("Duplicate flattened headers")
    return table, labels


def _write_checked(table, path):
    """Verify headers, row count and serialised cell text, including blank fields."""
    from io import StringIO
    path.parent.mkdir(parents=True, exist_ok=True)
    marker = "__ZIP_PTO_MISSING__"
    content = table.to_csv(index=False, na_rep=marker, lineterminator="\n")
    if content.count(marker) != int(table.isna().sum().sum()):
        raise ValueError(f"Reserved missing-value marker found in {path.name}")
    expected = list(csv.reader(StringIO(content, newline="")))
    path.write_bytes(content.encode("utf-8-sig"))
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        actual = list(csv.reader(stream))
    if (expected != actual or len(actual) != len(table)+1
            or actual[0] != list(table.columns)
            or any(len(row) != len(table.columns) for row in actual)):
        raise ValueError(f"CSV verification failed for {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_eda(namespace, project_root):
    """Save all available listed frames. Return the dated folder and inventory."""
    root = Path(project_root) / "reports" / "eda"
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
    records = []
    with TemporaryDirectory(dir=root) as staging:
        work = Path(staging) / "snapshot"
        work.mkdir()
        for group, names in GROUPS.items():
            for name in names:
                frame = namespace.get(name)
                record = dict(group=group, dataframe=name, status="missing")
                if isinstance(frame, pd.DataFrame):
                    table, labels = _flat_table(frame)
                    relative = f"{group}/{name}.csv"
                    digest = _write_checked(table, work / relative)
                    record.update(status="saved", file=relative, rows=len(frame),
                                  source_columns=len(frame.columns),
                                  csv_columns=len(table.columns),
                                  index_fields=json.dumps(labels),
                                  column_levels=json.dumps(frame.columns.names, default=str),
                                  original_columns=json.dumps(frame.columns.tolist(), default=str),
                                  csv_dtypes=json.dumps(table.dtypes.astype(str).to_dict()),
                                  sha256=digest)
                records.append(record)
        manifest = pd.DataFrame(records)
        if not manifest.status.eq("saved").any():
            raise RuntimeError("No listed DataFrames found. Run from the active EDA kernel.")
        _write_checked(manifest, work / "export_manifest.csv")
        destination = root / stamp
        if destination.exists():
            raise FileExistsError(destination)
        work.rename(destination)
    return destination, manifest


def load_eda(snapshot, name):
    """Read a flat result, checking its checksum and restoring missing markers."""
    folder = Path(snapshot)
    manifest = pd.read_csv(folder / "export_manifest.csv", keep_default_na=False)
    matches = manifest.loc[(manifest.dataframe == name) & (manifest.status == "saved")]
    if len(matches) != 1:
        raise KeyError(f"No unique saved result for {name}")
    record = matches.iloc[0]
    path = (folder / record.file).resolve()
    if folder.resolve() not in path.parents:
        raise ValueError("Unexpected path outside snapshot")
    if hashlib.sha256(path.read_bytes()).hexdigest() != record.sha256:
        raise ValueError(f"CSV changed after export: {name}")
    return pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False,
                       na_values=["__ZIP_PTO_MISSING__"], float_precision="round_trip")
