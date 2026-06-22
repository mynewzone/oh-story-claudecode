#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 oh 长篇 `设定/` 目录生成 `.story-system/MASTER_SETTING.json` 占位合同。"""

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

from oh_compat import CONSISTENCY_ENGINE_VERSION  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402

try:
    from security_utils import atomic_write_json
except ImportError:  # pragma: no cover
    from scripts.security_utils import atomic_write_json  # type: ignore


_GENRE_PATTERNS = (
    re.compile(r"题材类型[：:]\s*(.+)", re.MULTILINE),
    re.compile(r"题材[：:]\s*(.+)", re.MULTILINE),
)
_CORE_HOOK_PATTERNS = (
    re.compile(r"核心梗[：:]\s*(.+)", re.MULTILINE),
    re.compile(r"核心卖点[：:]\s*(.+)", re.MULTILINE),
)
_PROTAGONIST_NAME_PATTERNS = (
    re.compile(r"^#\s+(.+)", re.MULTILINE),
    re.compile(r"姓名[：:]\s*(.+)", re.MULTILINE),
    re.compile(r"^name:\s*(.+)", re.MULTILINE | re.IGNORECASE),
)
_CHAPTER_PROGRESS = re.compile(r"最后完成章节[：:]\s*第?\s*(\d+)\s*章")


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _first_match(text: str, patterns: tuple[re.Pattern[str], ...]) -> str:
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    return ""


def _split_genre(raw: str) -> str:
    text = raw.strip()
    if not text:
        return ""
    for sep in ("·", "·", "+", "＋", "/", "、", "，", ","):
        if sep in text:
            return text.split(sep)[0].strip()
    return text


def _collect_setting_files(settings_dir: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not settings_dir.is_dir():
        return rows
    for path in sorted(settings_dir.rglob("*.md")):
        rel = path.relative_to(settings_dir).as_posix()
        excerpt = _read_text(path).strip().replace("\r\n", "\n")
        if len(excerpt) > 1200:
            excerpt = excerpt[:1200].rstrip() + "\n…"
        rows.append({"path": f"设定/{rel}", "excerpt": excerpt})
    return rows


_PROTAGONIST_IN_GENRE = re.compile(r"^[-*]\s*(?P<name>[^：:\s]+)[：:]\s*主角", re.MULTILINE)
_IDENTITY_LINE = re.compile(r"^\s*[-*]\s*\*\*身份\*\*[：:]\s*(.+)", re.MULTILINE)


def _protagonist_from_genre(settings_dir: Path) -> str:
    text = _read_text(settings_dir / "题材定位.md")
    match = _PROTAGONIST_IN_GENRE.search(text)
    return match.group("name").strip() if match else ""


def _protagonist_from_role_file(path: Path) -> bool:
    text = _read_text(path)
    identity = _first_match(text, (_IDENTITY_LINE,))
    if not identity:
        return False
    if "主角" in identity and path.stem in identity:
        return True
    if identity.startswith("主角") or "，主角" in identity or ",主角" in identity:
        return True
    return False


def _guess_protagonist(settings_dir: Path) -> tuple[str, str]:
    from_genre = _protagonist_from_genre(settings_dir)
    if from_genre:
        role_path = settings_dir / "角色" / f"{from_genre}.md"
        if role_path.is_file():
            return from_genre, f"设定/角色/{role_path.name}"

    role_dir = settings_dir / "角色"
    if role_dir.is_dir():
        for path in sorted(role_dir.glob("*.md")):
            if _protagonist_from_role_file(path):
                name = _first_match(_read_text(path), _PROTAGONIST_NAME_PATTERNS) or path.stem
                return name.strip(), f"设定/角色/{path.name}"
    return from_genre, ""


def _parse_progress(tracking_context: Path) -> int:
    text = _read_text(tracking_context)
    match = _CHAPTER_PROGRESS.search(text)
    if not match:
        return 0
    try:
        return int(match.group(1))
    except ValueError:
        return 0


def build_master_setting(book_root: Path) -> dict[str, Any]:
    book_root = book_root.expanduser().resolve()
    settings_dir = book_root / "设定"
    genre_file = settings_dir / "题材定位.md"
    genre_text = _read_text(genre_file)
    genre_raw = _first_match(genre_text, _GENRE_PATTERNS)
    genre = _split_genre(genre_raw)
    core_hook = _first_match(genre_text, _CORE_HOOK_PATTERNS)
    protagonist_name, protagonist_source = _guess_protagonist(settings_dir)
    setting_sources = _collect_setting_files(settings_dir)

    oh_sources: list[dict[str, str]] = []
    if genre_file.is_file():
        oh_sources.append({"path": "设定/题材定位.md", "role": "genre"})
    if protagonist_source:
        oh_sources.append({"path": protagonist_source, "role": "protagonist"})
    for row in setting_sources[:12]:
        oh_sources.append({"path": row["path"], "role": "setting_excerpt"})

    return {
        "meta": {
            "schema_version": "story-system/v1",
            "contract_type": "MASTER_SETTING",
            "generator_version": CONSISTENCY_ENGINE_VERSION,
            "generator": "init_from_oh_settings.py",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "book_title": book_root.name,
        },
        "route": {
            "primary_genre": genre or "待补充",
            "canonical_genre": genre or "",
            "source": "oh_settings",
        },
        "master_constraints": {
            "core_tone": core_hook or "待补充",
            "pacing_strategy": "oh_long_form_default",
        },
        "base_context": [
            {
                "source": row["path"],
                "text": row["excerpt"],
                "priority": "bootstrap",
            }
            for row in setting_sources[:8]
        ],
        "oh_bootstrap": {
            "protagonist_name": protagonist_name,
            "genre_label": genre_raw,
            "core_hook": core_hook,
            "setting_files": [row["path"] for row in setting_sources],
            "sources": oh_sources,
        },
        "override_policy": {
            "locked": ["route.primary_genre"],
            "append_only": ["base_context", "oh_bootstrap.setting_files"],
            "override_allowed": ["master_constraints.core_tone"],
        },
    }


def write_master_setting(book_root: Path, *, force: bool = False) -> Path:
    book_root = book_root.expanduser().resolve()
    story_system = book_root / ".story-system"
    story_system.mkdir(parents=True, exist_ok=True)
    target = story_system / "MASTER_SETTING.json"
    if target.is_file() and not force:
        return target
    payload = build_master_setting(book_root)
    atomic_write_json(target, payload, backup=target.is_file())
    return target


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="从 oh 设定/ 生成 MASTER_SETTING.json")
    parser.add_argument("--project-root", required=True, help="长篇书目录（含 追踪/ 或 设定/）")
    parser.add_argument("--force", action="store_true", help="覆盖已有 MASTER_SETTING.json")
    args = parser.parse_args()
    book_root = Path(args.project_root)
    if not book_root.is_dir():
        raise SystemExit(f"书目录不存在: {book_root}")
    path = write_master_setting(book_root, force=args.force)
    print(json.dumps({"ok": True, "path": str(path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
