from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY_ROOT = REPO_ROOT.parent / "rudedude_library" / "data" / "default"
DEFAULT_REVIEW_HUB_ROOT = REPO_ROOT.parent / "rudedude_review_hub" / "synthesis" / "textbook_engine_notes"


def resolve_library_root(explicit_root: str | None = None) -> str:
    if explicit_root:
        return str(Path(explicit_root).expanduser().resolve())
    env_root = os.environ.get("RUDEDUDE_LIBRARY_ROOT")
    if env_root:
        return str(Path(env_root).expanduser().resolve())
    return str(DEFAULT_LIBRARY_ROOT.resolve())


def search_library(
    *,
    query: str,
    mode: str = "hybrid",
    limit: int = 8,
    chapter_id: str | None = None,
    concept: str | None = None,
    library_root: str | None = None,
) -> dict[str, Any]:
    library = _load_library(resolve_library_root(library_root))
    filters = _build_filters(concept=concept, chapter_id=chapter_id)
    result = library.search(query=query, filters=filters, mode=mode, limit=limit)
    return {
        "query": query,
        "mode": result["mode"],
        "filters": filters,
        "library_root": resolve_library_root(library_root),
        "results": result["results"],
    }


def explain_topic(
    *,
    query: str,
    mode: str = "hybrid",
    limit: int = 5,
    chapter_id: str | None = None,
    concept: str | None = None,
    library_root: str | None = None,
    review_hub_root: str | None = None,
) -> dict[str, Any]:
    library = _load_library(resolve_library_root(library_root))
    filters = _build_filters(concept=concept, chapter_id=chapter_id)
    result = library.explain_topic(query=query, filters=filters, limit=limit)
    chapter_ids = sorted({citation["chapter_id"] for citation in result["citations"]})
    return {
        **result,
        "filters": filters,
        "library_root": resolve_library_root(library_root),
        "related_review_hub_notes": _review_hub_note_refs(chapter_ids, review_hub_root=review_hub_root),
    }


def build_brief(
    *,
    query: str,
    file_path: str | None = None,
    mode: str = "hybrid",
    limit: int = 5,
    chapter_id: str | None = None,
    concept: str | None = None,
    library_root: str | None = None,
    review_hub_root: str | None = None,
) -> dict[str, Any]:
    library = _load_library(resolve_library_root(library_root))
    filters = _build_filters(concept=concept, chapter_id=chapter_id)
    brief_result = library.search_build_brief(query=query, filters=filters, limit=limit)
    file_context = _read_file_context(file_path) if file_path else None
    brief = brief_result["brief"] or f"No synthesized answer available for query: {query}"
    if file_context is not None:
        brief = f"{brief}\n\nFocus file: {file_context['path']}\nContext excerpt: {file_context['excerpt']}"
    chapter_ids = sorted({citation["chapter_id"] for citation in brief_result["citations"]} | set(brief_result.get("preferred_chapters", [])))
    related_review_hub_notes = _review_hub_note_refs(chapter_ids, review_hub_root=review_hub_root)
    chapter_pack_refs = _chapter_pack_refs(related_review_hub_notes)
    note_files = [item["path"] for item in related_review_hub_notes]
    return {
        "query": query,
        "file_path": file_context["path"] if file_context is not None else None,
        "file_context": file_context,
        "brief": brief,
        "supporting_chunks": brief_result["supporting_chunks"],
        "citations": brief_result["citations"],
        "matched_concepts": brief_result["matched_concepts"],
        "concept_maps": brief_result["concept_maps"],
        "target_module_families": brief_result["target_module_families"],
        "prerequisites": brief_result["prerequisites"],
        "recommended_chapter_packs": chapter_pack_refs,
        "recommended_note_files": note_files,
        "library_root": resolve_library_root(library_root),
        "filters": brief_result["filters"],
    }


def _build_filters(*, concept: str | None, chapter_id: str | None) -> dict[str, object]:
    filters: dict[str, object] = {}
    if chapter_id:
        filters["chapter_id"] = chapter_id
    if concept:
        filters["tags"] = [{"family": "concept", "value": _canonicalize_concept_alias(concept)}]
    return filters


def _canonicalize_concept_alias(name: str) -> str:
    try:
        tags_module = importlib.import_module("rudedude_library.tags")
    except ModuleNotFoundError:
        return name.strip().lower()
    resolver = getattr(tags_module, "resolve_concept_alias", None)
    if resolver is None:
        return name.strip().lower()
    return resolver(name) or name.strip().lower()


def _load_library(root: str):
    try:
        module = importlib.import_module("rudedude_library")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "rudedude_library is not importable in this environment. Install the sibling library package into this venv first."
        ) from exc
    library_cls = getattr(module, "Library", None)
    if library_cls is None:
        raise RuntimeError("rudedude_library is installed but does not expose Library")
    return library_cls(root=root, embedding_provider=None)


def _review_hub_note_refs(chapter_ids: list[str], *, review_hub_root: str | None = None) -> list[dict[str, str]]:
    root = Path(review_hub_root).expanduser().resolve() if review_hub_root else DEFAULT_REVIEW_HUB_ROOT
    if not root.exists():
        return []
    chapter_map = _review_hub_chapter_map(root)
    note_names = [
        "00_chapter_overview.md",
        "01_core_concepts.md",
        "03_rudedude_mapping.md",
    ]
    refs: list[dict[str, str]] = []
    for chapter_id in chapter_ids:
        pack_root = chapter_map.get(chapter_id)
        if pack_root is None:
            continue
        for note_name in note_names:
            note_path = pack_root / "notes" / note_name
            if note_path.exists():
                refs.append(
                    {
                        "chapter_id": chapter_id,
                        "pack_path": str(pack_root),
                        "path": str(note_path),
                    }
                )
    return refs


def _review_hub_chapter_map(root: Path) -> dict[str, Path]:
    chapter_map: dict[str, Path] = {}
    for manifest_path in root.glob("chapter_*/manifest.json"):
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        chapter_id = payload.get("chapter_id")
        if chapter_id:
            chapter_map[chapter_id] = manifest_path.parent
    return chapter_map


def _chapter_pack_refs(note_refs: list[dict[str, str]]) -> list[str]:
    seen: list[str] = []
    for ref in note_refs:
        pack_path = ref["pack_path"]
        if pack_path not in seen:
            seen.append(pack_path)
    return seen


def _read_file_context(file_path: str) -> dict[str, str]:
    path = Path(file_path).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"file path does not exist: {path}")
    excerpt = path.read_text(encoding="utf-8")[:1200]
    excerpt = " ".join(excerpt.split())
    return {"path": str(path), "excerpt": excerpt[:400]}
