from __future__ import annotations

from pathlib import Path

import app.market_state as market_state


FORBIDDEN_FRAME_IMPORT_ROOTS = (
    "app/backtesting",
    "app/execution",
    "app/feature_store",
    "app/label_store",
    "app/market_data",
    "app/predictions",
    "app/simulation",
    "app/training",
)


def test_frame_adapter_is_not_exported_from_top_level_market_state() -> None:
    assert not hasattr(market_state, "MarketStateFrameContext")
    assert not hasattr(market_state, "simple_return_frame")
    assert not hasattr(market_state, "ewma_volatility_frame")
    assert not hasattr(market_state, "DailyRegularSessionCalendarAdapter")


def test_downstream_modules_do_not_import_frame_adapter() -> None:
    root = Path(__file__).resolve().parents[2]
    violations: list[str] = []

    for relative_root in FORBIDDEN_FRAME_IMPORT_ROOTS:
        directory = root / relative_root
        if not directory.exists():
            continue
        for path in directory.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "app.market_state.frames" in text:
                violations.append(str(path.relative_to(root)))
            if "from app.market_state import" in text and "_frame" in text:
                violations.append(str(path.relative_to(root)))

    assert violations == []
