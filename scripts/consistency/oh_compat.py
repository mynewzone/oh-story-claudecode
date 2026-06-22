#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oh-story-claudecode 与 webnovel 一致性引擎的路径/配置适配。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional


CONSISTENCY_ENGINE_VERSION = "0.1.0-phase1"
DEFAULT_CONSISTENCY_MODE = "off"
DEFAULT_CONSISTENCY_SCRIPTS_REL = "scripts/consistency"


def consistency_scripts_dir() -> Path:
    return Path(__file__).resolve().parent


def oh_repo_root() -> Path:
    return consistency_scripts_dir().parent.parent


def oh_skill_roots() -> dict[str, Path]:
    skills = oh_repo_root() / "skills"
    return {
        "story-long-write": skills / "story-long-write",
        "story-setup": skills / "story-setup",
    }


def read_story_deployed(project_root: Path) -> dict[str, str]:
    """读取项目根或书目录上的 .story-deployed（若存在）。"""
    candidates = [project_root / ".story-deployed"]
    if (project_root / "追踪").is_dir():
        candidates.insert(0, project_root / ".story-deployed")
    parent = project_root.parent
    if parent != project_root:
        candidates.append(parent / ".story-deployed")

    for path in candidates:
        if not path.is_file():
            continue
        data: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip().strip('"').strip("'")
        return data
    return {}


def resolve_workspace_root(book_or_project_root: Path) -> Path:
    """书目录或项目根 → 写书工作区根（含 .story-deployed 的目录）。"""
    root = book_or_project_root.resolve()
    if (root / ".story-deployed").is_file():
        return root
    parent = root.parent
    if (parent / ".story-deployed").is_file():
        return parent
    return root


def resolve_consistency_scripts_dir(book_or_project_root: Optional[Path] = None) -> Path:
    """解析 consistency 引擎目录：项目 vendoring → sentinel oh_repo_root → 当前模块位置。"""
    if book_or_project_root is not None:
        workspace = resolve_workspace_root(book_or_project_root)
        deployed = read_story_deployed(workspace)

        rel = (deployed.get("consistency_scripts_dir") or DEFAULT_CONSISTENCY_SCRIPTS_REL).strip()
        if rel:
            candidate = (workspace / rel).resolve()
            if (candidate / "webnovel.py").is_file():
                return candidate

        oh_root_str = (deployed.get("oh_repo_root") or "").strip()
        if oh_root_str:
            fallback = Path(oh_root_str).resolve() / "scripts" / "consistency"
            if (fallback / "webnovel.py").is_file():
                return fallback

        local = (workspace / DEFAULT_CONSISTENCY_SCRIPTS_REL).resolve()
        if (local / "webnovel.py").is_file():
            return local

    return consistency_scripts_dir()


def resolve_consistency_mode(project_root: Optional[Path]) -> str:
    if project_root is None:
        return DEFAULT_CONSISTENCY_MODE
    deployed = read_story_deployed(project_root)
    mode = (deployed.get("consistency_mode") or DEFAULT_CONSISTENCY_MODE).strip().lower()
    return mode if mode in {"on", "off"} else DEFAULT_CONSISTENCY_MODE


def inspect_oh_book_layout(book_root: Path) -> dict[str, Any]:
    """检查 oh 长篇书目录布局与 Story System 就绪情况。"""
    story_system = book_root / ".story-system"
    webnovel_dir = book_root / ".webnovel"
    tracking = book_root / "追踪"
    state_json = webnovel_dir / "state.json"

    return {
        "book_root": str(book_root),
        "has_tracking": tracking.is_dir(),
        "has_story_system": story_system.is_dir(),
        "has_webnovel_dir": webnovel_dir.is_dir(),
        "has_state_json": state_json.is_file(),
        "consistency_ready": story_system.is_dir() and state_json.is_file(),
        "consistency_mode": resolve_consistency_mode(book_root),
    }


def format_consistency_hint(layout: dict[str, Any]) -> str:
    if layout.get("consistency_ready"):
        return ""
    if layout.get("has_tracking") and not layout.get("has_story_system"):
        return (
            "检测到 oh 长篇目录（追踪/），但未初始化 Story System（.story-system/ + .webnovel/state.json）。"
            " Phase 1 起可通过 /story-setup 启用 consistency_mode=on 完成初始化。"
        )
    if not layout.get("has_state_json"):
        return (
            "未找到 .webnovel/state.json。consistency 引擎尚未绑定此书项目。"
            " 请先运行 story-setup（consistency_mode=on）或 webnovel init。"
        )
    return ""


def read_sentinel_schema_doc() -> dict[str, Any]:
    """Phase 0：.story-deployed 扩展字段说明（供文档与 preflight 输出）。"""
    return {
        "consistency_mode": {
            "values": ["off", "on"],
            "default": DEFAULT_CONSISTENCY_MODE,
            "description": "off=oh 原 Markdown 追踪；on=启用 Story System + commit 链",
        },
        "consistency_engine_version": {
            "default": CONSISTENCY_ENGINE_VERSION,
            "description": "scripts/consistency  vendored 引擎版本",
        },
        "consistency_scripts_dir": {
            "default": DEFAULT_CONSISTENCY_SCRIPTS_REL,
            "description": "相对项目根的 consistency 引擎路径（/story-setup vendoring 写入）",
        },
        "oh_repo_root": {
            "default": "",
            "description": "oh-story-claudecode 源仓库绝对路径（vendoring 时的 fallback）",
        },
    }
