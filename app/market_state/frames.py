from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd

from app.market_state.types import MarketStateOutput, build_market_state_output


BASE_BAR_COLUMNS = {"asset", "ts", "open", "high", "low", "close", "volume"}


@dataclass(frozen=True, slots=True)
class MarketStateFrameContext:
    annualization: int = 252
    price_basis: str = "adjusted"
    session_basis: str = "regular"
    now: pd.Timestamp | None = None

    def __post_init__(self) -> None:
        if self.annualization <= 0:
            raise ValueError("annualization must be positive")
        if self.price_basis not in {"raw", "adjusted"}:
            raise ValueError("price_basis must be raw or adjusted")
        if self.session_basis not in {"regular", "all"}:
            raise ValueError("session_basis must be regular or all")


class CalendarAdapter(Protocol):
    def expected_bars(
        self,
        *,
        start: pd.Timestamp,
        end: pd.Timestamp,
        freq: str,
        session_basis: str,
        asset: str | None = None,
    ) -> pd.DatetimeIndex:
        """Return expected UTC bar timestamps for the requested window."""


def normalize_bars_frame(df: pd.DataFrame) -> pd.DataFrame:
    missing = BASE_BAR_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"missing required columns: {sorted(missing)}")

    out = df.copy()
    out["_source_order"] = np.arange(len(out), dtype=np.int64)
    out["ts"] = pd.to_datetime(out["ts"], utc=True, errors="raise")

    for column in (
        "open",
        "high",
        "low",
        "close",
        "volume",
        "adj_close",
        "adj_factor",
        "trade_value",
        "shares_outstanding",
    ):
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")

    return out.sort_values(["asset", "ts", "_source_order"], kind="mergesort").reset_index(drop=True)


def select_price_frame(
    bars: pd.DataFrame,
    *,
    basis: str,
    field: str = "close",
) -> pd.Series:
    if basis not in {"raw", "adjusted"}:
        raise ValueError("basis must be raw or adjusted")
    if field not in bars.columns:
        raise KeyError(f"missing field: {field}")

    if basis == "raw":
        return bars[field].astype("float64").rename(field)

    if field == "close" and "adj_close" in bars.columns:
        return bars["adj_close"].astype("float64").rename("adj_close")

    if "adj_factor" not in bars.columns:
        raise KeyError(f"adjusted {field} requires adj_factor, or adj_close when field is close")

    return (bars[field].astype("float64") * bars["adj_factor"].astype("float64")).rename(f"adj_{field}")


def make_frame_output(bars: pd.DataFrame, name: str, values: pd.Series | np.ndarray) -> pd.DataFrame:
    out = bars[["asset", "ts"]].copy()
    out[name] = pd.Series(values, index=bars.index, dtype="float64")
    return out


