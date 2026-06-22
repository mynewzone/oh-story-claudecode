#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""story-import 后：正文 + 追踪 → historical CHAPTER_COMMIT bootstrap（Phase 5）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))
if str(_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_DIR))

from blueprint_to_contract import blueprint_to_contract  # noqa: E402
from chapter_paths import extract_chapter_title, find_chapter_file  # noqa: E402
from init_consistency_layout import init_consistency_layout  # noqa: E402
from oh_tracking_parser import TrackingSnapshot, load_tracking_snapshot  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402
from tracking_render import sync_tracking_payload, write_tracking_files  # noqa: E402

from data_modules.chapter_commit_service import ChapterCommitService  # noqa: E402
from data_modules.story_contracts import read_json_if_exists, write_json  # noqa: E402

try:
    from security_utils import atomic_write_json
except ImportError:  # pragma: no cover
    from scripts.security_utils import atomic_write_json  # type: ignore

BOOTSTRAP_SCHEMA = "oh-import-bootstrap/v1"
INCREMENTAL_THRESHOLD = 200
DEFAULT_RECENT_WINDOW = 50
_CHAPTER_FILE_RE = re.compile(r"第0*(\d+)章")


def _list_prose_chapters(project_root: Path) -> list[int]:
    prose_dir = project_root / "正文"
    if not prose_dir.is_dir():
        return []
    chapters: set[int] = set()
    for path in prose_dir.rglob("第*章*.md"):
        match = _CHAPTER_FILE_RE.search(path.name)
        if match:
            chapters.add(int(match.group(1)))
    return sorted(chapters)


def _count_words(text: str) -> int:
    compact = re.sub(r"\s+", "", text)
    return len(compact)


def _prose_summary(prose_text: str, *, max_len: int = 240) -> str:
    lines = [line.strip() for line in prose_text.splitlines() if line.strip()]
    body_lines = lines[1:] if lines and _CHAPTER_FILE_RE.search(lines[0]) else lines
    paragraph = ""
    for line in body_lines:
        if line.startswith("#"):
            continue
        paragraph = line
        break
    if not paragraph:
        paragraph = body_lines[0] if body_lines else ""
    paragraph = re.sub(r"^[「『\"'\s]+|[」』\"'\s]+$", "", paragraph)
    if len(paragraph) > max_len:
        return paragraph[: max_len - 1].rstrip() + "…"
    return paragraph


def _outline_nodes(project_root: Path, chapter: int) -> list[str]:
    outline_path = project_root / "大纲" / f"细纲_第{chapter:03d}章.md"
    if not outline_path.is_file():
        outline_path = project_root / "大纲" / f"细纲_第{chapter}章.md"
    if not outline_path.is_file():
        return []
    text = outline_path.read_text(encoding="utf-8")
    nodes: list[str] = []
    in_core = False
    for line in text.splitlines():
        stripped = line.strip()
        if "核心事件" in stripped:
            in_core = True
            continue
        if in_core and stripped.startswith("- "):
            value = stripped[2:].strip()
            if value:
                nodes.append(value)
            continue
        if in_core and stripped and not stripped.startswith("-") and not stripped.startswith("#"):
            in_core = False
    return nodes


def _manifest_path(project_root: Path) -> Path:
    return project_root / ".story-system" / "bootstrap_manifest.json"


