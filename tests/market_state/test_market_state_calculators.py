from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.market_state import (
    CALCULATOR_REGISTRY,
    adjusted_price,
    average_daily_dollar_volume,
    average_daily_volume,
    average_true_range,
    beta,
    build_market_state_output,
    drawdown,
    ewma_volatility,
    get_calculator_definition,
    intraday_returns,
    log_returns,
    missing_bar_rate,
    overnight_gap_returns,
    realized_volatility,
    rolling_correlation,
    rolling_covariance,
    rolling_mean_return,
    select_price_series,
    share_turnover,
    simple_returns,
    stale_data_age_seconds,
    true_range,
    vwap,
)


def assert_series(actual: np.ndarray, expected: list[float]) -> None:
    np.testing.assert_allclose(actual, np.asarray(expected, dtype=np.float64), rtol=1e-12, atol=1e-12, equal_nan=True)


def test_adjusted_price_and_price_basis_selection_are_explicit() -> None:
    raw = [100.0, 50.0, 55.0]
    factors = [0.5, 1.0, 1.0]

    adjusted = adjusted_price(raw, factors)

    assert_series(adjusted, [50.0, 50.0, 55.0])
    assert_series(select_price_series(raw_prices=raw, adjusted_prices=adjusted, price_basis="raw"), raw)
    assert_series(select_price_series(raw_prices=raw, adjusted_prices=adjusted, price_basis="adjusted"), [50.0, 50.0, 55.0])
    with pytest.raises(ValueError, match="adjusted_prices are required"):
        select_price_series(raw_prices=raw, adjusted_prices=None, price_basis="adjusted")


def test_return_calculators_are_point_in_time_and_strict_about_positive_prices() -> None:
    prices = [100.0, 110.0, 99.0]

    assert_series(simple_returns(prices), [math.nan, 0.1, -0.1])
    assert_series(log_returns(prices), [math.nan, math.log(1.1), math.log(0.9)])
    assert_series(overnight_gap_returns([102.0, 98.0], [100.0, 100.0]), [0.02, -0.02])
    assert_series(intraday_returns([100.0, 100.0], [105.0, 95.0]), [0.05, -0.05])

    with pytest.raises(ValueError, match="prices must contain only positive values"):
        simple_returns([100.0, 0.0, 101.0])


def test_trailing_return_and_volatility_windows_are_causal() -> None:
    returns = [math.nan, 0.01, 0.03, -0.02, 0.04]

    assert_series(rolling_mean_return(returns, window=3), [math.nan, math.nan, math.nan, 0.006666666666666667, 0.016666666666666666])

    expected_std = np.std([0.01, 0.03, -0.02], ddof=1) * math.sqrt(252.0)
    actual = realized_volatility(returns, window=3)
    assert math.isnan(actual[0])
    assert math.isnan(actual[1])
    assert math.isnan(actual[2])
    assert actual[3] == pytest.approx(expected_std, abs=1e-12)

    with pytest.raises(ValueError, match="window must be greater than ddof"):
        realized_volatility([0.01, 0.02], window=1, ddof=1)


def test_ewma_volatility_uses_explicit_decay_and_annualization() -> None:
    actual = ewma_volatility([math.nan, 0.1, -0.2], decay=0.5, annualization_factor=1.0)

    assert math.isnan(actual[0])
    assert actual[1] == pytest.approx(0.1)
    assert actual[2] == pytest.approx(math.sqrt(0.025))

    with pytest.raises(ValueError, match="decay must be greater than 0 and less than 1"):
        ewma_volatility([0.1], decay=1.0)


def test_atr_keeps_gap_information() -> None:
    ranges = true_range(
        highs=[10.0, 13.0, 12.0],
        lows=[9.0, 10.0, 10.0],
        closes=[9.5, 12.0, 11.0],
    )

    assert_series(ranges, [1.0, 3.5, 2.0])
    assert_series(
        average_true_range([10.0, 13.0, 12.0], [9.0, 10.0, 10.0], [9.5, 12.0, 11.0], window=2),
        [math.nan, 2.25, 2.75],
    )

    with pytest.raises(ValueError, match="highs must be greater than or equal to lows"):
        true_range([10.0], [11.0], [10.5])


