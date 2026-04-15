from __future__ import annotations

from pathlib import Path


SCRIPT_PATH = Path("/Users/kogaryu/dev/rudedude/scripts/run_massive_day_batch.sh")


def test_massive_day_batch_script_uses_semantic_lane_paths_and_completion_markers() -> None:
    content = SCRIPT_PATH.read_text(encoding="utf-8")
    assert 'SEMANTIC_LANE="${SEMANTIC_LANE:-marketdate}"' in content
    assert 'staged_dir="$STAGED_ROOT/$SEMANTIC_LANE/$trade_date"' in content
    assert '[[ -f "$1/manifest.json" && -f "$1/_COMPLETE" ]]' in content
    assert '--semantic-lane "$SEMANTIC_LANE"' in content
    assert 'MARKET_HOURS_ONLY="${MARKET_HOURS_ONLY:-false}"' in content
    assert 'stage_args+=("--market-hours-only")' in content
