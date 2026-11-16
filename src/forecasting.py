"""Seasonal-naive forecasting with explicit time boundaries and no file access."""

import numpy as np
import pandas as pd

KEYS = ["item_id", "store_id", "date", "d"]
SERIES = ["item_id", "store_id"]
DAILY_KEY = SERIES + ["day_number"]
ANCHOR = pd.Timestamp("2011-01-28")
HORIZON = 28
SEASON = 7


def prepare_series(frame: pd.DataFrame, with_units: bool = True) -> pd.DataFrame:
    """Keep only the target/key contract; fail on gaps instead of filling zeros."""
    result = frame[KEYS + (["units_sold"] if with_units else [])].copy()
    if result.empty or result[KEYS].isna().any().any():
        raise ValueError("Empty series or missing keys")
    if not result.d.str.fullmatch(r"d_[1-9]\d*").all():
        raise ValueError("Invalid M5 day labels")
    result["day_number"] = result.d.str[2:].astype("int32")
    result["date"] = pd.to_datetime(result.date, errors="raise")
    if not result.date.eq(ANCHOR + pd.to_timedelta(result.day_number, unit="D")).all():
        raise ValueError("Date/day mapping mismatch")
    if result.duplicated(DAILY_KEY).any() or result.duplicated(SERIES + ["date"]).any():
        raise ValueError("Duplicate item-store-day records")
    first, last = int(result.day_number.min()), int(result.day_number.max())
    sizes = result.groupby(SERIES).size()
    if not sizes.eq(last - first + 1).all():
        raise ValueError("Missing days or unsynchronized item-store histories")
    if with_units:
        units = result.units_sold.to_numpy(dtype=float)
        if not np.isfinite(units).all() or (units < 0).any() or (units % 1 != 0).any():
            raise ValueError("Sales must be finite nonnegative whole units")
        result["units_sold"] = result.units_sold.astype("int64")
    return result.sort_values(DAILY_KEY).reset_index(drop=True)


def validate_portfolio(train: pd.DataFrame, holdout_keys: pd.DataFrame | None = None) -> dict:
    if (len(train) != 191300 or train.item_id.nunique() != 100
            or set(train.store_id) != {"CA_1"}
            or (train.day_number.min(), train.day_number.max()) != (1, 1913)):
        raise ValueError("Expected CA_1, 100 products, 1913 days and 191300 training rows")
    report = {"products": 100, "store": "CA_1", "train_rows": len(train), "train_days_per_item": 1913}
    if holdout_keys is not None:
        if (len(holdout_keys) != 2800 or (holdout_keys.day_number.min(), holdout_keys.day_number.max()) != (1914, 1941)
                or set(map(tuple, train[SERIES].drop_duplicates().to_numpy()))
                != set(map(tuple, holdout_keys[SERIES].drop_duplicates().to_numpy()))):
            raise ValueError("Holdout must contain the same item-store cohort and exactly days 1914..1941")
        report.update(holdout_rows=2800, holdout_days_per_item=28, same_item_store_cohort=True)
    return report


def seasonal_naive(history: pd.DataFrame, origin: int, horizon: int = HORIZON) -> pd.DataFrame:
    """Predict from the last seven KNOWN observations; never use future actuals.

    For offset h=1..28, use day origin-6 + ((h-1) modulo 7).
    Slice before preparing/validating values so future rows cannot influence output.
    """
    if horizon != HORIZON:
        raise ValueError("This baseline requires a 28-day horizon")
    day_numbers = history.d.str[2:].astype(int)
    known = prepare_series(history.loc[day_numbers.le(origin)])
    if known.day_number.max() != origin or known.day_number.min() > origin - 6:
        raise ValueError("Origin needs at least seven consecutive known days")
    outputs = []
    for (item, store), group in known.groupby(SERIES, sort=True):
        week = group.set_index("day_number").loc[range(origin - 6, origin + 1), "units_sold"].to_numpy()
        h = np.arange(1, horizon + 1)
        days = origin + h
        outputs.append(pd.DataFrame({
            "item_id": item, "store_id": store, "day_number": days,
            "date": ANCHOR + pd.to_timedelta(days, unit="D"), "d": [f"d_{n}" for n in days],
            "prediction": np.tile(week, 4), "horizon": h,
            "origin_day_number": origin, "origin_date": ANCHOR + pd.Timedelta(days=origin),
            "source_day_number": origin - 6 + (h - 1) % 7,
            "model": "seasonal_naive_7",
        }))
    return pd.concat(outputs, ignore_index=True)