def safe_divide_series(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    out = numerator / denominator.replace(0.0, np.nan)
    return out.where(np.isfinite(out))


def _resolve_min_periods(*, window: int, min_periods: int | None) -> int:
    if not isinstance(window, int) or window <= 0:
        raise ValueError("window must be a positive integer")
    resolved = window if min_periods is None else min_periods
    if not isinstance(resolved, int) or resolved <= 0:
        raise ValueError("min_periods must be a positive integer")
    if resolved > window:
        raise ValueError("min_periods cannot exceed window")
    return resolved


def _result(
    *,
    name: str,
    value: pd.DataFrame | pd.Series,
    ctx: MarketStateFrameContext | None,
    parameters: dict,
    quality_flags: list[str] | tuple[str, ...] | None = None,
) -> MarketStateOutput:
    annualization_basis = "none" if ctx is None else ("252_daily" if ctx.annualization == 252 else "custom")
    return build_market_state_output(
        calculator_name=name,
        output_value=value,
        parameters=parameters,
        price_basis="not_applicable" if ctx is None else ctx.price_basis,  # type: ignore[arg-type]
        session_basis="not_applicable" if ctx is None else ctx.session_basis,  # type: ignore[arg-type]
        annualization_basis=annualization_basis,
        quality_flags=quality_flags,
    )


def adjusted_close_frame(df: pd.DataFrame) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    price = select_price_frame(bars, basis="adjusted", field="close")
    return build_market_state_output(
        calculator_name="adjusted_close",
        output_value=make_frame_output(bars, "adjusted_close", price),
        parameters={"price_basis": "adjusted"},
        price_basis="adjusted",
        session_basis="not_applicable",
        annualization_basis="none",
    )


def simple_return_frame(df: pd.DataFrame, *, ctx: MarketStateFrameContext) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    price = select_price_frame(bars, basis=ctx.price_basis, field="close")
    returns = bars.assign(_price=price).groupby("asset", sort=False)["_price"].pct_change()
    return _result(
        name="simple_return",
        value=make_frame_output(bars, "simple_return", returns),
        ctx=ctx,
        parameters={"price_basis": ctx.price_basis},
    )


def log_return_frame(df: pd.DataFrame, *, ctx: MarketStateFrameContext) -> MarketStateOutput:
    simple = simple_return_frame(df, ctx=ctx).output_value
    returns = simple["simple_return"]
    log_values = pd.Series(np.nan, index=returns.index, dtype="float64")
    valid = returns > -1.0
    log_values.loc[valid] = np.log1p(returns.loc[valid])
    flags = ["return_leq_minus_one"] if bool((returns <= -1.0).fillna(False).any()) else []
    return _result(
        name="log_return",
        value=make_frame_output(simple, "log_return", log_values),
        ctx=ctx,
        parameters={"price_basis": ctx.price_basis},
        quality_flags=flags,
    )


def overnight_gap_return_frame(df: pd.DataFrame, *, ctx: MarketStateFrameContext) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    open_price = select_price_frame(bars, basis=ctx.price_basis, field="open")
    close_price = select_price_frame(bars, basis=ctx.price_basis, field="close")
    previous_close = bars.assign(_close=close_price).groupby("asset", sort=False)["_close"].shift(1)
    gap = safe_divide_series(open_price, previous_close) - 1.0
    return _result(
        name="overnight_gap_return",
        value=make_frame_output(bars, "overnight_gap_return", gap),
        ctx=ctx,
        parameters={"price_basis": ctx.price_basis},
    )


def intraday_return_frame(df: pd.DataFrame, *, ctx: MarketStateFrameContext) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    open_price = select_price_frame(bars, basis=ctx.price_basis, field="open")
    close_price = select_price_frame(bars, basis=ctx.price_basis, field="close")
    intraday = safe_divide_series(close_price, open_price) - 1.0
    return _result(
        name="intraday_return",
        value=make_frame_output(bars, "intraday_return", intraday),
        ctx=ctx,
        parameters={"price_basis": ctx.price_basis},
    )


def rolling_mean_return_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 20,
    min_periods: int | None = None,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    returns = simple_return_frame(df, ctx=ctx).output_value
    values = returns.groupby("asset", sort=False)["simple_return"].transform(
        lambda series: series.rolling(window=window, min_periods=minp).mean()
    )
    return _result(
        name="rolling_mean_return",
        value=make_frame_output(returns, "rolling_mean_return", values),
        ctx=ctx,
        parameters={"window": window, "min_periods": minp, "price_basis": ctx.price_basis},
    )


def realized_volatility_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 20,
    min_periods: int | None = None,
    ddof: int = 1,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    returns = simple_return_frame(df, ctx=ctx).output_value
    values = returns.groupby("asset", sort=False)["simple_return"].transform(
        lambda series: series.rolling(window=window, min_periods=minp).std(ddof=ddof)
    )
    values = values * np.sqrt(ctx.annualization)
    return _result(
        name="realized_volatility",
        value=make_frame_output(returns, "realized_volatility", values),
        ctx=ctx,
        parameters={
            "window": window,
            "min_periods": minp,
            "ddof": ddof,
            "annualization": ctx.annualization,
        },
    )


def _ewma_volatility_one_asset(
    returns: pd.Series,
    *,
    decay: float,
    annualization: int,
    min_periods: int,
) -> pd.Series:
    values = returns.to_numpy(dtype="float64")
    output = np.full(len(values), np.nan, dtype="float64")
    variance: float | None = None
    seen = 0
    for index, value in enumerate(values):
        if not np.isfinite(value):
            continue
        seen += 1
        squared_return = float(value) ** 2
        variance = squared_return if variance is None else decay * variance + (1.0 - decay) * squared_return
        if seen >= min_periods:
            output[index] = np.sqrt(variance) * np.sqrt(annualization)
    return pd.Series(output, index=returns.index, dtype="float64")


def ewma_volatility_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    decay: float = 0.94,
    min_periods: int = 2,
) -> MarketStateOutput:
    if decay <= 0.0 or decay >= 1.0:
        raise ValueError("decay must be greater than 0 and less than 1")
    if not isinstance(min_periods, int) or min_periods <= 0:
        raise ValueError("min_periods must be a positive integer")
    returns = simple_return_frame(df, ctx=ctx).output_value
    values = returns.groupby("asset", sort=False)["simple_return"].transform(
        lambda series: _ewma_volatility_one_asset(
            series,
            decay=decay,
            annualization=ctx.annualization,
            min_periods=min_periods,
        )
    )
    return _result(
        name="ewma_volatility",
        value=make_frame_output(returns, "ewma_volatility", values),
        ctx=ctx,
        parameters={
            "decay": decay,
            "min_periods": min_periods,
            "annualization": ctx.annualization,
        },
    )


