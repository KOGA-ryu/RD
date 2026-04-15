from __future__ import annotations

from pathlib import Path


def test_systemd_nightly_massive_templates_reference_expected_units() -> None:
    service_content = Path("scripts/systemd/rudedude-nightly-massive.service.template").read_text(encoding="utf-8")
    timer_content = Path("scripts/systemd/rudedude-nightly-massive.timer.template").read_text(encoding="utf-8")

    assert "nightly-massive" in service_content
    assert "market-snapshot-export --skip-if-no-change" in service_content
    assert "MARKET_SNAPSHOT_ROOT=__MARKET_SNAPSHOT_ROOT__" in service_content
    assert "OnCalendar=*-*-* 01:00:00" in timer_content
    assert "Unit=rudedude-nightly-massive.service" in timer_content
    assert "DB_PATH=__DB_PATH__" in service_content


def test_systemd_market_snapshot_template_references_export_command() -> None:
    content = Path("scripts/systemd/rudedude-market-snapshot.service.template").read_text(encoding="utf-8")

    assert "market-snapshot-export" in content
    assert "MARKET_SNAPSHOT_ROOT=__MARKET_SNAPSHOT_ROOT__" in content
    assert "--skip-if-no-change" in content