def _load_manifest(project_root: Path) -> dict[str, Any]:
    path = _manifest_path(project_root)
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _chapter_events(
    chapter: int,
    snapshot: TrackingSnapshot,
    *,
    protagonist: str,
    seen_entities: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    accepted_events: list[dict[str, Any]] = []
    state_deltas: list[dict[str, Any]] = []
    entity_deltas: list[dict[str, Any]] = []

    for name, char in snapshot.characters.items():
        if name not in seen_entities:
            seen_entities.add(name)
            entity_deltas.append(
                {
                    "entity_id": name,
                    "canonical_name": name,
                    "tier": "主角" if name == protagonist else "支线",
                    "is_protagonist": name == protagonist,
                }
            )
        for record_chapter, detail in char.change_records:
            if record_chapter != chapter:
                continue
            state_deltas.append(
                {
                    "entity_id": name,
                    "field": "status_note",
                    "new": detail,
                }
            )
            accepted_events.append(
                {
                    "event_id": f"bootstrap-ch{chapter:03d}-state-{name}",
                    "chapter": chapter,
                    "event_type": "character_state_changed",
                    "subject": name,
                    "payload": {
                        "entity_id": name,
                        "field": "status_note",
                        "new": detail,
                    },
                }
            )

    for item in snapshot.foreshadowing_pending:
        if item.planted_chapter == chapter:
            accepted_events.append(
                {
                    "event_id": f"bootstrap-ch{chapter:03d}-loop-{item.foreshadow_id}",
                    "chapter": chapter,
                    "event_type": "open_loop_created",
                    "subject": item.content[:40],
                    "payload": {"content": item.content},
                }
            )

    for resolved_chapter, content in snapshot.foreshadowing_resolved:
        if resolved_chapter == chapter:
            accepted_events.append(
                {
                    "event_id": f"bootstrap-ch{chapter:03d}-loop-close-{hash(content) & 0xFFFF:04x}",
                    "chapter": chapter,
                    "event_type": "open_loop_closed",
                    "subject": content[:40],
                    "payload": {"content": content},
                }
            )

    for timeline_item in snapshot.timeline:
        if timeline_item.chapter == chapter:
            accepted_events.append(
                {
                    "event_id": f"bootstrap-ch{chapter:03d}-time-{hash(timeline_item.text) & 0xFFFF:04x}",
                    "chapter": chapter,
                    "event_type": "world_rule_revealed",
                    "subject": "timeline",
                    "payload": {
                        "time_anchor": timeline_item.text,
                        "timeline": timeline_item.text,
                    },
                }
            )

    return accepted_events, state_deltas, entity_deltas


BOOTSTRAP_OPTIONAL_WRITERS = ("vector", "memory")


def _finalize_bootstrap_commit(service: ChapterCommitService, payload: dict[str, Any]) -> dict[str, Any]:
    """bootstrap 场景下 vector/memory 失败不阻断续写，标记为 skipped 后回写 commit。"""
    projection_status = payload.setdefault("projection_status", {})
    if not isinstance(projection_status, dict):
        projection_status = {}
        payload["projection_status"] = projection_status
    for writer in BOOTSTRAP_OPTIONAL_WRITERS:
        status = str(projection_status.get(writer) or "")
        if status.startswith("failed:") or status == "pending":
            projection_status[writer] = "skipped"
    chapter = int(payload.get("meta", {}).get("chapter") or 0)
    commit_path = (
        service.project_root / ".story-system" / "commits" / f"chapter_{chapter:03d}.commit.json"
    )
    service.persist_commit(payload)
    try:
        from data_modules.projection_log import append_projection_run

        writer_results = {
            writer: {"status": str(projection_status.get(writer) or "skipped")}
            for writer in ("state", "index", "summary", "memory", "vector")
        }
        append_projection_run(
            service.project_root,
            payload,
            writer_results,
            commit_path=commit_path,
        )
    except Exception:
        pass
    return payload


def _build_commit_payload(
    project_root: Path,
    chapter: int,
    snapshot: TrackingSnapshot,
    *,
    protagonist: str,
    seen_entities: set[str],
    lightweight: bool = False,
) -> dict[str, Any]:
    prose_path = find_chapter_file(project_root, chapter)
    prose_text = prose_path.read_text(encoding="utf-8") if prose_path else ""
    word_count = _count_words(prose_text)
    title = extract_chapter_title(project_root, chapter) or (prose_path.stem if prose_path else f"第{chapter}章")
    nodes = _outline_nodes(project_root, chapter)
    summary = _prose_summary(prose_text) or (nodes[0] if nodes else f"第{chapter}章导入 bootstrap")

    if lightweight:
        accepted_events: list[dict[str, Any]] = []
        state_deltas: list[dict[str, Any]] = []
        entity_deltas: list[dict[str, Any]] = []
    else:
        accepted_events, state_deltas, entity_deltas = _chapter_events(
            chapter,
            snapshot,
            protagonist=protagonist,
            seen_entities=seen_entities,
        )

    return {
        "meta": {
            "schema_version": "story-system/v1",
            "chapter": chapter,
            "status": "accepted",
            "bootstrap": True,
            "bootstrap_source": "import_bootstrap.py",
            "bootstrap_schema": BOOTSTRAP_SCHEMA,
        },
        "contract_refs": {
            "master": "MASTER_SETTING.json",
            "volume": "volume_001.json",
            "chapter": f"chapter_{chapter:03d}.json",
            "review": f"chapter_{chapter:03d}.review.json",
        },
        "provenance": {
            "write_fact_role": "bootstrap_import",
            "projection_role": "derived_read_models",
            "legacy_state_role": "oh_tracking_seed",
        },
        "outline_snapshot": {
            "planned_nodes": nodes,
            "covered_nodes": nodes,
            "missed_nodes": [],
            "extra_nodes": [],
        },
        "review_result": {"blocking_count": 0},
        "fulfillment_result": {
            "planned_nodes": nodes,
            "covered_nodes": nodes,
            "missed_nodes": [],
            "extra_nodes": [],
        },
        "disambiguation_result": {"pending": []},
        "extraction_result": {
            "accepted_events": accepted_events,
            "state_deltas": state_deltas,
            "entity_deltas": entity_deltas,
            "entities_appeared": [],
            "scenes": [],
            "chapter_meta": {
                "title": title,
                "word_count": word_count,
            },
            "dominant_strand": "quest",
            "summary_text": f"## 剧情摘要\n{summary}\n",
        },
        "projection_status": {
            "state": "pending",
            "index": "pending",
            "summary": "pending",
            "memory": "pending",
            "vector": "pending",
        },
    }


def _ensure_contracts(project_root: Path, chapter: int) -> None:
    chapter_json = project_root / ".story-system" / "chapters" / f"chapter_{chapter:03d}.json"
    if chapter_json.is_file():
        return
    outline_candidates = [
        project_root / "大纲" / f"细纲_第{chapter:03d}章.md",
        project_root / "大纲" / f"细纲_第{chapter}章.md",
    ]
    if not any(path.is_file() for path in outline_candidates):
        return
    try:
        blueprint_to_contract(project_root, chapter, force=False, require_story_system=True)
    except FileNotFoundError:
        pass


def _seed_state_from_tracking(project_root: Path, snapshot: TrackingSnapshot) -> None:
    from oh_tracking_parser import snapshot_to_state_sections

    state_path = project_root / ".webnovel" / "state.json"
    state = read_json_if_exists(state_path) or {}
    protagonist = str((state.get("protagonist_state") or {}).get("name") or "")
    if not protagonist:
        protagonist = next(iter(snapshot.characters), "")

    sections = snapshot_to_state_sections(snapshot, protagonist)
    state.setdefault("entity_state", {})
    state["entity_state"] = {**state.get("entity_state", {}), **sections["entity_state"]}
    state["relationships"] = {**state.get("relationships", {}), **sections["relationships"]}
    state["plot_threads"] = sections["plot_threads"]
    if protagonist:
        state.setdefault("protagonist_state", {})
        state["protagonist_state"]["name"] = protagonist

    progress = state.setdefault("progress", {})
    progress["current_chapter"] = max(
        int(progress.get("current_chapter") or 0),
        snapshot.current_chapter or max(_list_prose_chapters(project_root) or [0]),
    )
    if snapshot.total_words_hint > 0:
        progress["total_words"] = snapshot.total_words_hint
    else:
        total = 0
        for chapter in _list_prose_chapters(project_root):
            path = find_chapter_file(project_root, chapter)
            if path:
                total += _count_words(path.read_text(encoding="utf-8"))
        if total > 0:
            progress["total_words"] = total
    progress["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    progress.setdefault("chapter_status", {})
    for chapter in _list_prose_chapters(project_root):
        progress["chapter_status"][str(chapter)] = "chapter_committed"

    atomic_write_json(state_path, state, backup=state_path.is_file())


def _resolve_mode(chapter_count: int, mode: str) -> str:
    if mode in {"full", "incremental"}:
        return mode
    return "incremental" if chapter_count > INCREMENTAL_THRESHOLD else "full"


def _chapter_plan(
    chapters: list[int],
    *,
    mode: str,
    recent_window: int,
) -> list[tuple[int, bool]]:
    if not chapters:
        return []
    if mode == "full":
        return [(chapter, False) for chapter in chapters]

    split_at = max(0, len(chapters) - recent_window)
    early = chapters[:split_at]
    recent = chapters[split_at:]
    plan: list[tuple[int, bool]] = []
    if early:
        plan.append((early[-1], True))
    plan.extend((chapter, False) for chapter in recent)
    return plan


def import_bootstrap(
    project_root: Path,
    *,
    to_chapter: int | None = None,
    mode: str = "auto",
    recent_window: int = DEFAULT_RECENT_WINDOW,
    force: bool = False,
    dry_run: bool = False,
    skip_sync: bool = False,
    init_layout: bool = True,
) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    if not (project_root / "追踪").is_dir():
        return {
            "ok": False,
            "error": "missing_tracking",
            "message": "缺少 追踪/ 目录，请先完成 story-import Phase 3-L。",
            "project_root": str(project_root),
        }

    if init_layout and not (project_root / ".story-system").is_dir():
        init_consistency_layout(project_root)

    manifest = _load_manifest(project_root)
    if manifest.get("completed") and not force:
        return {
            "ok": True,
            "skipped": True,
            "message": "bootstrap 已完成，使用 --force 重新执行。",
            "project_root": str(project_root),
            "manifest": manifest,
        }

    chapters = _list_prose_chapters(project_root)
    if not chapters:
        return {
            "ok": False,
            "error": "missing_prose",
            "message": "正文/ 下未找到章节文件。",
            "project_root": str(project_root),
        }

    if to_chapter is not None:
        chapters = [chapter for chapter in chapters if chapter <= to_chapter]

    resolved_mode = _resolve_mode(len(chapters), mode)
    plan = _chapter_plan(chapters, mode=resolved_mode, recent_window=recent_window)
    snapshot = load_tracking_snapshot(project_root)
    state = read_json_if_exists(project_root / ".webnovel" / "state.json") or {}
    protagonist = str((state.get("protagonist_state") or {}).get("name") or "")
    if not protagonist:
        protagonist = next(iter(snapshot.characters), "")

    commits_dir = project_root / ".story-system" / "commits"
    commits_dir.mkdir(parents=True, exist_ok=True)

    created: list[int] = []
    skipped: list[int] = []
    seen_entities: set[str] = set()
    service = ChapterCommitService(project_root)

    for chapter, lightweight in plan:
        commit_path = commits_dir / f"chapter_{chapter:03d}.commit.json"
        if commit_path.is_file() and not force:
            skipped.append(chapter)
            continue
        if not dry_run:
            _ensure_contracts(project_root, chapter)
        payload = _build_commit_payload(
            project_root,
            chapter,
            snapshot,
            protagonist=protagonist,
            seen_entities=seen_entities,
            lightweight=lightweight,
        )
        if dry_run:
            created.append(chapter)
            continue
        service.persist_commit(payload)
        payload = service.apply_projections(payload)
        payload = _finalize_bootstrap_commit(service, payload)
        created.append(chapter)

    if not dry_run:
        _seed_state_from_tracking(project_root, snapshot)
        manifest_payload = {
            "schema_version": BOOTSTRAP_SCHEMA,
            "completed": True,
            "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": resolved_mode,
            "chapters_bootstrapped": created,
            "chapters_skipped_existing": skipped,
            "chapter_range": [chapters[0], chapters[-1]] if chapters else [],
            "recent_window": recent_window if resolved_mode == "incremental" else None,
        }
        write_json(_manifest_path(project_root), manifest_payload)

        sync_result = None
        if not skip_sync:
            tracking_payload = sync_tracking_payload(
                project_root,
                chapter=chapters[-1] if chapters else None,
            )
            written = write_tracking_files(project_root, tracking_payload["files"])
            sync_result = {
                "ok": True,
                "written": written,
                "current_chapter": tracking_payload.get("current_chapter"),
            }

    return {
        "ok": True,
        "project_root": str(project_root),
        "dry_run": dry_run,
        "mode": resolved_mode,
        "chapters_total": len(chapters),
        "commits_created": created,
        "commits_skipped": skipped,
        "latest_chapter": chapters[-1] if chapters else 0,
        "sync": sync_result if not dry_run and not skip_sync else None,
    }


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="已有长篇导入后 bootstrap historical commits")
    parser.add_argument("--project-root", required=True, help="长篇书目录")
    parser.add_argument("--to-chapter", type=int, help="bootstrap 截止章节（默认全部正文）")
    parser.add_argument(
        "--mode",
        choices=["auto", "full", "incremental"],
        default="auto",
        help=">200 章默认 incremental，否则 full",
    )
    parser.add_argument(
        "--recent-window",
        type=int,
        default=DEFAULT_RECENT_WINDOW,
        help="incremental 模式下最近全量 commit 窗口（默认 50）",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已有 commit / manifest")
    parser.add_argument("--dry-run", action="store_true", help="只规划，不写盘")
    parser.add_argument("--skip-sync", action="store_true", help="跳过 sync_tracking 投影")
    parser.add_argument("--no-init-layout", action="store_true", help="不自动 init_consistency_layout")
    parser.add_argument("--format", choices=["json", "text"], default="json")
    args = parser.parse_args()

    result = import_bootstrap(
        Path(args.project_root),
        to_chapter=args.to_chapter,
        mode=args.mode,
        recent_window=args.recent_window,
        force=args.force,
        dry_run=args.dry_run,
        skip_sync=args.skip_sync,
        init_layout=not args.no_init_layout,
    )

    if args.format == "json":
        printable = dict(result)
        print(json.dumps(printable, ensure_ascii=False, indent=2))
    else:
        status = "OK" if result.get("ok") else "ERROR"
        print(f"{status} import_bootstrap")
        if result.get("error"):
            print(f"error: {result['error']} — {result.get('message')}")
        else:
            print(f"mode: {result.get('mode')}")
            print(f"created: {result.get('commits_created')}")
            print(f"latest: {result.get('latest_chapter')}")
    raise SystemExit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