def average_true_range_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 14,
    min_periods: int | None = None,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    bars = normalize_bars_frame(df)
    high = select_price_frame(bars, basis=ctx.price_basis, field="high")
    low = select_price_frame(bars, basis=ctx.price_basis, field="low")
    close = select_price_frame(bars, basis=ctx.price_basis, field="close")
    previous_close = bars.assign(_close=close).groupby("asset", sort=False)["_close"].shift(1)
    true_range = pd.concat(
        [
            (high - low).abs(),
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    values = bars.assign(_true_range=true_range).groupby("asset", sort=False)["_true_range"].transform(
        lambda series: series.rolling(window=window, min_periods=minp).mean()
    )
    return _result(
        name="average_true_range",
        value=make_frame_output(bars, "average_true_range", values),
        ctx=ctx,
        parameters={"window": window, "min_periods": minp, "price_basis": ctx.price_basis},
    )


def drawdown_frame(df: pd.DataFrame, *, ctx: MarketStateFrameContext, field: str = "close") -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    values = select_price_frame(bars, basis=ctx.price_basis, field=field)
    peaks = bars.assign(_value=values).groupby("asset", sort=False)["_value"].cummax()
    drawdown = safe_divide_series(values, peaks) - 1.0
    return _result(
        name="drawdown",
        value=make_frame_output(bars, "drawdown", drawdown),
        ctx=ctx,
        parameters={"field": field, "price_basis": ctx.price_basis},
    )


def vwap_frame(df: pd.DataFrame) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    if "trade_value" not in bars.columns:
        raise ValueError("VWAP requires trade_value; OHLCV alone is not exact VWAP")
    values = safe_divide_series(bars["trade_value"], bars["volume"])
    return build_market_state_output(
        calculator_name="vwap",
        output_value=make_frame_output(bars, "vwap", values),
        parameters={"requires": ["trade_value", "volume"]},
        price_basis="not_applicable",
        session_basis="regular",
        annualization_basis="none",
    )


def average_daily_volume_frame(
    df: pd.DataFrame,
    *,
    window: int = 20,
    min_periods: int | None = None,
) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    values = bars.groupby("asset", sort=False)["volume"].transform(
        lambda series: series.rolling(window=window, min_periods=minp).mean()
    )
    return build_market_state_output(
        calculator_name="average_daily_volume",
        output_value=make_frame_output(bars, "average_daily_volume", values),
        parameters={"window": window, "min_periods": minp},
        price_basis="not_applicable",
        session_basis="regular",
        annualization_basis="none",
    )


def average_daily_dollar_volume_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 20,
    min_periods: int | None = None,
) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    flags: list[str] = []
    if "trade_value" in bars.columns:
        base = bars["trade_value"]
    else:
        base = select_price_frame(bars, basis=ctx.price_basis, field="close") * bars["volume"]
        flags.append("approx_dollar_volume_from_close_times_volume")
    values = bars.assign(_base=base).groupby("asset", sort=False)["_base"].transform(
        lambda series: series.rolling(window=window, min_periods=minp).mean()
    )
    return _result(
        name="average_daily_dollar_volume",
        value=make_frame_output(bars, "average_daily_dollar_volume", values),
        ctx=ctx,
        parameters={"window": window, "min_periods": minp},
        quality_flags=flags,
    )


def share_turnover_frame(df: pd.DataFrame) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    if "shares_outstanding" not in bars.columns:
        raise ValueError("share turnover requires shares_outstanding")
    values = safe_divide_series(bars["volume"], bars["shares_outstanding"])
    return build_market_state_output(
        calculator_name="share_turnover",
        output_value=make_frame_output(bars, "share_turnover", values),
        parameters={"formula": "volume / shares_outstanding"},
        price_basis="not_applicable",
        session_basis="regular",
        annualization_basis="none",
    )


def rolling_covariance_matrix_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 20,
    min_periods: int | None = None,
    ddof: int = 1,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    returns = simple_return_frame(df, ctx=ctx).output_value
    wide = returns.pivot(index="ts", columns="asset", values="simple_return").sort_index()
    covariance = wide.rolling(window=window, min_periods=minp).cov(ddof=ddof)
    return _result(
        name="rolling_covariance_matrix",
        value=covariance,
        ctx=ctx,
        parameters={"window": window, "min_periods": minp, "ddof": ddof},
    )


def rolling_correlation_matrix_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    window: int = 20,
    min_periods: int | None = None,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    returns = simple_return_frame(df, ctx=ctx).output_value
    wide = returns.pivot(index="ts", columns="asset", values="simple_return").sort_index()
    correlation = wide.rolling(window=window, min_periods=minp).corr()
    return _result(
        name="rolling_correlation_matrix",
        value=correlation,
        ctx=ctx,
        parameters={"window": window, "min_periods": minp},
    )


def rolling_beta_frame(
    df: pd.DataFrame,
    benchmark_returns: pd.Series,
    *,
    ctx: MarketStateFrameContext,
    window: int = 60,
    min_periods: int | None = None,
    ddof: int = 1,
) -> MarketStateOutput:
    minp = _resolve_min_periods(window=window, min_periods=min_periods)
    returns = simple_return_frame(df, ctx=ctx).output_value
    benchmark = benchmark_returns.copy()
    benchmark.index = pd.to_datetime(benchmark.index, utc=True, errors="raise")
    benchmark.name = "benchmark_return"
    rows: list[pd.DataFrame] = []
    for asset, group in returns.groupby("asset", sort=False):
        asset_return = pd.Series(
            group["simple_return"].to_numpy(),
            index=pd.DatetimeIndex(group["ts"]),
            name="asset_return",
        )
        joined = pd.concat([asset_return, benchmark], axis=1, join="inner").dropna()
        if joined.empty:
            continue
        covariance = joined["asset_return"].rolling(window=window, min_periods=minp).cov(
            joined["benchmark_return"],
            ddof=ddof,
        )
        variance = joined["benchmark_return"].rolling(window=window, min_periods=minp).var(ddof=ddof)
        rows.append(
            pd.DataFrame(
                {
                    "asset": asset,
                    "ts": covariance.index,
                    "rolling_beta": safe_divide_series(covariance, variance).to_numpy(),
                }
            )
        )
    output = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["asset", "ts", "rolling_beta"])
    return _result(
        name="rolling_beta",
        value=output,
        ctx=ctx,
        parameters={"window": window, "min_periods": minp, "ddof": ddof},
    )


