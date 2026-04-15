from app.label_store.artifact_models import LabelRow, LabelSetSummary
from app.label_store.artifacts import (
    get_label_set_manifest,
    get_label_set_summary,
    get_label_store_artifact_root,
    list_label_set_artifact_rows,
)
from app.label_store.label_spec import LabelSpec, get_default_label_spec, get_default_ml_strategy_label_spec, get_label_spec
from app.label_store.materialize import materialize_label_set
from app.label_store.retrieval import get_label_row, get_label_rows
from app.label_store.verification import (
    verify_label_set,
    verify_label_sets_for_canonical_bar_set,
    verify_label_sets_for_label_spec,
)
from app.lineage import (
    get_lineage_registry_entry,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
)


def list_label_set_summaries_for_label_spec(
    db_path: str,
    label_spec_id: str,
    limit: int | None = None,
) -> list[LabelSetSummary]:
    return _list_label_set_summaries_for_parent(
        db_path,
        parent_typed_id=label_spec_id,
        limit=limit,
    )


def list_label_set_summaries_for_canonical_bar_set(
    db_path: str,
    canonical_bar_set_id: str,
    limit: int | None = None,
) -> list[LabelSetSummary]:
    return _list_label_set_summaries_for_parent(
        db_path,
        parent_typed_id=canonical_bar_set_id,
        limit=limit,
    )


def _list_label_set_summaries_for_parent(
    db_path: str,
    *,
    parent_typed_id: str,
    limit: int | None,
) -> list[LabelSetSummary]:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be > 0")
    children = list_lineage_children(db_path, parent_typed_id, child_object_class="label_set")
    label_set_ids = sorted({child["child_typed_id"] for child in children})
    summaries = [get_label_set_summary(db_path, label_set_id) for label_set_id in label_set_ids]
    return summaries if limit is None else summaries[:limit]


__all__ = [
    "LabelRow",
    "LabelSetSummary",
    "LabelSpec",
    "get_default_label_spec",
    "get_default_ml_strategy_label_spec",
    "get_label_row",
    "get_label_rows",
    "get_label_set_manifest",
    "get_label_set_summary",
    "get_label_spec",
    "get_label_store_artifact_root",
    "list_label_set_artifact_rows",
    "get_lineage_registry_entry",
    "list_label_set_summaries_for_canonical_bar_set",
    "list_label_set_summaries_for_label_spec",
    "list_lineage_children",
    "list_lineage_materializations",
    "list_lineage_parents",
    "materialize_label_set",
    "verify_label_set",
    "verify_label_sets_for_canonical_bar_set",
    "verify_label_sets_for_label_spec",
]
