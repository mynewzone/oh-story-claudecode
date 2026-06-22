#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oh 书目录布局对 project_phase 初始化要求的放宽（Phase 5）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _ensure_scripts_on_path() -> None:
    scripts_dir = Path(__file__).resolve().parents[2]
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))


_ensure_scripts_on_path()

from data_modules.project_phase import (  # noqa: E402
    missing_init_dirs,
    missing_init_files,
    resolve_project_phase,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _make_oh_layout(project_root: Path) -> None:
    (project_root / "设定").mkdir()
    (project_root / "追踪").mkdir()
    (project_root / "正文").mkdir()
    (project_root / "大纲").mkdir()
    (project_root / ".webnovel").mkdir()
    _write_json(
        project_root / ".webnovel" / "state.json",
        {
            "project_info": {"title": "测试书", "oh_layout": True},
            "progress": {"current_chapter": 0, "total_words": 0},
        },
    )


def test_oh_layout_skips_webnovel_setting_set_requirements(tmp_path):
    _make_oh_layout(tmp_path)
    missing_dirs = missing_init_dirs(tmp_path)
    missing_files = missing_init_files(tmp_path)
    assert "设定集" not in missing_dirs
    assert not any(rel.startswith("设定集/") for rel in missing_files)
    assert ".env.example" not in missing_files
    assert "大纲/总纲.md" not in missing_files


def test_oh_layout_detected_by_tracking_and_settings_dirs(tmp_path):
    (tmp_path / "设定").mkdir()
    (tmp_path / "追踪").mkdir()
    (tmp_path / ".webnovel").mkdir()
    _write_json(tmp_path / ".webnovel" / "state.json", {"project_info": {}, "progress": {}})
    assert "设定集" not in missing_init_dirs(tmp_path)


def test_non_oh_layout_still_requires_setting_set(tmp_path):
    (tmp_path / ".webnovel").mkdir()
    _write_json(tmp_path / ".webnovel" / "state.json", {"project_info": {}, "progress": {}})
    missing_dirs = missing_init_dirs(tmp_path)
    assert "设定集" in missing_dirs


def test_oh_layout_phase_not_blocked_by_missing_setting_set(tmp_path):
    _make_oh_layout(tmp_path)
    snapshot = resolve_project_phase(tmp_path, chapter=1)
    assert "设定集" not in snapshot.missing_init_dirs
    assert not any(item.startswith("设定集/") for item in snapshot.missing_init_files)
