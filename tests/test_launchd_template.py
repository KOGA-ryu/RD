from __future__ import annotations

from pathlib import Path


def test_launchd_template_targets_nightly_massive_at_1am() -> None:
    template_path = Path("scripts/launchd/com.rudedude.nightly_massive.plist.template")
    content = template_path.read_text(encoding="utf-8")

    assert "<string>nightly-massive</string>" in content
    assert "<integer>1</integer>" in content
    assert "<integer>0</integer>" in content
    assert "<key>StartCalendarInterval</key>" in content
    assert "<key>SoftResourceLimits</key>" in content
    assert "<key>HardResourceLimits</key>" in content
    assert "<integer>4096</integer>" in content
    assert "<integer>8192</integer>" in content
