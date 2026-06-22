#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oh 细纲 Markdown → webnovel chapter/review contract JSON（Phase 2）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))
if str(_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_DIR))

from oh_compat import CONSISTENCY_ENGINE_VERSION, resolve_consistency_mode  # noqa: E402
from oh_blueprint_parser import build_chapter_directive, load_oh_blueprint  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402

from data_modules.runtime_contract_builder import RuntimeContractBuilder  # noqa: E402
from data_modules.story_contracts import (  # noqa: E402
    StoryContractPaths,
    persist_runtime_contracts,
    write_json,
)


def _chapter_focus(directive: dict[str, Any], chapter_title: str) -> str:
    for key in ("goal", "main_line", "highlight"):
        value = str(directive.get(key) or "").strip()
        if value:
            return value
    return chapter_title or "待补充"


def _build_review_contract(
    chapter: int,
    directive: dict[str, Any],
    *,
    base_review: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base = dict(base_review or {})
    must_check = list(
        directive.get("must_cover_nodes")
        or base.get("must_check")
        or []
    )
    blocking_rules = list(
        directive.get("forbidden_zones")
        or base.get("blocking_rules")
        or []
    )
    target_emotion = str(directive.get("target_emotion") or "").strip()
    if target_emotion and target_emotion not in must_check:
        must_check.append(f"目标情绪：{target_emotion}")

    return {
        "meta": {
            "schema_version": "story-system/v1",
            "contract_type": "REVIEW_CONTRACT",
            "generator_version": CONSISTENCY_ENGINE_VERSION,
            "generator": "blueprint_to_contract.py",
            "chapter": chapter,
        },
        "must_check": must_check,
        "blocking_rules": blocking_rules,
        "genre_specific_risks": list(base.get("genre_specific_risks") or []),
        "anti_patterns": list(base.get("anti_patterns") or []),
        "system_constraints": list(base.get("system_constraints") or []),
        "review_thresholds": dict(base.get("review_thresholds") or {"blocking_count": 0, "missed_nodes": 0}),
        "target_emotion": target_emotion,
        "must_cover_nodes": must_check,
        "overrides": {"locked": {}, "append_only": {}, "override_allowed": {}},
    }


def _build_chapter_contract(
    chapter: int,
    directive: dict[str, Any],
    *,
    blueprint_path: str,
) -> dict[str, Any]:
    chapter_title = str((directive.get("oh_blueprint") or {}).get("chapter_title") or "")
    return {
        "meta": {
            "schema_version": "story-system/v1",
            "contract_type": "CHAPTER_BRIEF",
            "generator_version": CONSISTENCY_ENGINE_VERSION,
            "generator": "blueprint_to_contract.py",
            "chapter": chapter,
            "source_blueprint": blueprint_path,
        },
        "override_allowed": {
            "chapter_focus": _chapter_focus(directive, chapter_title),
        },
        "chapter_directive": directive,
        "dynamic_context": [],
        "source_trace": [
            {
                "source": blueprint_path,
                "role": "oh_blueprint",
            }
        ],
    }


def blueprint_to_contract(
    project_root: Path,
    chapter: int,
    *,
    force: bool = False,
    require_story_system: bool = True,
) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    if require_story_system and not (project_root / ".story-system").is_dir():
        raise FileNotFoundError(
            f"缺少 .story-system/：请先在 {project_root} 运行 init_consistency_layout.py 或 /story-setup consistency_mode=on"
        )

    blueprint_path, outline_text, blueprint = load_oh_blueprint(project_root, chapter)
    if blueprint_path is None:
        raise FileNotFoundError(f"未找到第 {chapter} 章细纲：{project_root / '大纲' / f'细纲_第{chapter}章.md'}")

    paths = StoryContractPaths.from_project_root(project_root)
    chapter_json = paths.chapter_json(chapter)
    review_json = paths.review_json(chapter)
    if not force and chapter_json.is_file() and review_json.is_file():
        return {
            "ok": True,
            "skipped": True,
            "chapter": chapter,
            "chapter_contract": str(chapter_json),
            "review_contract": str(review_json),
            "blueprint": str(blueprint_path),
        }

    directive = build_chapter_directive(blueprint, outline_text)
    _, base_review = RuntimeContractBuilder(project_root).build_for_chapter(chapter)
    chapter_contract = _build_chapter_contract(
        chapter,
        directive,
        blueprint_path=str(blueprint_path.relative_to(project_root)).replace("\\", "/"),
    )
    review_contract = _build_review_contract(chapter, directive, base_review=base_review)

    paths.chapters_dir.mkdir(parents=True, exist_ok=True)
    paths.reviews_dir.mkdir(parents=True, exist_ok=True)
    write_json(chapter_json, chapter_contract)
    write_json(review_json, review_contract)

    volume_brief, _ = RuntimeContractBuilder(project_root).build_for_chapter(chapter)
    persist_runtime_contracts(project_root, chapter, volume_brief, review_contract)

    return {
        "ok": True,
        "skipped": False,
        "chapter": chapter,
        "blueprint": str(blueprint_path),
        "chapter_contract": str(chapter_json),
        "review_contract": str(review_json),
        "must_cover_nodes": directive.get("must_cover_nodes") or [],
        "consistency_mode": resolve_consistency_mode(project_root),
    }


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="oh 细纲 → chapter/review contract JSON")
    parser.add_argument("--project-root", required=True, help="长篇书目录")
    parser.add_argument("--chapter", type=int, required=True, help="章节号")
    parser.add_argument("--force", action="store_true", help="覆盖已有 contract")
    parser.add_argument(
        "--allow-without-story-system",
        action="store_true",
        help="无 .story-system/ 时也生成（测试用）",
    )
    args = parser.parse_args()

    result = blueprint_to_contract(
        Path(args.project_root),
        args.chapter,
        force=args.force,
        require_story_system=not args.allow_without_story_system,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
