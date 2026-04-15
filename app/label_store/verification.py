from __future__ import annotations

from app.db.connection import get_connection
from app.label_store.artifact_models import LabelSetVerification, LabelSetVerificationBatch
from app.label_store.artifacts import _list_label_set_row_payloads, get_label_set_manifest, get_label_set_summary
from app.label_store.ids import label_set_content_hash_from_id
from app.label_store.serialization import canonicalize_label_float
from app.hash_utils import sha256_json
from app.lineage import list_lineage_children


def verify_label_set(db_path: str, label_set_id: str) -> LabelSetVerification | None:
    try:
        manifest = get_label_set_manifest(db_path, label_set_id)
    except FileNotFoundError:
        return None

    summary = get_label_set_summary(db_path, label_set_id)
    row_payloads = _list_label_set_row_payloads(db_path, label_set_id)
    issues: list[str] = []

    computed_hash = _compute_label_set_manifest_content_hash(manifest, [_semantic_label_row_payload(r) for r in row_payloads])
    if computed_hash != manifest["content_hash"]:
        issues.append("label_set manifest content_hash does not match computed payload hash")

    if summary.label_set_id != manifest["label_set_id"]:
        issues.append("label set summary label_set_id does not match manifest")
    if summary.market_data_parent_id != manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]):
        issues.append("label set summary market_data_parent_id does not match manifest")
    if summary.canonical_bar_set_id != manifest.get("canonical_bar_set_id"):
        issues.append("label set summary canonical_bar_set_id does not match manifest")
    if summary.emitted_row_count != manifest["emitted_row_count"]:
        issues.append("label set summary emitted_row_count does not match manifest")
    if summary.excluded_row_count_total != manifest["excluded_row_count_total"]:
        issues.append("label set summary excluded_row_count_total does not match manifest")

    if len(row_payloads) != manifest["emitted_row_count"]:
        issues.append("label set row payload count does not match emitted_row_count")

    db_rows = _list_label_row_payloads_from_db(db_path, label_set_id)
    if row_payloads != db_rows:
        issues.append("label set row payload does not match db label_rows")

    lineage_parents = _get_parent_map(db_path, label_set_id)
    if lineage_parents.get("label_spec_id") != manifest["label_spec_id"]:
        issues.append("label set lineage label_spec_id does not match manifest")
    expected_parent_role = "canonical_bar_set_id" if manifest.get("canonical_bar_set_id") is not None else "market_data_parent_id"
    if lineage_parents.get(expected_parent_role) != manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]):
        issues.append(f"label set lineage {expected_parent_role} does not match manifest")

    return LabelSetVerification(label_set_id=label_set_id, ok=not issues, issues=tuple(issues))


def verify_label_sets_for_label_spec(
    db_path: str,
    label_spec_id: str,
    *,
    limit: int | None = None,
) -> LabelSetVerificationBatch:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")
    children = list_lineage_children(db_path, label_spec_id, child_object_class="label_set")
    label_set_ids = sorted({child["child_typed_id"] for child in children})
    verifications: list[LabelSetVerification] = []
    for label_set_id in label_set_ids:
        verification = verify_label_set(db_path, label_set_id)
        if verification is None:
            continue
        verifications.append(verification)
        if limit is not None and len(verifications) >= limit:
            break
    return LabelSetVerificationBatch(
        label_set_count_checked=len(verifications),
        ok=all(v.ok for v in verifications),
        verifications=tuple(verifications),
    )


def verify_label_sets_for_canonical_bar_set(
    db_path: str,
    canonical_bar_set_id: str,
    *,
    limit: int | None = None,
) -> LabelSetVerificationBatch:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")
    children = list_lineage_children(db_path, canonical_bar_set_id, child_object_class="label_set")
    label_set_ids = sorted({child["child_typed_id"] for child in children})
    verifications: list[LabelSetVerification] = []
    for label_set_id in label_set_ids:
        verification = verify_label_set(db_path, label_set_id)
        if verification is None:
            continue
        verifications.append(verification)
        if limit is not None and len(verifications) >= limit:
            break
    return LabelSetVerificationBatch(
        label_set_count_checked=len(verifications),
        ok=all(v.ok for v in verifications),
        verifications=tuple(verifications),
    )


def _compute_label_set_manifest_content_hash(
    manifest: dict[str, object],
    row_payloads: list[dict[str, object]],
) -> str:
    return sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "label_spec_id": manifest["label_spec_id"],
            "market_data_parent_id": manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]),
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "timeframe": manifest["timeframe"],
            "label_column_list": manifest["label_column_list"],
            "anchor_convention": manifest["anchor_convention"],
            "horizon_descriptor": manifest["horizon_descriptor"],
            "resolution_policy": manifest["resolution_policy"],
            "incomplete_horizon_policy": manifest["incomplete_horizon_policy"],
            "missing_input_policy": manifest["missing_input_policy"],
            "source_observation_count": manifest["source_observation_count"],
            "emitted_row_count": manifest["emitted_row_count"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
            "null_count_by_label": manifest["null_count_by_label"],
            "rows": row_payloads,
        }
    )


def _list_label_row_payloads_from_db(db_path: str, label_set_id: str) -> list[dict[str, object]]:
    label_set_content_hash_from_id(label_set_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                label_set_id,
                ticker,
                timeframe,
                as_of_ts,
                label_window_start_ts,
                label_window_end_ts,
                label_spec_id,
                label_spec_version,
                forward_return_5,
                forward_return_20,
                action_hold_monthly_return
            FROM label_rows
            WHERE label_set_id = ?
            ORDER BY ticker ASC, timeframe ASC, as_of_ts ASC
            """,
            (label_set_id,),
        ).fetchall()

    return [
        {
            "label_set_id": label_set_id,
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "as_of_ts": row["as_of_ts"],
            "label_window_start_ts": row["label_window_start_ts"],
            "label_window_end_ts": row["label_window_end_ts"],
            "label_spec_id": row["label_spec_id"],
            "label_spec_version": row["label_spec_version"],
            "forward_return_5": None if row["forward_return_5"] is None else canonicalize_label_float(row["forward_return_5"]),
            "forward_return_20": None if row["forward_return_20"] is None else canonicalize_label_float(row["forward_return_20"]),
            "action_hold_monthly_return": (
                None
                if row["action_hold_monthly_return"] is None
                else canonicalize_label_float(row["action_hold_monthly_return"])
            ),
        }
        for row in rows
    ]


def _get_parent_map(db_path: str, label_set_id: str) -> dict[str, str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT parent_role, parent_typed_id
            FROM parent_edges
            WHERE child_typed_id = ?
            ORDER BY parent_role ASC
            """,
            (label_set_id,),
        ).fetchall()
    return {row["parent_role"]: row["parent_typed_id"] for row in rows}


def _semantic_label_row_payload(row_payload: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in row_payload.items() if key != "label_set_id"}


__all__ = [
    "verify_label_set",
    "verify_label_sets_for_canonical_bar_set",
    "verify_label_sets_for_label_spec",
]
