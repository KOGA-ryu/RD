from __future__ import annotations

from app.db.connection import get_connection
from app.feature_store.artifact_models import FeatureSetVerification, FeatureSetVerificationBatch
from app.feature_store.artifacts import (
    _list_feature_set_row_payloads,
    get_feature_set_manifest,
    get_feature_set_summary,
)
from app.feature_store.ids import feature_set_content_hash_from_id
from app.feature_store.retrieval import get_feature_rows
from app.hash_utils import sha256_json
from app.lineage import list_lineage_children


def verify_feature_set(
    db_path: str,
    feature_set_id: str,
) -> FeatureSetVerification | None:
    try:
        manifest = get_feature_set_manifest(db_path, feature_set_id)
    except FileNotFoundError:
        return None

    summary = get_feature_set_summary(db_path, feature_set_id)
    row_payloads = _list_feature_set_row_payloads(db_path, feature_set_id)
    semantic_row_payloads = [_semantic_feature_row_payload(row_payload) for row_payload in row_payloads]
    issues: list[str] = []

    if manifest["feature_set_id"] != feature_set_id:
        issues.append("feature set manifest feature_set_id does not match requested feature_set_id")

    computed_content_hash = _compute_feature_set_manifest_content_hash(manifest, semantic_row_payloads)
    if computed_content_hash != manifest["content_hash"]:
        issues.append("feature_set manifest content_hash does not match computed payload hash")

    if summary.feature_set_id != manifest["feature_set_id"]:
        issues.append("feature set summary feature_set_id does not match manifest")
    if summary.feature_spec_id != manifest["feature_spec_id"]:
        issues.append("feature set summary feature_spec_id does not match manifest")
    if summary.market_data_parent_id != manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]):
        issues.append("feature set summary market_data_parent_id does not match manifest")
    if summary.canonical_bar_set_id != manifest.get("canonical_bar_set_id"):
        issues.append("feature set summary canonical_bar_set_id does not match manifest")
    if summary.emitted_row_count != manifest["emitted_row_count"]:
        issues.append("feature set summary emitted_row_count does not match manifest")
    if summary.excluded_row_count_total != manifest["excluded_row_count_total"]:
        issues.append("feature set summary excluded_row_count_total does not match manifest")

    if len(row_payloads) != manifest["emitted_row_count"]:
        issues.append("feature set row payload count does not match emitted_row_count")

    db_rows = _list_feature_row_payloads_from_db(db_path, feature_set_id)
    if row_payloads != db_rows:
        issues.append("feature set row payload does not match db feature_rows")

    lineage_parents = _get_parent_map(db_path, feature_set_id)
    if lineage_parents.get("feature_spec_id") != manifest["feature_spec_id"]:
        issues.append("feature set lineage feature_spec_id does not match manifest")
    expected_parent_role = "canonical_bar_set_id" if manifest.get("canonical_bar_set_id") is not None else "market_data_parent_id"
    if lineage_parents.get(expected_parent_role) != manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]):
        issues.append(f"feature set lineage {expected_parent_role} does not match manifest")

    return FeatureSetVerification(
        feature_set_id=feature_set_id,
        ok=not issues,
        issues=tuple(issues),
    )


def verify_feature_sets_for_feature_spec(
    db_path: str,
    feature_spec_id: str,
    *,
    limit: int | None = None,
) -> FeatureSetVerificationBatch:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")

    children = list_lineage_children(db_path, feature_spec_id, child_object_class="feature_set")
    feature_set_ids = sorted({child["child_typed_id"] for child in children})
    verifications: list[FeatureSetVerification] = []
    for feature_set_id in feature_set_ids:
        verification = verify_feature_set(db_path, feature_set_id)
        if verification is None:
            continue
        verifications.append(verification)
        if limit is not None and len(verifications) >= limit:
            break

    return FeatureSetVerificationBatch(
        feature_set_count_checked=len(verifications),
        ok=all(verification.ok for verification in verifications),
        verifications=tuple(verifications),
    )