def test_relationship_calculators_align_equal_length_return_series() -> None:
    benchmark = [0.01, 0.02, 0.03, 0.04]
    asset = [0.02, 0.04, 0.06, 0.08]

    assert_series(rolling_covariance(asset, benchmark, window=3), [math.nan, math.nan, 0.0002, 0.0002])
    assert_series(rolling_correlation(asset, benchmark, window=3), [math.nan, math.nan, 1.0, 1.0])
    assert_series(beta(asset, benchmark, window=3), [math.nan, math.nan, 2.0, 2.0])

    with pytest.raises(ValueError, match="series must have the same length"):
        rolling_covariance([0.1, 0.2], [0.1], window=1, ddof=0)


def test_liquidity_calculators_keep_share_and_dollar_units_separate() -> None:
    prices = [10.0, 20.0, 40.0]
    volumes = [100.0, 200.0, 300.0]

    assert vwap(prices, volumes) == pytest.approx((1000.0 + 4000.0 + 12000.0) / 600.0)
    assert_series(average_daily_volume(volumes, window=2), [math.nan, 150.0, 250.0])
    assert_series(average_daily_dollar_volume(prices, volumes, window=2), [math.nan, 2500.0, 8000.0])
    assert_series(share_turnover(volumes, [1000.0, 1000.0, 600.0]), [0.1, 0.2, 0.5])

    with pytest.raises(ValueError, match="total volume must be positive"):
        vwap([10.0], [0.0])


def test_drawdown_is_path_dependent() -> None:
    assert_series(drawdown([100.0, 120.0, 90.0, 130.0, 104.0]), [0.0, 0.0, -0.25, 0.0, -0.2])


def test_health_calculators_use_expected_counts_and_timezone_aware_timestamps() -> None:
    now = datetime(2026, 4, 15, 15, 0, tzinfo=timezone.utc)
    last_seen = now - timedelta(minutes=7)

    assert missing_bar_rate(expected_bars=100, observed_bars=97) == pytest.approx(0.03)
    assert stale_data_age_seconds(now=now, last_seen_timestamp=last_seen) == pytest.approx(420.0)

    with pytest.raises(ValueError, match="observed_bars cannot exceed expected_bars"):
        missing_bar_rate(expected_bars=10, observed_bars=11)
    with pytest.raises(ValueError, match="now must be timezone-aware"):
        stale_data_age_seconds(now=datetime(2026, 4, 15), last_seen_timestamp=last_seen)


def test_output_envelope_preserves_calculator_metadata() -> None:
    timestamp = datetime(2026, 4, 15, tzinfo=timezone.utc)

    output = build_market_state_output(
        calculator_name="realized_volatility",
        inputs={"return_series": "AAPL.close_to_close"},
        parameters={"ddof": 1},
        output_value=0.2,
        output_timestamp=timestamp,
        window=20,
        price_basis="adjusted",
        session_basis="regular",
        annualization_basis="252_daily",
        quality_flags=["complete_window"],
    )

    assert output.calculator_name == "realized_volatility"
    assert output.price_basis == "adjusted"
    assert output.session_basis == "regular"
    assert output.quality_flags == ("complete_window",)


def test_registry_covers_pack_1_calculators_and_keeps_use_class_explicit() -> None:
    expected = {
        "adjusted_price",
        "simple_return",
        "log_return",
        "overnight_gap_return",
        "intraday_return",
        "rolling_mean_return",
        "realized_volatility",
        "ewma_volatility",
        "average_true_range",
        "rolling_correlation",
        "rolling_covariance",
        "beta",
        "vwap",
        "average_daily_volume",
        "average_daily_dollar_volume",
        "share_turnover",
        "drawdown",
        "missing_bar_rate",
        "stale_data_age",
    }

    assert set(CALCULATOR_REGISTRY) == expected
    assert get_calculator_definition("missing_bar_rate").use == "observability"
    assert get_calculator_definition("rolling_correlation").use == "research_only"
    assert all(definition.causal for definition in CALCULATOR_REGISTRY.values())
