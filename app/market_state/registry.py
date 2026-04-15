from __future__ import annotations

from app.market_state.types import CalculatorDefinition


CALCULATOR_REGISTRY: dict[str, CalculatorDefinition] = {
    "adjusted_price": CalculatorDefinition(
        name="adjusted_price",
        module="app.market_state.prices",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=False,
    ),
    "simple_return": CalculatorDefinition(
        name="simple_return",
        module="app.market_state.returns",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=False,
    ),
    "log_return": CalculatorDefinition(
        name="log_return",
        module="app.market_state.returns",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=False,
    ),
    "overnight_gap_return": CalculatorDefinition(
        name="overnight_gap_return",
        module="app.market_state.returns",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=True,
    ),
    "intraday_return": CalculatorDefinition(
        name="intraday_return",
        module="app.market_state.returns",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=True,
    ),
    "rolling_mean_return": CalculatorDefinition(
        name="rolling_mean_return",
        module="app.market_state.volatility",
        use="research_and_live",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "realized_volatility": CalculatorDefinition(
        name="realized_volatility",
        module="app.market_state.volatility",
        use="research_and_live",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "ewma_volatility": CalculatorDefinition(
        name="ewma_volatility",
        module="app.market_state.volatility",
        use="research_and_live",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "average_true_range": CalculatorDefinition(
        name="average_true_range",
        module="app.market_state.volatility",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=True,
    ),
    "rolling_correlation": CalculatorDefinition(
        name="rolling_correlation",
        module="app.market_state.relationships",
        use="research_only",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "rolling_covariance": CalculatorDefinition(
        name="rolling_covariance",
        module="app.market_state.relationships",
        use="research_only",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "beta": CalculatorDefinition(
        name="beta",
        module="app.market_state.relationships",
        use="research_only",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=False,
    ),
    "vwap": CalculatorDefinition(
        name="vwap",
        module="app.market_state.liquidity",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=True,
    ),
    "average_daily_volume": CalculatorDefinition(
        name="average_daily_volume",
        module="app.market_state.liquidity",
        use="research_and_live",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=True,
    ),
    "average_daily_dollar_volume": CalculatorDefinition(
        name="average_daily_dollar_volume",
        module="app.market_state.liquidity",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=True,
    ),
    "share_turnover": CalculatorDefinition(
        name="share_turnover",
        module="app.market_state.liquidity",
        use="research_and_live",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=True,
    ),
    "drawdown": CalculatorDefinition(
        name="drawdown",
        module="app.market_state.volatility",
        use="research_and_live",
        causal=True,
        requires_price_basis=True,
        requires_session_basis=False,
    ),
    "missing_bar_rate": CalculatorDefinition(
        name="missing_bar_rate",
        module="app.market_state.health",
        use="observability",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=True,
    ),
    "stale_data_age": CalculatorDefinition(
        name="stale_data_age",
        module="app.market_state.health",
        use="observability",
        causal=True,
        requires_price_basis=False,
        requires_session_basis=True,
    ),
}


def get_calculator_definition(name: str) -> CalculatorDefinition:
    try:
        return CALCULATOR_REGISTRY[name]
    except KeyError as exc:
        raise KeyError(f"unknown market-state calculator: {name}") from exc


__all__ = ["CALCULATOR_REGISTRY", "get_calculator_definition"]
