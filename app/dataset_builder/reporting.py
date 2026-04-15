from __future__ import annotations

from typing import Any

from app.dataset_builder.artifacts import get_dataset_build_manifest
from app.dataset_builder.retrieval import get_dataset_fold_memberships


def inspect_dataset_build(
    *,
    db_path: str,
    dataset_build_id: str,
) -> dict[str, Any]:
    manifest = get_dataset_build_manifest(db_path, dataset_build_id)
    memberships = get_dataset_fold_memberships(db_path, dataset_build_id)
    eligible_dates = sorted({membership.as_of_ts[:10] for membership in memberships})
    fold_windows = manifest.get("split_config", {}).get("fold_definition_payload", {}).get("folds", [])
    return {
        "dataset_build_id": dataset_build_id,
        "market_data_parent_id": manifest.get("market_data_parent_id", manifest.get("canonical_bar_set_id")),
        "canonical_bar_set_id": manifest.get("canonical_bar_set_id"),
        "row_count_total": manifest["row_count_total"],
        "eligible_date_count": len(eligible_dates),
        "eligible_date_start": None if not eligible_dates else eligible_dates[0],
        "eligible_date_end": None if not eligible_dates else eligible_dates[-1],
        "membership_count_total": manifest["membership_count_total"],
        "membership_count_by_fold_and_split": manifest["membership_count_by_fold_and_split"],
        "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
        "excluded_membership_count_by_reason": manifest["excluded_membership_count_by_reason"],
        "fold_windows": fold_windows,
    }


__all__ = ["inspect_dataset_build"]
