
"""Reusable univariate demand forecasting utilities."""

import warnings

import numpy as np
import pandas as pd

from statsmodels.tsa.holtwinters import (
    SimpleExpSmoothing,
    Holt,
    ExponentialSmoothing
)


def validate_series(series):

    values = np.asarray(series, dtype=float)

    if values.ndim != 1:
        raise ValueError("Expected one-dimensional series.")

    if len(values) == 0:
        raise ValueError("Empty series.")

    if not np.isfinite(values).all():
        raise ValueError("Non-finite observations detected.")

    return values


def historical_mean(series, horizon):

    values = validate_series(series)

    return np.repeat(values.mean(), horizon)


def naive_forecast(series, horizon):

    values = validate_series(series)

    return np.repeat(values[-1], horizon)


def seasonal_naive(series, horizon, season=7):

    values = validate_series(series)

    if len(values) < season:
        raise ValueError("Insufficient seasonal history.")

    return np.resize(values[-season:], horizon)


def moving_average(series, horizon, window=7):

    values = validate_series(series)

    if len(values) < window:
        raise ValueError("Insufficient moving-average history.")

    return np.repeat(
        values[-window:].mean(),
        horizon
    )


def weighted_moving_average(series, horizon, window=7):

    values = validate_series(series)

    if len(values) < window:
        raise ValueError("Insufficient weighted history.")

    weights = np.arange(1, window + 1)

    level = np.average(
        values[-window:],
        weights=weights
    )

    return np.repeat(level, horizon)


def simple_exponential(series, horizon):

    values = validate_series(series)

    fitted = SimpleExpSmoothing(
        values,
        initialization_method="estimated"
    ).fit(optimized=True)

    return np.asarray(fitted.forecast(horizon))


def damped_holt(series, horizon):

    values = validate_series(series)

    fitted = Holt(
        values,
        damped_trend=True,
        initialization_method="estimated"
    ).fit(optimized=True)

    return np.asarray(fitted.forecast(horizon))


def seasonal_exponential(series, horizon, season=7):

    values = validate_series(series)

    if len(values) < 2 * season:
        raise ValueError("At least two seasonal cycles required.")

    fitted = ExponentialSmoothing(
        values,
        trend=None,
        seasonal="add",
        seasonal_periods=season,
        initialization_method="estimated"
    ).fit(optimized=True)

    return np.asarray(fitted.forecast(horizon))


def forecast_metrics(actual, predicted):

    actual = validate_series(actual)
    predicted = validate_series(predicted)

    if len(actual) != len(predicted):
        raise ValueError("Actual and forecast lengths differ.")

    error = predicted - actual

    denominator = np.abs(actual).sum()

    return {
        "mae": np.abs(error).mean(),
        "rmse": np.sqrt(np.mean(error ** 2)),
        "wape_pct": (
            np.abs(error).sum() / denominator * 100
            if denominator else np.nan
        ),
        "bias": error.mean(),
        "bias_pct": (
            error.sum() / denominator * 100
            if denominator else np.nan
        ),
        "actual_total": actual.sum(),
        "forecast_total": predicted.sum(),
        "volume_error": error.sum(),
        "absolute_volume_error": abs(error.sum())
    }


def candidate_models(season=7):

    return {
        "Historical Mean": historical_mean,

        "Naive": naive_forecast,

        "Seasonal Naive": (
            lambda y, h: seasonal_naive(y, h, season)
        ),

        "MA 7": lambda y, h: moving_average(y, h, 7),

        "MA 14": lambda y, h: moving_average(y, h, 14),

        "MA 21": lambda y, h: moving_average(y, h, 21),

        "WMA 7": (
            lambda y, h: weighted_moving_average(y, h, 7)
        ),

        "WMA 14": (
            lambda y, h: weighted_moving_average(y, h, 14)
        ),

        "SES": simple_exponential,

        "Holt Damped": damped_holt,

        "Seasonal ETS": (
            lambda y, h: seasonal_exponential(y, h, season)
        )
    }


def evaluate_origin(series, train_size, horizon, models):

    if train_size <= 0 or horizon <= 0:
        raise ValueError("Invalid training size or horizon.")

    if train_size + horizon > len(series):
        raise ValueError("Insufficient test observations.")

    train = series.iloc[:train_size].copy()
    test = series.iloc[train_size:train_size + horizon].copy()

    results = []
    predictions = []
    issues = []

    for name, model in models.items():

        try:

            with warnings.catch_warnings(record=True) as caught:

                warnings.simplefilter("always")

                forecast = np.asarray(
                    model(train, horizon),
                    dtype=float
                )

            for warning in caught:

                issues.append({
                    "model": name,
                    "train_size": train_size,
                    "horizon": horizon,
                    "type": warning.category.__name__,
                    "message": str(warning.message)
                })

            if forecast.shape != (horizon,):
                raise ValueError("Incorrect forecast shape.")

            if not np.isfinite(forecast).all():
                raise ValueError("Non-finite forecast.")

            forecast = np.maximum(forecast, 0)

            metrics = forecast_metrics(
                test.to_numpy(),
                forecast
            )

            results.append({
                "model": name,
                "train_size": train_size,
                "horizon": horizon,
                "train_end": train.index[-1],
                "test_start": test.index[0],
                "test_end": test.index[-1],
                **metrics
            })

            for step, (date, actual, predicted) in enumerate(
                zip(test.index, test.to_numpy(), forecast),
                start=1
            ):

                predictions.append({
                    "model": name,
                    "train_size": train_size,
                    "horizon": horizon,
                    "origin": train.index[-1],
                    "date": date,
                    "step": step,
                    "actual": actual,
                    "forecast": predicted,
                    "error": predicted - actual,
                    "absolute_error": abs(predicted - actual)
                })

        except Exception as exc:

            issues.append({
                "model": name,
                "train_size": train_size,
                "horizon": horizon,
                "type": "ERROR",
                "message": str(exc)
            })

    return (
        pd.DataFrame(results),
        pd.DataFrame(predictions),
        pd.DataFrame(
            issues,
            columns=[
                "model", "train_size", "horizon",
                "type", "message"
            ]
        )
    )


def rolling_backtest(
    series,
    models,
    initial_train=21,
    horizon=7,
    step=7
):

    if min(initial_train, horizon, step) <= 0:
        raise ValueError("Invalid rolling configuration.")

    origins = range(
        initial_train,
        len(series) - horizon + 1,
        step
    )

    outputs = [
        evaluate_origin(
            series,
            origin,
            horizon,
            models
        )
        for origin in origins
    ]

    if not outputs:
        raise ValueError("No feasible rolling origins.")

    return tuple(
        pd.concat(
            [output[i] for output in outputs],
            ignore_index=True
        )
        for i in range(3)
    )