def verify_feature_sets_for_canonical_bar_set(
    db_path: str,
    canonical_bar_set_id: str,
    *,
    limit: int | None = None,
) -> FeatureSetVerificationBatch:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")

    children = list_lineage_children(db_path, canonical_bar_set_id, child_object_class="feature_set")
    feature_set_ids = sorted({child["child_typed_id"] for child in children})
    verifications: list[FeatureSetVerification] = []
    for feature_set_id in feature_set_ids:
        verification = verify_feature_set(db_path, feature_set_id)
        if verification is None:
            continue
        verifications.append(verification)
        if limit is not None and len(verifications) >= limit:
            break

    return FeatureSetVerificationBatch(
        feature_set_count_checked=len(verifications),
        ok=all(verification.ok for verification in verifications),
        verifications=tuple(verifications),
    )


def _compute_feature_set_manifest_content_hash(
    manifest: dict[str, object],
    row_payloads: list[dict[str, object]],
) -> str:
    return sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "feature_spec_id": manifest["feature_spec_id"],
            "market_data_parent_id": manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]),
            "canonical_bar_set_id": manifest["canonical_bar_set_id"],
            "timeframe": manifest["timeframe"],
            "feature_column_list": manifest["feature_column_list"],
            "anchor_convention": manifest["anchor_convention"],
            "window_type": manifest["window_type"],
            "max_lookback_bars": manifest["max_lookback_bars"],
            "warmup_policy": manifest["warmup_policy"],
            "null_policy": manifest["null_policy"],
            "missing_input_policy": manifest["missing_input_policy"],
            "source_observation_count": manifest["source_observation_count"],
            "emitted_row_count": manifest["emitted_row_count"],
            "excluded_row_count_total": manifest["excluded_row_count_total"],
            "excluded_row_count_by_reason": manifest["excluded_row_count_by_reason"],
            "null_count_by_feature": manifest["null_count_by_feature"],
            "rows": row_payloads,
        }
    )


def _list_feature_row_payloads_from_db(
    db_path: str,
    feature_set_id: str,
) -> list[dict[str, object]]:
    feature_set_content_hash_from_id(feature_set_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                feature_set_id,
                ticker,
                timeframe,
                as_of_ts,
                feature_window_start_ts,
                feature_window_end_ts,
                feature_spec_id,
                feature_spec_version,
                close_lag_1,
                close_lag_5,
                return_1,
                return_5,
                rolling_mean_5,
                rolling_std_5
            FROM feature_rows
            WHERE feature_set_id = ?
            ORDER BY ticker ASC, timeframe ASC, as_of_ts ASC
            """,
            (feature_set_id,),
        ).fetchall()

    return [
        {
            "feature_set_id": feature_set_id,
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "as_of_ts": row["as_of_ts"],
            "feature_window_start_ts": row["feature_window_start_ts"],
            "feature_window_end_ts": row["feature_window_end_ts"],
            "feature_spec_id": row["feature_spec_id"],
            "feature_spec_version": row["feature_spec_version"],
            "close_lag_1": _canonical_decimal_string(row["close_lag_1"]),
            "close_lag_5": _canonical_decimal_string(row["close_lag_5"]),
            "return_1": _canonical_decimal_string(row["return_1"]),
            "return_5": _canonical_decimal_string(row["return_5"]),
            "rolling_mean_5": _canonical_decimal_string(row["rolling_mean_5"]),
            "rolling_std_5": _canonical_decimal_string(row["rolling_std_5"]),
        }
        for row in rows
    ]


def _get_parent_map(db_path: str, feature_set_id: str) -> dict[str, str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT parent_role, parent_typed_id
            FROM parent_edges
            WHERE child_typed_id = ?
            ORDER BY parent_role ASC
            """,
            (feature_set_id,),
        ).fetchall()
    return {row["parent_role"]: row["parent_typed_id"] for row in rows}


def _canonical_decimal_string(value: float) -> str:
    from app.feature_store.serialization import canonicalize_feature_float

    return canonicalize_feature_float(value)


def _semantic_feature_row_payload(row_payload: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in row_payload.items()
        if key != "feature_set_id"
    }


__all__ = [
    "verify_feature_set",
    "verify_feature_sets_for_canonical_bar_set",
    "verify_feature_sets_for_feature_spec",
]
