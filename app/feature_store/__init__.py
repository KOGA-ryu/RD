from app.feature_store.artifact_models import FeatureRow, FeatureSetSummary
from app.feature_store.artifacts import (
    get_feature_set_manifest,
    get_feature_set_summary,
    get_feature_store_artifact_root,
    list_feature_set_artifact_rows,
)
from app.feature_store.feature_spec import (
    FeatureSpec,
    get_default_feature_spec,
    get_default_ml_strategy_feature_spec,
    get_feature_spec,
)
from app.feature_store.materialize import materialize_feature_set
from app.feature_store.retrieval import get_feature_row, get_feature_rows
from app.feature_store.verification import (
    verify_feature_set,
    verify_feature_sets_for_canonical_bar_set,
    verify_feature_sets_for_feature_spec,
)
from app.lineage import (
    get_lineage_registry_entry,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
)


def list_feature_set_summaries_for_feature_spec(
    db_path: str,
    feature_spec_id: str,
    limit: int | None = None,
) -> list[FeatureSetSummary]:
    return _list_feature_set_summaries_for_parent(
        db_path,
        parent_typed_id=feature_spec_id,
        limit=limit,
    )


def list_feature_set_summaries_for_canonical_bar_set(
    db_path: str,
    canonical_bar_set_id: str,
    limit: int | None = None,
) -> list[FeatureSetSummary]:
    return _list_feature_set_summaries_for_parent(
        db_path,
        parent_typed_id=canonical_bar_set_id,
        limit=limit,
    )


def _list_feature_set_summaries_for_parent(
    db_path: str,
    *,
    parent_typed_id: str,
    limit: int | None,
) -> list[FeatureSetSummary]:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")
    children = list_lineage_children(db_path, parent_typed_id, child_object_class="feature_set")
    feature_set_ids = sorted({child["child_typed_id"] for child in children})
    summaries = [get_feature_set_summary(db_path, feature_set_id) for feature_set_id in feature_set_ids]
    return summaries if limit is None else summaries[:limit]


__all__ = [
    "FeatureRow",
    "FeatureSetSummary",
    "FeatureSpec",
    "get_default_feature_spec",
    "get_default_ml_strategy_feature_spec",
    "get_feature_row",
    "get_feature_rows",
    "get_feature_set_manifest",
    "get_feature_set_summary",
    "get_feature_spec",
    "get_feature_store_artifact_root",
    "list_feature_set_artifact_rows",
    "get_lineage_registry_entry",
    "list_feature_set_summaries_for_canonical_bar_set",
    "list_feature_set_summaries_for_feature_spec",
    "list_lineage_children",
    "list_lineage_materializations",
    "list_lineage_parents",
    "materialize_feature_set",
    "verify_feature_set",
    "verify_feature_sets_for_canonical_bar_set",
    "verify_feature_sets_for_feature_spec",
]
