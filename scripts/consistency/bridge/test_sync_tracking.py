#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
sys.path.insert(0, str(_CONSISTENCY_DIR))
sys.path.insert(0, str(_BRIDGE_DIR))

from tracking_render import (  # noqa: E402
    detect_tracking_drift,
    render_foreshadowing_md,
    render_timeline_md,
    strip_projection_banner,
    sync_tracking_payload,
    write_tracking_files,
)


class TrackingRenderTests(unittest.TestCase):
    def _make_project(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)

        (root / "追踪").mkdir()
        (root / ".story-system" / "commits").mkdir(parents=True)
        (root / ".story-system" / "chapters").mkdir(parents=True)
        (root / ".webnovel").mkdir(parents=True)

        state = {
            "project_info": {"title": "测试书"},
            "progress": {"current_chapter": 2, "total_words": 3200, "last_updated": "2026-06-22"},
            "protagonist_state": {"name": "主角A"},
            "entity_state": {
                "主角A": {
                    "identity": "学生",
                    "ability": "初级剑术",
                    "public_image": "低调",
                }
            },
            "plot_threads": {
                "foreshadowing": [
                    {
                        "content": "神秘玉佩",
                        "status": "未回收",
                        "planted_chapter": 1,
                        "target_chapter": 20,
                        "tier": "核心",
                    },
                    {
                        "content": "旧伏笔",
                        "status": "已回收",
                        "planted_chapter": 1,
                        "resolved_chapter": 2,
                        "tier": "支线",
                    },
                ]
            },
        }
        (root / ".webnovel" / "state.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        commit = {
            "meta": {"chapter": 2, "status": "accepted"},
            "extraction_result": {
                "summary_text": "主角突破瓶颈，玉佩微光闪现。",
                "accepted_events": [
                    {
                        "event_id": "evt-1",
                        "chapter": 2,
                        "event_type": "character_state_changed",
                        "subject": "主角A",
                        "payload": {"entity_id": "主角A", "field": "ability", "new": "中级剑术"},
                    },
                    {
                        "event_id": "evt-2",
                        "chapter": 2,
                        "event_type": "open_loop_created",
                        "subject": "神秘来信",
                        "payload": {"content": "神秘来信"},
                    },
                ],
                "state_deltas": [
                    {"entity_id": "主角A", "field": "ability", "new": "中级剑术"},
                ],
                "chapter_meta": {"time_anchor": "翌日清晨"},
                "scenes": [
                    {"time": "翌日清晨", "location": "学院后山", "summary": "突破"},
                ],
            },
        }
        (root / ".story-system" / "commits" / "chapter_002.commit.json").write_text(
            json.dumps(commit, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        chapter_contract = {
            "chapter_directive": {
                "time_anchor": "故事第 3 天早晨",
                "must_cover_nodes": ["当天突破后回营"],
            }
        }
        (root / ".story-system" / "chapters" / "chapter_002.json").write_text(
            json.dumps(chapter_contract, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return root

    def test_render_foreshadowing_table(self) -> None:
        root = self._make_project()
        state = json.loads((root / ".webnovel" / "state.json").read_text(encoding="utf-8"))
        text = render_foreshadowing_md(state, [(2, json.loads((root / ".story-system/commits/chapter_002.commit.json").read_text(encoding="utf-8")))])
        self.assertIn("神秘玉佩", text)
        self.assertIn("| F001 |", text)
        self.assertIn("已回收", text)
        self.assertIn("神秘来信", text)

    def test_render_timeline_from_commit(self) -> None:
        root = self._make_project()
        commit = json.loads((root / ".story-system/commits/chapter_002.commit.json").read_text(encoding="utf-8"))
        text = render_timeline_md([(2, commit)], root)
        self.assertIn("故事第 3 天早晨", text)
        self.assertIn("翌日清晨", text)
        self.assertIn("突破瓶颈", text)

    def test_sync_and_drift_detection(self) -> None:
        root = self._make_project()
        payload = sync_tracking_payload(root)
        write_tracking_files(root, payload["files"])

        (root / "追踪" / "角色状态.md").write_text("手改内容\n", encoding="utf-8")
        drifts = detect_tracking_drift(root)
        self.assertEqual(len(drifts), 1)
        self.assertEqual(drifts[0]["path"], "追踪/角色状态.md")

    def test_strip_projection_banner(self) -> None:
        text = "<!-- 本文件由 sync_tracking.py 从 CHAPTER_COMMIT + state.json 投影生成。-->\n\n# 标题"
        self.assertTrue(strip_projection_banner(text).startswith("# 标题"))


if __name__ == "__main__":
    unittest.main()
