from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT = REPO_ROOT / "docs/20_contracts/ticker_taxonomy_overlay_v1.md"
DOC_INDEX = REPO_ROOT / "docs/doc_index.md"
OVERLAY = REPO_ROOT / "data/ticker_taxonomy_overlay_v1.csv"


def test_ticker_taxonomy_overlay_contract_locks_keys_and_normalization_rules() -> None:
    text = CONTRACT.read_text(encoding="utf-8")

    assert "- canonical_for: ticker_taxonomy_overlay_v1_contract" in text
    assert "`data/ticker_taxonomy_overlay_v1.csv`" in text
    assert "`norm_ticker`" in text and "`norm_exchange`" in text
    assert "Duplicate `(norm_ticker, norm_exchange)` rows are a **hard failure**." in text
    assert "Only these values are allowed:" in text
    assert "`common_stock`" in text and "`adr`" in text
    assert "zero-padded 10-digit SEC CIK form" in text
    assert "`taxonomy_source` must be lowercase snake_case" in text
    assert "`taxonomy_version` must be a non-empty token" in text
    assert "`high`" in text and "`medium`" in text and "`low`" in text
    assert "No fuzzy exchange matching is allowed." in text
    assert "No fuzzy name matching is allowed in this slice." in text
    assert "must match after the same 10-digit CIK normalization" in text
    assert "`security_key` always comes from the generated identity overlay in this slice." in text
    assert "There is **no** `taxonomy_duplicate` skip reason." in text


def test_ticker_taxonomy_overlay_contract_is_discoverable_and_seeded() -> None:
    doc_index_text = DOC_INDEX.read_text(encoding="utf-8")
    overlay_text = OVERLAY.read_text(encoding="utf-8")

    assert "ticker_taxonomy_overlay_v1.md" in doc_index_text
    assert "norm_ticker,norm_exchange,instrument_class" in overlay_text
    assert "AAPL,NASDAQ,common_stock" in overlay_text
