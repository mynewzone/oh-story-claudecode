#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
sys.path.insert(0, str(_CONSISTENCY_DIR))
sys.path.insert(0, str(_BRIDGE_DIR))

from import_bootstrap import _chapter_plan, _list_prose_chapters, _resolve_mode  # noqa: E402
from oh_tracking_parser import (  # noqa: E402
    load_tracking_snapshot,
    parse_character_states,
    parse_foreshadowing,
)


SAMPLE_CHARACTERS = """# 角色状态追踪

## 主角A
- **当前身份**：学生
- **当前能力**：剑术
- **关键关系**：
  - 与配角B：同学
- **公众形象**：低调
- **待回收伏笔**：见伏笔.md
- **状态变更记录**：
  - 第2章：突破瓶颈
"""

SAMPLE_FORESHADOWING = """# 伏笔追踪

## 伏笔状态表（已埋·待回收）

| ID | 伏笔内容 | 埋设章节 | 预计回收章节 | 状态 | 重要度 |
|----|---------|---------|-------------|------|--------|
| F001 | 神秘玉佩 | 第1章 | [待补充] | 已埋 | 高 |
"""


class ImportBootstrapTests(unittest.TestCase):
    def test_parse_character_states(self) -> None:
        parsed = parse_character_states(SAMPLE_CHARACTERS)
        self.assertIn("主角A", parsed)
        self.assertEqual(parsed["主角A"].identity, "学生")
        self.assertEqual(parsed["主角A"].change_records[0], (2, "突破瓶颈"))

    def test_parse_foreshadowing(self) -> None:
        pending, resolved = parse_foreshadowing(SAMPLE_FORESHADOWING)
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].planted_chapter, 1)
        self.assertEqual(pending[0].tier, "核心")

    def test_resolve_mode(self) -> None:
        self.assertEqual(_resolve_mode(20, "auto"), "full")
        self.assertEqual(_resolve_mode(250, "auto"), "incremental")

    def test_incremental_plan(self) -> None:
        chapters = list(range(1, 251))
        plan = _chapter_plan(chapters, mode="incremental", recent_window=50)
        self.assertEqual(plan[0], (200, True))
        self.assertEqual(plan[-1], (250, False))
        self.assertEqual(len(plan), 51)

    def test_list_prose_chapters(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        prose = root / "正文"
        prose.mkdir()
        (prose / "第001章_测试.md").write_text("第1章\n\n正文", encoding="utf-8")
        (prose / "第002章_续.md").write_text("第2章\n\n正文", encoding="utf-8")
        tracking = root / "追踪"
        tracking.mkdir()
        (tracking / "上下文.md").write_text("- 最后完成章节：第 2 章", encoding="utf-8")
        (tracking / "角色状态.md").write_text("# 角色状态追踪\n", encoding="utf-8")
        (tracking / "伏笔.md").write_text("# 伏笔追踪\n", encoding="utf-8")
        (tracking / "时间线.md").write_text("# 故事时间线\n", encoding="utf-8")
        self.assertEqual(_list_prose_chapters(root), [1, 2])
        snapshot = load_tracking_snapshot(root)
        self.assertEqual(snapshot.current_chapter, 2)


if __name__ == "__main__":
    unittest.main()
