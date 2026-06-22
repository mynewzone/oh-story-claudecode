#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
sys.path.insert(0, str(_CONSISTENCY_DIR))
sys.path.insert(0, str(_BRIDGE_DIR))

from oh_blueprint_parser import build_chapter_directive, parse_oh_blueprint  # noqa: E402


LEGACY_SAMPLE = """# 细纲（第 20 章）

### 第20章：老兵的礼物
- 核心事件：
  - 事件A
  - 事件B
- 章首钩子：老兵视角开篇
- 爽点：系统连发奖励
- 章尾钩子：书法礼物收尾
- 出场角色：江晨、钟嘉嘉
- 字数目标：约 1858 字
"""

NEW_SAMPLE = """## 细纲（第 21 章）

### 第21章：新任务
- 核心事件：系统发布新任务
- 目标情绪：期待

#### 内容概括（五段式）
- 起因：系统结算完毕
- 发展：新任务出现
- 转折：指标更难
- 高潮：主角接受挑战
- 结尾：倒计时开始

#### 情节安排（多线）
- 主线推进：推进军宣线
- 逻辑线：结算 → 接任务 → 准备 → 压力 → 新资源

#### 人物关系和出场顺序
- 出场顺序：江晨、周薄森
- 人物关系变化：上司更信任主角

#### 结尾设定和钩子
- 结尾设定：任务倒计时启动
- 章尾钩子：更强对手预告 — 期待度：强
"""


class OhBlueprintParserTests(unittest.TestCase):
    def test_parse_legacy_core_events(self) -> None:
        parsed = parse_oh_blueprint(LEGACY_SAMPLE)
        self.assertEqual(parsed["chapter_title"], "老兵的礼物")
        self.assertEqual(parsed["legacy"]["core_events"], ["事件A", "事件B"])
        directive = build_chapter_directive(parsed, LEGACY_SAMPLE)
        self.assertIn("事件A", directive["must_cover_nodes"])
        self.assertEqual(directive["word_target"], 1858)
        self.assertIn("江晨", directive["appearance_order"])

    def test_parse_new_blueprint_sections(self) -> None:
        parsed = parse_oh_blueprint(NEW_SAMPLE)
        self.assertEqual(parsed["summary"]["cause"], "系统结算完毕")
        self.assertEqual(parsed["plot_lines"]["logic_line"], "结算 → 接任务 → 准备 → 压力 → 新资源")
        directive = build_chapter_directive(parsed, NEW_SAMPLE)
        self.assertIn("系统结算完毕", directive["must_cover_nodes"])
        self.assertEqual(directive["logic_line"], "结算 → 接任务 → 准备 → 压力 → 新资源")


if __name__ == "__main__":
    unittest.main()
