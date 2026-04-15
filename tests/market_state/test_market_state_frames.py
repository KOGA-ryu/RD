from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.market_state import (
    adjusted_price,
    average_daily_dollar_volume,
    average_daily_volume,
    average_true_range,
    drawdown,
    ewma_volatility,
    intraday_returns,
    log_returns,
    overnight_gap_returns,
    realized_volatility,
    rolling_mean_return,
    share_turnover,
    simple_returns,
    vwap,
)
from app.market_state.calendar import DailyRegularSessionCalendarAdapter
from app.market_state.frames import (
    MarketStateFrameContext,
    adjusted_close_frame,
    average_daily_dollar_volume_frame,
    average_daily_volume_frame,
    average_true_range_frame,
    drawdown_frame,
    ewma_volatility_frame,
    intraday_return_frame,
    log_return_frame,
    missing_bar_rate_frame,
    normalize_bars_frame,
    overnight_gap_return_frame,
    realized_volatility_frame,
    rolling_beta_frame,
    rolling_correlation_matrix_frame,
    rolling_covariance_matrix_frame,
    rolling_mean_return_frame,
    share_turnover_frame,
    simple_return_frame,
    stale_data_age_frame,
    vwap_frame,
)


class FakeCalendar:
    def expected_bars(
        self,
        *,
        start: pd.Timestamp,
        end: pd.Timestamp,
        freq: str,
        session_basis: str,
        asset: str | None = None,
    ) -> pd.DatetimeIndex:
        del session_basis, asset
        return pd.date_range(start=start, end=end, freq=freq, tz="UTC")


@pytest.fixture
def bars() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "asset": ["B", "A", "A", "B", "A"],
            "ts": [
                "2026-01-02T00:00:00Z",
                "2026-01-06T00:00:00Z",
                "2026-01-02T00:00:00Z",
                "2026-01-05T00:00:00Z",
                "2026-01-05T00:00:00Z",
            ],
            "open": [50.0, 101.0, 100.0, 51.0, 102.0],
            "high": [52.0, 103.0, 103.0, 53.0, 104.0],
            "low": [49.0, 99.0, 99.0, 50.0, 100.0],
            "close": [51.0, 100.0, 102.0, 50.0, 101.0],
            "volume": [20_000.0, 11_000.0, 10_000.0, 19_000.0, 12_000.0],
            "adj_factor": [1.0, 1.0, 1.0, 1.0, 1.0],
            "trade_value": [1_015_000.0, 1_106_000.0, 1_015_000.0, 960_000.0, 1_222_000.0],
            "shares_outstanding": [1_000_000.0] * 5,
        }
    )


def test_normalize_bars_frame_sorts_by_asset_timestamp_and_source_order(bars: pd.DataFrame) -> None:
    normalized = normalize_bars_frame(bars)

    assert list(normalized["asset"]) == ["A", "A", "A", "B", "B"]
    assert list(normalized.loc[normalized["asset"] == "A", "close"]) == [102.0, 101.0, 100.0]


def test_normalize_bars_frame_preserves_source_order_for_duplicate_asset_timestamps() -> None:
    raw = pd.DataFrame(
        {
            "asset": ["A", "A"],
            "ts": ["2026-01-02T00:00:00Z", "2026-01-02T00:00:00Z"],
            "open": [10.0, 11.0],
            "high": [11.0, 12.0],
            "low": [9.0, 10.0],
            "close": [10.5, 11.5],
            "volume": [100.0, 200.0],
        }
    )

    normalized = normalize_bars_frame(raw)

    assert list(normalized["close"]) == [10.5, 11.5]


