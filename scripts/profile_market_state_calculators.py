#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.market_state import realized_volatility, simple_returns
from app.market_state.frames import MarketStateFrameContext, realized_volatility_frame, simple_return_frame


def _build_bars(*, assets: int, bars: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    asset_names = [f"S{index:05d}" for index in range(assets)]
    dates = pd.date_range("2025-01-02", periods=bars, freq="B", tz="UTC")

    rows: list[pd.DataFrame] = []
    for asset in asset_names:
        returns = rng.normal(loc=0.0002, scale=0.015, size=bars)
        close = 100.0 * np.cumprod(1.0 + returns)
        open_price = close * (1.0 + rng.normal(loc=0.0, scale=0.002, size=bars))
        high = np.maximum(open_price, close) * (1.0 + rng.uniform(0.0, 0.01, size=bars))
        low = np.minimum(open_price, close) * (1.0 - rng.uniform(0.0, 0.01, size=bars))
        volume = rng.integers(100_000, 5_000_000, size=bars).astype(np.float64)
        rows.append(
            pd.DataFrame(
                {
                    "asset": asset,
                    "ts": dates,
                    "open": open_price,
                    "high": high,
                    "low": low,
                    "close": close,
                    "volume": volume,
                    "adj_factor": 1.0,
                    "shares_outstanding": 100_000_000.0,
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def _time_call(func) -> tuple[float, Any]:
    start = time.perf_counter()
    result = func()
    return time.perf_counter() - start, result


def _run_kernel_baseline(bars: pd.DataFrame, *, window: int) -> None:
    for _, group in bars.groupby("asset", sort=False):
        closes = group["close"].to_numpy(dtype=np.float64)
        returns = simple_returns(closes)
        realized_volatility(returns, window=window, annualization_factor=252.0)


def _run_frame_adapter(bars: pd.DataFrame, *, window: int) -> None:
    ctx = MarketStateFrameContext(price_basis="raw")
    simple_return_frame(bars, ctx=ctx)
    realized_volatility_frame(bars, ctx=ctx, window=window)


def main() -> int:
    parser = argparse.ArgumentParser(description="Profile Pack 1 market-state frame adapter overhead.")
    parser.add_argument("--assets", type=int, default=500)
    parser.add_argument("--bars", type=int, default=252)
    parser.add_argument("--window", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.assets <= 0:
        raise SystemExit("--assets must be positive")
    if args.bars <= 0:
        raise SystemExit("--bars must be positive")
    if args.window <= 0:
        raise SystemExit("--window must be positive")

    bars = _build_bars(assets=args.assets, bars=args.bars, seed=args.seed)
    kernel_seconds, _ = _time_call(lambda: _run_kernel_baseline(bars, window=args.window))
    frame_seconds, _ = _time_call(lambda: _run_frame_adapter(bars, window=args.window))

    summary = {
        "benchmark": "market_state_frame_adapter_awareness",
        "assets": args.assets,
        "bars_per_asset": args.bars,
        "rows": int(len(bars)),
        "window": args.window,
        "kernel_seconds": round(kernel_seconds, 6),
        "frame_seconds": round(frame_seconds, 6),
        "frame_to_kernel_ratio": round(frame_seconds / kernel_seconds, 6) if kernel_seconds else None,
        "semantic_class": "synthetic_row_wise_parity_scope",
        "merge_gate": "non_blocking_unless_pathological",
        "note": "Synthetic awareness benchmark only; not a downstream integration authorization.",
    }

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        for key, value in summary.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
