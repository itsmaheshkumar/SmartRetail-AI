"""Leakage-safe global LightGBM features, fitting and recursive inference."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.forecasting import ANCHOR, HORIZON, SERIES, prepare_series

LAGS = (7, 14, 28)
WINDOWS = (7, 14, 28)
CALENDAR = ["day_of_week", "month", "day_of_year", "day_of_month", "iso_week", "is_weekend", "time_index"]
FEATURES = SERIES + CALENDAR + [f"lag_{n}" for n in LAGS] + [f"rolling_mean_{n}" for n in WINDOWS] + [f"rolling_std_{n}" for n in WINDOWS]


def calendar_features(dates) -> pd.DataFrame:
    dates = pd.Series(pd.to_datetime(dates)).reset_index(drop=True)
    return pd.DataFrame({"day_of_week": dates.dt.day_of_week.astype("int16"),
        "month": dates.dt.month.astype("int16"), "day_of_year": dates.dt.day_of_year.astype("int16"),
        "day_of_month": dates.dt.day.astype("int16"), "iso_week": dates.dt.isocalendar().week.astype("int16"),
        "is_weekend": dates.dt.day_of_week.ge(5).astype("int16"),
        "time_index": (dates - ANCHOR).dt.days.astype("int32")})


def encode(features: pd.DataFrame, categories: dict) -> pd.DataFrame:
    features = features[FEATURES].copy()
    for column in SERIES:
        if not features[column].isin(categories[column]).all():
            raise ValueError(f"Unknown identifier in {column}; retraining required")
        features[column] = pd.Categorical(features[column], categories=categories[column], ordered=False)
    return features


def training_features(history: pd.DataFrame, origin: int) -> tuple[pd.DataFrame, pd.Series, dict, pd.DataFrame]:
    # Truncate BEFORE fitting categories or calculating anything from sales.
    known = prepare_series(history.loc[history.d.str[2:].astype(int).le(origin)])
    if known.day_number.max() != origin:
        raise ValueError("Training origin is absent")
    categories = {column: sorted(known[column].unique().tolist()) for column in SERIES}
    features = pd.concat([known[SERIES], calendar_features(known.date)], axis=1)
    grouped = known.groupby(SERIES, sort=False).units_sold
    for lag in LAGS:
        features[f"lag_{lag}"] = grouped.shift(lag)
    for window in WINDOWS:
        features[f"rolling_mean_{window}"] = grouped.transform(lambda s: s.shift(1).rolling(window, min_periods=window).mean())
        features[f"rolling_std_{window}"] = grouped.transform(lambda s: s.shift(1).rolling(window, min_periods=window).std(ddof=0))
    eligible = features.drop(columns=SERIES).notna().all(axis=1)
    if not eligible.any():
        raise ValueError("Need at least 29 consecutive training dates")
    return (encode(features.loc[eligible], categories), known.loc[eligible, "units_sold"],
            categories, known.loc[eligible, SERIES + ["date", "d", "day_number"]].copy())


def fit_model(history: pd.DataFrame, origin: int, parameters: dict, rounds: int):
    features, target, categories, keys = training_features(history, origin)
    data = lgb.Dataset(features, label=target, categorical_feature=SERIES, free_raw_data=True)
    model = lgb.train(parameters, data, num_boost_round=rounds)
    return model, categories, {"eligible_rows": len(keys), "first_target_day": int(keys.day_number.min()),
                              "last_target_day": int(keys.day_number.max())}


def recursive_forecast(model, history: pd.DataFrame, origin: int, categories: dict) -> pd.DataFrame:
    known = prepare_series(history.loc[history.d.str[2:].astype(int).le(origin)])
    if known.day_number.max() != origin or known.groupby(SERIES).size().min() < 28:
        raise ValueError("Need 28 known consecutive dates ending at the origin")
    wide = known.pivot(index="day_number", columns=SERIES, values="units_sold").sort_index()
    identifiers = wide.columns.to_frame(index=False)
    buffer = wide.to_numpy(dtype=float).T
    outputs = []
    for h in range(1, HORIZON + 1):
        day = origin + h
        date = ANCHOR + pd.Timedelta(days=day)
        frame = pd.concat([identifiers.reset_index(drop=True), calendar_features([date] * len(identifiers))], axis=1)
        for lag in LAGS:
            frame[f"lag_{lag}"] = buffer[:, -lag]
        for window in WINDOWS:
            frame[f"rolling_mean_{window}"] = buffer[:, -window:].mean(axis=1)
            frame[f"rolling_std_{window}"] = buffer[:, -window:].std(axis=1, ddof=0)
        raw = np.asarray(model.predict(encode(frame, categories), num_threads=2), dtype=float)
        if not np.isfinite(raw).all():
            raise ValueError("Nonfinite model predictions")
        prediction = np.maximum(raw, 0.0)
        outputs.append(identifiers.assign(day_number=day, date=date, d=f"d_{day}",
            prediction=prediction, raw_prediction=raw, horizon=h, origin_day_number=origin,
            origin_date=ANCHOR + pd.Timedelta(days=origin), max_actual_day_used=origin,
            recursive_predictions_used=h-1, model="lightgbm_recursive"))
        # Only our own clamped predictions enter subsequent lags/rolling windows.
        buffer = np.column_stack([buffer, prediction])
    return pd.concat(outputs, ignore_index=True).sort_values(SERIES + ["day_number"]).reset_index(drop=True)


def validate_ml_predictions(predictions: pd.DataFrame) -> None:
    checked = prepare_series(predictions, with_units=False)
    if predictions.origin_day_number.nunique() != 1:
        raise ValueError("One forecast origin required")
    origin = int(predictions.origin_day_number.iloc[0])
    if (checked.day_number.min(), checked.day_number.max()) != (origin + 1, origin + HORIZON):
        raise ValueError("Expected exactly the next 28 dates")
    values = predictions.prediction.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Predictions must be finite and nonnegative")
    if (not predictions.day_number.eq(predictions.d.str[2:].astype(int)).all()
            or not predictions.horizon.eq(predictions.day_number - origin).all()
            or not predictions.max_actual_day_used.eq(origin).all()
            or not predictions.recursive_predictions_used.eq(predictions.horizon - 1).all()
            or not predictions.origin_date.eq(ANCHOR + pd.Timedelta(days=origin)).all()):
        raise ValueError("Invalid forecast time boundary or leakage metadata")
