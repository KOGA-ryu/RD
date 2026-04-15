from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.market_data.tick_staging import load_ticker_allowlist, stream_ticks_to_daily_bars


def main() -> None:
    args = _parse_args()
    summary = stream_ticks_to_daily_bars(
        input_path=args.input_path,
        output_dir=args.output_dir,
        ticker_allowlist=load_ticker_allowlist(args.ticker_file),
        semantic_lane=args.semantic_lane,
        market_hours_only=args.market_hours_only,
        engine=args.engine,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_path")
    parser.add_argument("output_dir")
    parser.add_argument("--ticker-file")
    parser.add_argument("--semantic-lane", default="marketdate")
    parser.add_argument("--market-hours-only", action="store_true")
    parser.add_argument("--engine", choices=("python", "duckdb"), default="python")
    return parser.parse_args()


if __name__ == "__main__":
    main()
