from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.library_assistant.service import build_brief, explain_topic, resolve_library_root, search_library


class StubLibrary:
    def __init__(self, *, root: str, embedding_provider=None) -> None:
        self.root = root
        self.embedding_provider = embedding_provider

    def search(self, query: str, filters: dict[str, object] | None = None, mode: str = "hybrid", limit: int = 8):
        return {
            "mode": mode,
            "results": [
                {
                    "chunk_id": "chk_001",
                    "chapter_id": "ch_16",
                    "title_path": "Spectral Theorems > Rayleigh Quotient",
                    "content": "The Rayleigh quotient approximates an eigenvalue.",
                    "citation": {"work_id": "work_001", "chapter_id": "ch_16", "chunk_id": "chk_001"},
                    "matched_tags": [{"family": "concept", "value": "rayleigh_quotient"}],
                    "lexical_score": 2.0,
                }
            ][:limit],
        }

    def explain_topic(self, query: str, filters: dict[str, object] | None = None, limit: int = 5):
        return {
            "query": query,
            "mode": "hybrid",
            "answer": "The Rayleigh quotient gives a scalar score for a vector under an operator.",
            "supporting_chunks": self.search(query, filters=filters, limit=limit)["results"],
            "citations": [{"work_id": "work_001", "chapter_id": "ch_16", "chunk_id": "chk_001"}],
            "matched_concepts": ["rayleigh_quotient"],
        }

    def search_build_brief(self, query: str, filters: dict[str, object] | None = None, limit: int = 5):
        return {
            "query": query,
            "mode": "hybrid",
            "brief": "rayleigh_quotient: The Rayleigh quotient gives a scalar score for a vector under an operator.\n\nTargets: rayleigh_quotient -> spectral_methods, training_diagnostics",
            "matched_concepts": ["rayleigh_quotient"],
            "concept_maps": [
                {
                    "concept": "rayleigh_quotient",
                    "target_module_families": ["spectral_methods", "training_diagnostics"],
                    "prerequisites": ["linear_map", "eigenvalue"],
                    "preferred_chapters": ["ch_16", "ch_17"],
                }
            ],
            "target_module_families": ["spectral_methods", "training_diagnostics"],
            "prerequisites": ["eigenvalue", "linear_map"],
            "preferred_chapters": ["ch_16", "ch_17"],
            "supporting_chunks": self.search(query, filters=filters, limit=limit)["results"],
            "citations": [{"work_id": "work_001", "chapter_id": "ch_16", "chunk_id": "chk_001"}],
            "filters": filters or {},
        }


class StubTagsModule:
    @staticmethod
    def resolve_concept_alias(name: str) -> str | None:
        if name == "rayleigh quotient":
            return "rayleigh_quotient"
        return None


class StubLibraryModule:
    Library = StubLibrary


def test_resolve_library_root_prefers_explicit_then_env(monkeypatch, tmp_path: Path) -> None:
    explicit = tmp_path / "explicit"
    env_root = tmp_path / "env"
    monkeypatch.setenv("RUDEDUDE_LIBRARY_ROOT", str(env_root))

    assert resolve_library_root(str(explicit)) == str(explicit.resolve())
    assert resolve_library_root(None) == str(env_root.resolve())


def test_search_explain_and_build_brief_use_library_and_review_hub(monkeypatch, tmp_path: Path) -> None:
    review_root = tmp_path / "review_hub"
    pack_root = review_root / "chapter_016_spectral_theorems_in_euclidean_and"
    (pack_root / "notes").mkdir(parents=True)
    manifest = {"chapter_id": "ch_16"}
    (pack_root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for note_name in ["00_chapter_overview.md", "01_core_concepts.md", "03_rudedude_mapping.md"]:
        (pack_root / "notes" / note_name).write_text("# note\n", encoding="utf-8")

    target_file = tmp_path / "spectral_core.py"
    target_file.write_text("def rayleigh():\n    return 1\n", encoding="utf-8")

    def fake_import_module(name: str):
        if name == "rudedude_library":
            return StubLibraryModule
        if name == "rudedude_library.tags":
            return StubTagsModule
        raise ModuleNotFoundError(name)

    monkeypatch.setattr("app.library_assistant.service.importlib.import_module", fake_import_module)

    search_result = search_library(
        query="rayleigh quotient",
        concept="rayleigh quotient",
        library_root=str(tmp_path / "library"),
    )
    assert search_result["filters"] == {"tags": [{"family": "concept", "value": "rayleigh_quotient"}]}
    assert search_result["results"][0]["chapter_id"] == "ch_16"

    explain_result = explain_topic(
        query="rayleigh quotient",
        library_root=str(tmp_path / "library"),
        review_hub_root=str(review_root),
    )
    assert explain_result["matched_concepts"] == ["rayleigh_quotient"]
    assert len(explain_result["related_review_hub_notes"]) == 3

    brief_result = build_brief(
        query="rayleigh quotient",
        file_path=str(target_file),
        library_root=str(tmp_path / "library"),
        review_hub_root=str(review_root),
    )
    assert brief_result["file_path"] == str(target_file.resolve())
    assert brief_result["recommended_chapter_packs"] == [str(pack_root)]
    assert len(brief_result["recommended_note_files"]) == 3
    assert "Focus file:" in brief_result["brief"]
    assert brief_result["target_module_families"] == ["spectral_methods", "training_diagnostics"]
    assert brief_result["prerequisites"] == ["eigenvalue", "linear_map"]


def test_missing_library_package_fails_clearly(monkeypatch, tmp_path: Path) -> None:
    def fake_import_module(name: str):
        raise ModuleNotFoundError(name)

    monkeypatch.setattr("app.library_assistant.service.importlib.import_module", fake_import_module)

    with pytest.raises(RuntimeError, match="rudedude_library is not importable"):
        search_library(query="svd", library_root=str(tmp_path / "library"))