def validate_predictions(predictions: pd.DataFrame) -> None:
    prepared = prepare_series(predictions, with_units=False)
    if not predictions.day_number.eq(predictions.d.str[2:].astype(int)).all():
        raise ValueError("Prediction day number/label mismatch")
    origins = predictions.origin_day_number.unique()
    if len(origins) != 1:
        raise ValueError("Expected one origin; evaluate each fold separately")
    origin = int(origins[0])
    if (prepared.day_number.min(), prepared.day_number.max()) != (origin + 1, origin + HORIZON):
        raise ValueError("Forecast dates must cover the 28 days after the origin")
    values = predictions.prediction.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Predictions must be finite and nonnegative")
    expected_h = predictions.day_number - origin
    if not predictions.horizon.eq(expected_h).all():
        raise ValueError("Horizon/day mismatch")
    if not predictions.origin_date.eq(ANCHOR + pd.Timedelta(days=origin)).all():
        raise ValueError("Origin date mismatch")
    if (not predictions.source_day_number.eq(origin - 6 + (expected_h - 1) % 7).all()
            or not predictions.source_day_number.le(origin).all()):
        raise ValueError("Invalid source day or future leakage")


def evaluate_predictions(predictions: pd.DataFrame, actuals: pd.DataFrame,
                         prediction_validator=validate_predictions) -> pd.DataFrame:
    """The only target join: finalized predictions must precede this call."""
    prediction_validator(predictions)
    actuals = prepare_series(actuals)
    merged = predictions.merge(actuals[DAILY_KEY + ["units_sold"]], on=DAILY_KEY,
                               how="outer", validate="one_to_one", indicator=True)
    if not merged.pop("_merge").eq("both").all():
        raise ValueError("Actual/prediction keys do not match exactly")
    merged["error"] = merged.prediction - merged.units_sold
    merged["absolute_error"] = merged.error.abs()
    return merged


def metrics(actual, prediction) -> dict:
    actual, prediction = np.asarray(actual, dtype=float), np.asarray(prediction, dtype=float)
    if (actual.ndim != 1 or actual.shape != prediction.shape or actual.size == 0
            or not np.isfinite(actual).all() or not np.isfinite(prediction).all()
            or (actual < 0).any() or (prediction < 0).any()):
        raise ValueError("Metrics require matching nonempty finite nonnegative vectors")
    errors = prediction - actual
    denominator = float(actual.sum())
    return {"rows": int(actual.size), "actual_units": denominator,
            "predicted_units": float(prediction.sum()), "mae": float(np.abs(errors).mean()),
            "wape_pct": float(100 * np.abs(errors).sum() / denominator) if denominator > 0 else None,
            "signed_bias": float(errors.mean())}


def metric_table(evaluated: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    return pd.DataFrame([{**dict(zip(groups, key if isinstance(key, tuple) else (key,))),
                          **metrics(frame.units_sold, frame.prediction)}
                         for key, frame in evaluated.groupby(groups, sort=True)])


def rolling_validation(train: pd.DataFrame, folds: int = 3) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if folds < 1:
        raise ValueError("At least one fold required")
    end, start = int(train.day_number.max()), int(train.day_number.min())
    origins = list(range(end - folds * HORIZON, end, HORIZON))
    if origins[0] - start + 1 < SEASON:
        raise ValueError("Insufficient training history for requested folds")
    evaluated, plans, scores = [], [], []
    for number, origin in enumerate(origins, 1):
        prediction = seasonal_naive(train, origin)
        actuals = train.loc[train.day_number.between(origin + 1, origin + HORIZON)]
        result = evaluate_predictions(prediction, actuals)
        result["fold"] = number
        evaluated.append(result)
        plans.append({"fold": number, "history_start_day": start, "origin_day": origin,
                      "origin_date": ANCHOR + pd.Timedelta(days=origin),
                      "validation_start_day": origin + 1, "validation_end_day": origin + HORIZON,
                      "validation_start_date": result.date.min(), "validation_end_date": result.date.max(),
                      "products": result.item_id.nunique(), "rows": len(result)})
        scores.append({"fold": number, **metrics(result.units_sold, result.prediction)})
    return pd.concat(evaluated, ignore_index=True), pd.DataFrame(plans), pd.DataFrame(scores)