def missing_bar_rate_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    calendar: CalendarAdapter,
    freq: str,
) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    rows: list[dict[str, object]] = []
    for asset, group in bars.groupby("asset", sort=False):
        start = group["ts"].min()
        end = group["ts"].max()
        expected = calendar.expected_bars(
            start=start,
            end=end,
            freq=freq,
            session_basis=ctx.session_basis,
            asset=str(asset),
        )
        observed = pd.DatetimeIndex(pd.to_datetime(group["ts"], utc=True)).unique().sort_values()
        missing = expected.difference(observed)
        rows.append(
            {
                "asset": asset,
                "expected_bars": len(expected),
                "observed_bars": len(observed),
                "missing_bars": len(missing),
                "missing_bar_rate": len(missing) / len(expected) if len(expected) else np.nan,
            }
        )
    return _result(
        name="missing_bar_rate",
        value=pd.DataFrame(rows),
        ctx=ctx,
        parameters={"freq": freq, "session_basis": ctx.session_basis},
    )


def stale_data_age_frame(
    df: pd.DataFrame,
    *,
    ctx: MarketStateFrameContext,
    as_of: object | None = None,
) -> MarketStateOutput:
    bars = normalize_bars_frame(df)
    reference_time = ctx.now if ctx.now is not None else as_of
    reference = pd.Timestamp.now(tz="UTC") if reference_time is None else pd.Timestamp(reference_time)
    reference = reference.tz_localize("UTC") if reference.tzinfo is None else reference.tz_convert("UTC")
    output = bars.groupby("asset", sort=False)["ts"].max().reset_index(name="last_seen_ts")
    output["as_of"] = reference
    output["stale_seconds"] = (output["as_of"] - output["last_seen_ts"]).dt.total_seconds()
    return _result(
        name="stale_data_age",
        value=output,
        ctx=ctx,
        parameters={"as_of": reference.isoformat()},
    )


__all__ = [
    "BASE_BAR_COLUMNS",
    "CalendarAdapter",
    "MarketStateFrameContext",
    "adjusted_close_frame",
    "average_daily_dollar_volume_frame",
    "average_daily_volume_frame",
    "average_true_range_frame",
    "drawdown_frame",
    "ewma_volatility_frame",
    "intraday_return_frame",
    "log_return_frame",
    "missing_bar_rate_frame",
    "normalize_bars_frame",
    "overnight_gap_return_frame",
    "realized_volatility_frame",
    "rolling_beta_frame",
    "rolling_correlation_matrix_frame",
    "rolling_covariance_matrix_frame",
    "rolling_mean_return_frame",
    "select_price_frame",
    "share_turnover_frame",
    "simple_return_frame",
    "stale_data_age_frame",
    "vwap_frame",
]
