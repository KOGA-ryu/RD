from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.lineage.registry import (
    get_lineage_registry_entry,
    list_lineage_children,
    list_lineage_materializations,
    list_lineage_parents,
    list_lineage_registry_entries,
)


@dataclass(frozen=True)
class LineageRegistryEntryVerification:
    typed_id: str
    object_class: str
    ok: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class LineageGraphVerification:
    entry_count_checked: int
    ok: bool
    verifications: tuple[LineageRegistryEntryVerification, ...]


_ENTRY_RULES: dict[str, dict[str, object]] = {
    "raw_market_data_batch": {
        "id_family": "deterministic_artifact",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "canonical_bar_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "canonical_bar_set": {
        "id_family": "deterministic_artifact",
        "parent_roles": ("canonical_bar_spec_id", "raw_market_data_batch_id"),
        "parent_object_classes": {
            "canonical_bar_spec_id": "canonical_bar_spec",
            "raw_market_data_batch_id": "raw_market_data_batch",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "import_run": {
        "id_family": "execution_run",
        "parent_roles": ("canonical_bar_spec_id", "raw_market_data_batch_id"),
        "parent_object_classes": {
            "canonical_bar_spec_id": "canonical_bar_spec",
            "raw_market_data_batch_id": "raw_market_data_batch",
        },
        "fingerprint_keys": (),
        "materialized": "when_content_hash_present",
    },
    "rejected_raw_row_log": {
        "id_family": "execution_derived_artifact",
        "parent_roles": ("import_run_id",),
        "parent_object_classes": {"import_run_id": "import_run"},
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "feature_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "feature_set": {
        "id_family": "deterministic_artifact",
        "parent_roles": ("canonical_bar_set_id", "feature_spec_id"),
        "parent_object_classes": {
            "canonical_bar_set_id": "canonical_bar_set",
            "feature_spec_id": "feature_spec",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "label_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "label_set": {
        "id_family": "deterministic_artifact",
        "parent_roles": ("canonical_bar_set_id", "label_spec_id"),
        "parent_object_classes": {
            "canonical_bar_set_id": "canonical_bar_set",
            "label_spec_id": "label_spec",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "dataset_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "split_config": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "dataset_build": {
        "id_family": "deterministic_artifact",
        "parent_roles": ("dataset_spec_id", "feature_set_id", "label_set_id", "split_config_id"),
        "parent_object_classes": {
            "dataset_spec_id": "dataset_spec",
            "feature_set_id": "feature_set",
            "label_set_id": "label_set",
            "split_config_id": "split_config",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "training_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "training_run": {
        "id_family": "execution_run",
        "parent_roles": ("dataset_build_id", "training_spec_id"),
        "parent_object_classes": {
            "dataset_build_id": "dataset_build",
            "training_spec_id": "training_spec",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "model_artifact": {
        "id_family": "execution_derived_artifact",
        "parent_roles": ("training_run_id",),
        "parent_object_classes": {"training_run_id": "training_run"},
        "fingerprint_keys": ("artifact_hash",),
        "materialized": True,
    },
    "prediction_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "prediction_run": {
        "id_family": "execution_run",
        "parent_roles": ("dataset_build_id", "model_artifact_id", "prediction_spec_id"),
        "parent_object_classes": {
            "dataset_build_id": "dataset_build",
            "model_artifact_id": "model_artifact",
            "prediction_spec_id": "prediction_spec",
            "market_data_parent_id": ("canonical_bar_set", "market_history_slice"),
            "source_prediction_artifact_id": "prediction_artifact",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "prediction_artifact": {
        "id_family": "execution_derived_artifact",
        "parent_roles": ("prediction_run_id",),
        "parent_object_classes": {"prediction_run_id": "prediction_run"},
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "simulation_spec": {
        "id_family": "definition_or_config",
        "parent_roles": (),
        "parent_object_classes": {},
        "fingerprint_keys": ("content_hash",),
        "materialized": False,
    },
    "simulation_run": {
        "id_family": "execution_run",
        "parent_roles": ("prediction_artifact_id", "simulation_spec_id"),
        "parent_object_classes": {
            "prediction_artifact_id": "prediction_artifact",
            "simulation_spec_id": "simulation_spec",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
    "execution_run": {
        "id_family": "execution_run",
        "parent_roles": ("prediction_artifact_id",),
        "parent_object_classes": {
            "prediction_artifact_id": "prediction_artifact",
            "simulation_run_id": "simulation_run",
        },
        "fingerprint_keys": ("content_hash",),
        "materialized": True,
    },
}


def verify_lineage_registry_entry(db_path: str, typed_id: str) -> LineageRegistryEntryVerification | None:
    entry = get_lineage_registry_entry(db_path, typed_id)
    if entry is None:
        return None

    issues: list[str] = []
    object_class = entry["object_class"]
    rules = _ENTRY_RULES.get(object_class)
    if rules is None:
        issues.append("registry entry object_class is not recognized by phase-08 verification")
    else:
        expected_id_family = str(rules["id_family"])
        if entry["id_family"] != expected_id_family:
            issues.append("registry entry id_family does not match object-class contract")

        parent_map = dict(entry["direct_parent_map"])
        expected_parent_roles = tuple(rules["parent_roles"])
        actual_parent_roles = tuple(sorted(parent_map.keys()))
        if object_class == "prediction_run" and any(role.startswith("source_prediction_artifact_id__") for role in parent_map):
            expected_roles = tuple(
                sorted(
                    [
                        *(role for role in parent_map if role.startswith("source_prediction_artifact_id__")),
                        "market_data_parent_id",
                        "prediction_spec_id",
                    ]
                )
            )
            if actual_parent_roles != expected_roles:
                issues.append("registry entry direct_parent_map roles do not match object-class contract")
        elif object_class == "prediction_run" and "source_prediction_artifact_id" in parent_map:
            if actual_parent_roles != ("market_data_parent_id", "prediction_spec_id", "source_prediction_artifact_id"):
                issues.append("registry entry direct_parent_map roles do not match object-class contract")
        elif object_class == "prediction_run" and "market_data_parent_id" in parent_map:
            if actual_parent_roles != ("market_data_parent_id", "prediction_spec_id"):
                issues.append("registry entry direct_parent_map roles do not match object-class contract")
        elif object_class == "execution_run" and "simulation_run_id" in parent_map:
            if actual_parent_roles != ("prediction_artifact_id", "simulation_run_id"):
                issues.append("registry entry direct_parent_map roles do not match object-class contract")
        elif actual_parent_roles != expected_parent_roles:
            issues.append("registry entry direct_parent_map roles do not match object-class contract")

        parent_edges = list_lineage_parents(db_path, typed_id)
        edge_parent_map = {row["parent_role"]: row["parent_typed_id"] for row in parent_edges}
        if edge_parent_map != parent_map:
            issues.append("registry entry direct_parent_map does not match stored parent_edges")

        expected_parent_object_classes = dict(rules["parent_object_classes"])
        for parent_role, parent_typed_id in sorted(parent_map.items()):
            parent_entry = get_lineage_registry_entry(db_path, parent_typed_id)
            if parent_entry is None:
                issues.append(f"registry entry parent does not exist: {parent_role}")
                continue
            expected_parent_object_class = expected_parent_object_classes.get(parent_role)
            if (
                expected_parent_object_class is not None
            ):
                if isinstance(expected_parent_object_class, tuple):
                    if parent_entry["object_class"] not in expected_parent_object_class:
                        issues.append(
                            f"registry entry parent object_class does not match parent-role contract: {parent_role}"
                        )
                elif parent_entry["object_class"] != expected_parent_object_class:
                    issues.append(
                        f"registry entry parent object_class does not match parent-role contract: {parent_role}"
                    )

        for fingerprint_key in tuple(rules["fingerprint_keys"]):
            if not entry["fingerprint_map"].get(fingerprint_key):
                issues.append(f"registry entry fingerprint_map is missing required key: {fingerprint_key}")

        if _materialization_required(entry, rules):
            materializations = list_lineage_materializations(db_path, typed_id)
            if not materializations:
                issues.append("registry entry is missing required materialization_record")
            for materialization in materializations:
                storage_references = materialization["storage_references"]
                if not storage_references:
                    issues.append("materialization_record has empty storage_references")
                for reference_name, reference_value in sorted(storage_references.items()):
                    if isinstance(reference_value, str) and "path" in reference_name:
                        if not Path(reference_value).exists():
                            issues.append(
                                f"materialization storage reference does not exist: {reference_name}"
                            )

    issues.extend(_phase_specific_issues(db_path, entry))

    return LineageRegistryEntryVerification(
        typed_id=typed_id,
        object_class=object_class,
        ok=not issues,
        issues=tuple(issues),
    )


def verify_lineage_graph(
    db_path: str,
    *,
    root_typed_id: str | None = None,
    object_class: str | None = None,
    limit: int | None = None,
) -> LineageGraphVerification:
    if root_typed_id is not None and get_lineage_registry_entry(db_path, root_typed_id) is None:
        return LineageGraphVerification(
            entry_count_checked=1,
            ok=False,
            verifications=(
                LineageRegistryEntryVerification(
                    typed_id=root_typed_id,
                    object_class="missing",
                    ok=False,
                    issues=("root_typed_id does not exist",),
                ),
            ),
        )
    typed_ids = (
        _collect_descendant_typed_ids(db_path, root_typed_id)
        if root_typed_id is not None
        else [entry["typed_id"] for entry in list_lineage_registry_entries(db_path)]
    )
    if object_class is not None:
        typed_ids = [
            typed_id
            for typed_id in typed_ids
            if (entry := get_lineage_registry_entry(db_path, typed_id)) is not None and entry["object_class"] == object_class
        ]
    if limit is not None:
        typed_ids = typed_ids[:limit]

    verifications: list[LineageRegistryEntryVerification] = []
    for typed_id in typed_ids:
        verification = verify_lineage_registry_entry(db_path, typed_id)
        if verification is not None:
            verifications.append(verification)

    return LineageGraphVerification(
        entry_count_checked=len(verifications),
        ok=all(item.ok for item in verifications),
        verifications=tuple(verifications),
    )


def _collect_descendant_typed_ids(db_path: str, root_typed_id: str) -> list[str]:
    pending = [root_typed_id]
    seen: set[str] = set()
    ordered: list[str] = []
    while pending:
        typed_id = pending.pop(0)
        if typed_id in seen:
            continue
        seen.add(typed_id)
        ordered.append(typed_id)
        children = list_lineage_children(db_path, typed_id)
        for child_typed_id in sorted({child["child_typed_id"] for child in children}):
            if child_typed_id not in seen:
                pending.append(child_typed_id)
    return ordered


def _materialization_required(entry: dict[str, object], rules: dict[str, object]) -> bool:
    policy = rules["materialized"]
    if policy is True:
        return True
    if policy is False:
        return False
    if policy == "when_content_hash_present":
        fingerprint_map = entry["fingerprint_map"]
        assert isinstance(fingerprint_map, dict)
        return bool(fingerprint_map.get("content_hash"))
    raise ValueError(f"unsupported materialization policy: {policy}")


def _phase_specific_issues(db_path: str, entry: dict[str, object]) -> list[str]:
    object_class = str(entry["object_class"])
    typed_id = str(entry["typed_id"])

    if object_class == "dataset_build":
        from app.dataset_builder import verify_dataset_build

        return _prefixed_issues("dataset_builder", verify_dataset_build(db_path, typed_id))
    if object_class == "feature_set":
        from app.feature_store import verify_feature_set

        return _prefixed_issues("feature_store", verify_feature_set(db_path, typed_id))
    if object_class == "label_set":
        from app.label_store import verify_label_set

        return _prefixed_issues("label_store", verify_label_set(db_path, typed_id))
    if object_class == "training_run":
        from app.training import verify_training_run

        return _prefixed_issues("training", verify_training_run(db_path, typed_id))
    if object_class == "prediction_run":
        from app.predictions import verify_prediction_run

        return _prefixed_issues("predictions", verify_prediction_run(db_path, typed_id))
    if object_class == "simulation_run":
        from app.simulation import verify_simulation_run

        return _prefixed_issues("simulation", verify_simulation_run(db_path, typed_id))
    return []


def _prefixed_issues(prefix: str, verification: object) -> list[str]:
    if verification is None:
        return [f"{prefix}: verification returned no result"]
    if isinstance(verification, dict):
        if verification.get("ok", False):
            return []
        return [f"{prefix}: {issue}" for issue in verification.get("issues", ())]
    if getattr(verification, "ok", False):
        return []
    return [f"{prefix}: {issue}" for issue in getattr(verification, "issues", ())]
