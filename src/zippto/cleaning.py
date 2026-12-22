import pandas as pd

from decimal import Decimal, InvalidOperation


def parse_decimal(value):

    """Convert a populated monetary value into a finite Decimal."""

    if pd.isna(value):
        return pd.NA

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return pd.NA

        return number

    except InvalidOperation:
        return pd.NA

def convert_column_dtype(series, expected_dtype):

    """Convert a Series according to its expected data type."""

    if expected_dtype == "String":
        return series.astype("string")

    if expected_dtype == "Timestamp":
        return series.copy()

    values = series.replace("", pd.NA)

    if expected_dtype == "Integer":

        numeric = pd.to_numeric(
            values,
            errors="coerce"
        )

        numeric = numeric.where(numeric.mod(1).eq(0))

        return numeric.astype("Int64")

    elif expected_dtype == "Decimal":

        return values.apply(parse_decimal)

    elif expected_dtype == "Boolean":

        boolean_mapping = {
            "true": True,
            "false": False
        }

        return (
            values.astype("string")
            .str.strip()
            .str.lower()
            .map(boolean_mapping)
            .astype("boolean")
        )

    elif expected_dtype == "Date":

        return pd.to_datetime(
            values,
            format="%Y-%m-%d",
            errors="coerce"
        )

    else:

        raise ValueError(
            f"Unsupported data type: {expected_dtype}"
        )

def standardise_categories(series, mapping):

    """Standardise categorical values using a supplied mapping."""

    normalised = (
        series.astype("string")
        .str.strip()
        .str.casefold()
    )

    standardised = normalised.map(mapping)

    return standardised.astype("string")

def normalise_timestamps(
    timestamps,
    sources,
    source_rules,
    target_timezone
):

    """Normalise timestamps using source-specific rules."""

    result = pd.Series(
        pd.NaT,
        index=timestamps.index,
        dtype=f"datetime64[ns, {target_timezone}]"
    )

    for source, rule in source_rules.items():

        mask = sources.eq(source)

        parsed = pd.to_datetime(
            timestamps.loc[mask],
            format=rule["format"],
            errors="coerce"
        )

        parsed = parsed.dt.tz_localize(
            rule["timezone"]
        )

        result.loc[mask] = (
            parsed.dt.tz_convert(target_timezone)
            .astype(result.dtype)
        )

    return result