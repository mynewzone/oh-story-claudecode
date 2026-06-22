#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 oh 长篇书目录初始化 Story System 双轨布局（Phase 1）。"""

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

from init_project import _ensure_state_schema  # noqa: E402
from oh_compat import CONSISTENCY_ENGINE_VERSION  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402

from init_from_oh_settings import _parse_progress, write_master_setting  # noqa: E402

try:
    from security_utils import atomic_write_json
except ImportError:  # pragma: no cover
    from scripts.security_utils import atomic_write_json  # type: ignore


STORY_SYSTEM_DIRS = ("volumes", "chapters", "reviews", "commits", "events")
WEBNOVEL_DIRS = ("summaries", "tmp", "backups", "archive")


def _count_chapters(book_root: Path) -> int:
    prose_dir = book_root / "正文"
    if not prose_dir.is_dir():
        return 0
    return len(list(prose_dir.glob("*.md")))


def _build_state(book_root: Path) -> dict[str, Any]:
    tracking_context = book_root / "追踪" / "上下文.md"
    current_chapter = _parse_progress(tracking_context)
    if current_chapter <= 0:
        current_chapter = _count_chapters(book_root)

    genre = ""
    genre_file = book_root / "设定" / "题材定位.md"
    if genre_file.is_file():
        text = genre_file.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "题材" in line and "：" in line:
                genre = line.split("：", 1)[-1].strip()
                break

    protagonist = ""
    settings_dir = book_root / "设定"
    genre_file = settings_dir / "题材定位.md"
    if genre_file.is_file():
        match = re.search(
            r"^[-*]\s*(?P<name>[^：:\s]+)[：:]\s*主角",
            genre_file.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        if match:
            protagonist = match.group("name").strip()

    role_dir = settings_dir / "角色"
    if not protagonist and role_dir.is_dir():
        for path in sorted(role_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            identity_match = re.search(r"^\s*[-*]\s*\*\*身份\*\*[：:]\s*(.+)", text, re.MULTILINE)
            if not identity_match:
                continue
            identity = identity_match.group(1)
            if "主角" in identity and (path.stem in identity or identity.startswith("主角")):
                protagonist = path.stem
                break

    state: dict[str, Any] = {}
    state = _ensure_state_schema(state)
    state["project_info"].update(
        {
            "title": book_root.name,
            "genre": genre or "待补充",
            "created_at": datetime.now().strftime("%Y-%m-%d"),
            "consistency_engine_version": CONSISTENCY_ENGINE_VERSION,
            "oh_layout": True,
        }
    )
    state["progress"].update(
        {
            "current_chapter": current_chapter,
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )
    if protagonist:
        state["protagonist_state"]["name"] = protagonist
    return state


def _write_anti_patterns(book_root: Path) -> Path:
    target = book_root / ".story-system" / "anti_patterns.json"
    if target.is_file():
        return target
    payload = [
        {
            "text": "设定即物理：未达等级不得使用高阶能力",
            "source": "oh_bootstrap",
        },
        {
            "text": "追踪/ 为人类读投影；accepted commit 为机器真源",
            "source": "oh_bootstrap",
        },
    ]
    atomic_write_json(target, payload, backup=False)
    return target


def init_consistency_layout(book_root: Path, *, force_master: bool = False) -> dict[str, Any]:
    book_root = book_root.expanduser().resolve()
    if not book_root.is_dir():
        raise FileNotFoundError(f"书目录不存在: {book_root}")

    story_system = book_root / ".story-system"
    webnovel = book_root / ".webnovel"
    story_system.mkdir(parents=True, exist_ok=True)
    for name in STORY_SYSTEM_DIRS:
        (story_system / name).mkdir(parents=True, exist_ok=True)
    for name in WEBNOVEL_DIRS:
        (webnovel / name).mkdir(parents=True, exist_ok=True)

    master_path = write_master_setting(book_root, force=force_master)
    anti_patterns_path = _write_anti_patterns(book_root)

    state_path = webnovel / "state.json"
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            state = {}
    else:
        state = {}
    state = _ensure_state_schema(state)
    bootstrap_state = _build_state(book_root)
    state["project_info"] = {**bootstrap_state["project_info"], **state.get("project_info", {})}
    state["progress"] = {**state.get("progress", {}), **bootstrap_state["progress"]}
    if bootstrap_state["protagonist_state"].get("name"):
        state["protagonist_state"]["name"] = bootstrap_state["protagonist_state"]["name"]
    atomic_write_json(state_path, state, backup=state_path.is_file())

    projection_log = webnovel / "projection_log.jsonl"
    if not projection_log.is_file():
        projection_log.write_text("", encoding="utf-8")

    memory_scratchpad = webnovel / "memory_scratchpad.json"
    if not memory_scratchpad.is_file():
        atomic_write_json(memory_scratchpad, {"entries": [], "updated_at": None}, backup=False)

    return {
        "ok": True,
        "book_root": str(book_root),
        "story_system": str(story_system),
        "state_json": str(state_path),
        "master_setting": str(master_path),
        "anti_patterns": str(anti_patterns_path),
        "consistency_engine_version": CONSISTENCY_ENGINE_VERSION,
    }


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="初始化 oh 长篇 Story System 双轨目录")
    parser.add_argument("--project-root", required=True, help="长篇书目录")
    parser.add_argument(
        "--force-master",
        action="store_true",
        help="覆盖已有 MASTER_SETTING.json",
    )
    args = parser.parse_args()
    result = init_consistency_layout(Path(args.project_root), force_master=args.force_master)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