def test_frame_return_outputs_keep_asset_timestamp_shape(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")

    simple = simple_return_frame(bars, ctx=ctx).output_value
    log_values = log_return_frame(bars, ctx=ctx).output_value
    overnight = overnight_gap_return_frame(bars, ctx=ctx).output_value
    intraday = intraday_return_frame(bars, ctx=ctx).output_value
    rolling_mean = rolling_mean_return_frame(bars, ctx=ctx, window=2).output_value

    a_rows = simple.loc[simple["asset"] == "A"].reset_index(drop=True)
    assert math.isnan(a_rows.loc[0, "simple_return"])
    assert a_rows.loc[1, "simple_return"] == pytest.approx(101.0 / 102.0 - 1.0)
    assert log_values.loc[log_values["asset"] == "A"].iloc[1]["log_return"] == pytest.approx(
        math.log1p(101.0 / 102.0 - 1.0)
    )
    assert overnight.loc[overnight["asset"] == "A"].iloc[1]["overnight_gap_return"] == pytest.approx(
        102.0 / 102.0 - 1.0
    )
    assert intraday.loc[intraday["asset"] == "A"].iloc[0]["intraday_return"] == pytest.approx(102.0 / 100.0 - 1.0)
    assert rolling_mean.loc[rolling_mean["asset"] == "A"].iloc[2]["rolling_mean_return"] == pytest.approx(
        ((101.0 / 102.0 - 1.0) + (100.0 / 101.0 - 1.0)) / 2
    )


def test_frame_volatility_atr_and_drawdown(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")

    realized = realized_volatility_frame(bars, ctx=ctx, window=2).output_value
    ewma = ewma_volatility_frame(
        bars,
        ctx=MarketStateFrameContext(price_basis="raw", annualization=1),
        decay=0.5,
        min_periods=1,
    ).output_value
    atr = average_true_range_frame(bars, ctx=ctx, window=2).output_value
    drawdown = drawdown_frame(bars, ctx=ctx).output_value

    assert realized.loc[realized["asset"] == "A"].iloc[2]["realized_volatility"] > 0.0
    assert ewma.loc[ewma["asset"] == "A"].iloc[1]["ewma_volatility"] == pytest.approx(abs(101.0 / 102.0 - 1.0))
    assert atr.loc[atr["asset"] == "A"].iloc[1]["average_true_range"] == pytest.approx(4.0)
    assert drawdown.loc[drawdown["asset"] == "A"].iloc[0]["drawdown"] == pytest.approx(0.0)
    assert drawdown.loc[drawdown["asset"] == "A"].iloc[2]["drawdown"] == pytest.approx(100.0 / 102.0 - 1.0)


def test_frame_context_and_window_validation(bars: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="price_basis"):
        MarketStateFrameContext(price_basis="half_adjusted")
    with pytest.raises(ValueError, match="session_basis"):
        MarketStateFrameContext(session_basis="mostly_regular")

    ctx = MarketStateFrameContext(price_basis="raw")
    with pytest.raises(ValueError, match="window"):
        rolling_mean_return_frame(bars, ctx=ctx, window=0)
    with pytest.raises(ValueError, match="min_periods"):
        rolling_mean_return_frame(bars, ctx=ctx, window=2, min_periods=3)


def test_zero_denominator_outputs_nan() -> None:
    raw = pd.DataFrame(
        {
            "asset": ["A"],
            "ts": ["2026-01-02T00:00:00Z"],
            "open": [0.0],
            "high": [1.0],
            "low": [0.0],
            "close": [1.0],
            "volume": [100.0],
        }
    )

    output = intraday_return_frame(raw, ctx=MarketStateFrameContext(price_basis="raw")).output_value

    assert math.isnan(output.loc[0, "intraday_return"])


def test_adjusted_range_requires_adjustment_factor_when_adj_close_only(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="adjusted")
    bad = bars.drop(columns=["adj_factor"]).assign(adj_close=bars["close"])

    with pytest.raises(KeyError, match="adjusted high requires adj_factor"):
        average_true_range_frame(bad, ctx=ctx)


def test_frame_liquidity_refuses_fake_vwap_and_flags_approximate_dollar_adv(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")

    assert vwap_frame(bars).output_value.loc[0, "vwap"] == pytest.approx(1_015_000.0 / 10_000.0)
    with pytest.raises(ValueError, match="VWAP requires trade_value"):
        vwap_frame(bars.drop(columns=["trade_value"]))

    approximate = average_daily_dollar_volume_frame(bars.drop(columns=["trade_value"]), ctx=ctx, window=2)
    assert approximate.quality_flags == ("approx_dollar_volume_from_close_times_volume",)
    assert share_turnover_frame(bars).output_value.loc[0, "share_turnover"] == pytest.approx(10_000.0 / 1_000_000.0)
    with pytest.raises(ValueError, match="shares_outstanding"):
        share_turnover_frame(bars.drop(columns=["shares_outstanding"]))


def test_row_wise_frame_calculators_match_numpy_kernels(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")
    normalized = normalize_bars_frame(bars)
    asset_bars = normalized.loc[normalized["asset"] == "A"].reset_index(drop=True)
    closes = asset_bars["close"].to_numpy(dtype=np.float64)
    opens = asset_bars["open"].to_numpy(dtype=np.float64)
    highs = asset_bars["high"].to_numpy(dtype=np.float64)
    lows = asset_bars["low"].to_numpy(dtype=np.float64)
    volumes = asset_bars["volume"].to_numpy(dtype=np.float64)
    shares = asset_bars["shares_outstanding"].to_numpy(dtype=np.float64)
    simple = simple_return_frame(bars, ctx=ctx).output_value.loc[lambda frame: frame["asset"] == "A"].reset_index(drop=True)

    np.testing.assert_allclose(simple["simple_return"], simple_returns(closes), equal_nan=True)
    np.testing.assert_allclose(
        adjusted_close_frame(bars).output_value.loc[lambda frame: frame["asset"] == "A"]["adjusted_close"],
        adjusted_price(closes, asset_bars["adj_factor"].to_numpy(dtype=np.float64)),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        log_return_frame(bars, ctx=ctx).output_value.loc[lambda frame: frame["asset"] == "A"]["log_return"],
        log_returns(closes),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        overnight_gap_return_frame(bars, ctx=ctx).output_value.loc[lambda frame: frame["asset"] == "A"]["overnight_gap_return"].to_numpy()[1:],
        overnight_gap_returns(opens[1:], closes[:-1]),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        intraday_return_frame(bars, ctx=ctx).output_value.loc[lambda frame: frame["asset"] == "A"]["intraday_return"],
        intraday_returns(opens, closes),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        rolling_mean_return_frame(bars, ctx=ctx, window=2).output_value.loc[lambda frame: frame["asset"] == "A"]["rolling_mean_return"],
        rolling_mean_return(simple_returns(closes), window=2),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        realized_volatility_frame(bars, ctx=ctx, window=2).output_value.loc[lambda frame: frame["asset"] == "A"]["realized_volatility"],
        realized_volatility(simple_returns(closes), window=2, annualization_factor=252),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        ewma_volatility_frame(bars, ctx=ctx, decay=0.5, min_periods=1).output_value.loc[lambda frame: frame["asset"] == "A"]["ewma_volatility"],
        ewma_volatility(simple_returns(closes), decay=0.5, annualization_factor=252),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        average_true_range_frame(bars, ctx=ctx, window=2).output_value.loc[lambda frame: frame["asset"] == "A"]["average_true_range"],
        average_true_range(highs, lows, closes, window=2),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        drawdown_frame(bars, ctx=ctx).output_value.loc[lambda frame: frame["asset"] == "A"]["drawdown"],
        drawdown(closes),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        average_daily_volume_frame(bars, window=2).output_value.loc[lambda frame: frame["asset"] == "A"]["average_daily_volume"],
        average_daily_volume(volumes, window=2),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        average_daily_dollar_volume_frame(bars.drop(columns=["trade_value"]), ctx=ctx, window=2).output_value.loc[
            lambda frame: frame["asset"] == "A"
        ]["average_daily_dollar_volume"],
        average_daily_dollar_volume(closes, volumes, window=2),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        share_turnover_frame(bars).output_value.loc[lambda frame: frame["asset"] == "A"]["share_turnover"],
        share_turnover(volumes, shares),
        equal_nan=True,
    )
    row_vwap = asset_bars["trade_value"].to_numpy(dtype=np.float64) / volumes
    assert vwap(row_vwap, volumes) == pytest.approx(asset_bars["trade_value"].sum() / volumes.sum())


def test_relationship_frames_emit_matrix_and_beta_outputs(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")
    benchmark = pd.Series(
        [0.0, 0.01, -0.02],
        index=pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-06"], utc=True),
    )

    covariance = rolling_covariance_matrix_frame(bars, ctx=ctx, window=2).output_value
    correlation = rolling_correlation_matrix_frame(bars, ctx=ctx, window=2).output_value
    beta = rolling_beta_frame(bars, benchmark, ctx=ctx, window=2).output_value

    assert isinstance(covariance.index, pd.MultiIndex)
    assert isinstance(correlation.index, pd.MultiIndex)
    assert set(beta.columns) == {"asset", "ts", "rolling_beta"}
    assert set(beta["asset"]) == {"A", "B"}


def test_health_frames_use_calendar_and_fixed_as_of(bars: pd.DataFrame) -> None:
    ctx = MarketStateFrameContext(
        price_basis="raw",
        session_basis="regular",
        now=pd.Timestamp("2026-01-07T00:00:00Z"),
    )

    missing = missing_bar_rate_frame(bars, ctx=ctx, calendar=FakeCalendar(), freq="1D").output_value
    stale = stale_data_age_frame(bars, ctx=ctx).output_value

    a_missing = missing.loc[missing["asset"] == "A"].iloc[0]
    assert a_missing["expected_bars"] == 5
    assert a_missing["observed_bars"] == 3
    assert a_missing["missing_bar_rate"] == pytest.approx(2 / 5)
    assert stale.loc[stale["asset"] == "A"].iloc[0]["stale_seconds"] == pytest.approx(24 * 60 * 60)


def test_missing_bar_rate_uses_asset_local_observed_range() -> None:
    raw = pd.DataFrame(
        {
            "asset": ["A", "A", "B", "B"],
            "ts": [
                "2026-01-02T00:00:00Z",
                "2026-01-06T00:00:00Z",
                "2026-01-05T00:00:00Z",
                "2026-01-06T00:00:00Z",
            ],
            "open": [10.0, 12.0, 20.0, 21.0],
            "high": [11.0, 13.0, 21.0, 22.0],
            "low": [9.0, 11.0, 19.0, 20.0],
            "close": [10.5, 12.5, 20.5, 21.5],
            "volume": [100.0, 120.0, 200.0, 210.0],
        }
    )

    output = missing_bar_rate_frame(
        raw,
        ctx=MarketStateFrameContext(price_basis="raw", session_basis="regular"),
        calendar=DailyRegularSessionCalendarAdapter(),
        freq="1D",
    ).output_value

    a_missing = output.loc[output["asset"] == "A"].iloc[0]
    b_missing = output.loc[output["asset"] == "B"].iloc[0]
    assert a_missing["expected_bars"] == 3
    assert a_missing["observed_bars"] == 2
    assert a_missing["missing_bars"] == 1
    assert b_missing["expected_bars"] == 2
    assert b_missing["observed_bars"] == 2
    assert b_missing["missing_bars"] == 0
