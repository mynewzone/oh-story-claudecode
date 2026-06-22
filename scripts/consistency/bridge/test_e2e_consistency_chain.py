#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Phase 7：consistency 链端到端冒烟（bootstrap → 细纲合同 → 融合审查 → doctor）。"""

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

from blueprint_to_contract import blueprint_to_contract  # noqa: E402
from doctor_merge import build_merged_doctor_report  # noqa: E402
from import_bootstrap import import_bootstrap  # noqa: E402
from review_report_merge import build_review_merge_report  # noqa: E402

from data_modules.project_phase import resolve_project_phase  # noqa: E402


CHAPTER3_BLUEPRINT = """## 细纲（第 3 章）

### 第3章：新任务
- 核心事件：系统发布新任务
- 目标情绪：期待
- 章尾钩子：倒计时开始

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
- 出场顺序：主角A、配角B
"""


def _write_tracking(root: Path) -> None:
    tracking = root / "追踪"
    tracking.mkdir(parents=True, exist_ok=True)
    (tracking / "上下文.md").write_text(
        "- 最后完成章节：第 2 章\n- 当前叙事阶段：测试\n",
        encoding="utf-8",
    )
    (tracking / "角色状态.md").write_text(
        """# 角色状态追踪

## 主角A
- **当前身份**：学生
- **当前能力**：剑术
- **关键关系**：
  - 与配角B：同学
- **公众形象**：低调
- **状态变更记录**：
  - 第2章：突破瓶颈
""",
        encoding="utf-8",
    )
    (tracking / "伏笔.md").write_text(
        """# 伏笔追踪

## 伏笔状态表（已埋·待回收）

| ID | 伏笔内容 | 埋设章节 | 预计回收章节 | 状态 | 重要度 |
|----|---------|---------|-------------|------|--------|
| F001 | 神秘玉佩 | 第1章 | [待补充] | 已埋 | 高 |
""",
        encoding="utf-8",
    )
    (tracking / "时间线.md").write_text("# 时间线\n\n| 章节 | 事件 |\n|------|------|\n", encoding="utf-8")


def _build_minimal_oh_book(root: Path) -> None:
    (root / "设定").mkdir()
    (root / "设定" / "题材定位.md").write_text("- 主角A：主角\n- 题材：都市\n", encoding="utf-8")
    _write_tracking(root)

    prose = root / "正文"
    prose.mkdir()
    for chapter, title in ((1, "开端"), (2, "续章")):
        (prose / f"第{chapter:03d}章_{title}.md").write_text(
            f"# 第{chapter}章 {title}\n\n" + ("测试正文。" * 80),
            encoding="utf-8",
        )

    (root / "大纲").mkdir()
    (root / ".story-deployed").write_text(
        "consistency_mode: on\nconsistency_engine_version: 0.1.0-phase1\n",
        encoding="utf-8",
    )


class E2EConsistencyChainTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.project = Path(self._tmpdir.name) / "book"
        self.project.mkdir()
        _build_minimal_oh_book(self.project)

    def test_bootstrap_plan_review_doctor_chain(self) -> None:
        bootstrap = import_bootstrap(self.project, skip_sync=False)
        self.assertTrue(bootstrap.get("ok"), bootstrap)
        self.assertEqual(bootstrap.get("latest_chapter"), 2)
        self.assertTrue((self.project / ".story-system" / "commits" / "chapter_002.commit.json").is_file())

        phase = resolve_project_phase(self.project, chapter=3)
        self.assertGreaterEqual(phase.latest_accepted_chapter, 2)

        outline = self.project / "大纲" / "细纲_第003章.md"
        outline.write_text(CHAPTER3_BLUEPRINT, encoding="utf-8")
        contract = blueprint_to_contract(self.project, chapter=3)
        self.assertTrue(contract.get("ok"), contract)
        self.assertTrue((self.project / ".story-system" / "chapters" / "chapter_003.json").is_file())

        review_json = self.project / ".webnovel" / "tmp" / "review_results.json"
        review_json.parent.mkdir(parents=True, exist_ok=True)
        review_json.write_text(
            json.dumps({"blocking_count": 0, "issues": []}, ensure_ascii=False),
            encoding="utf-8",
        )
        merge = build_review_merge_report(self.project, chapter=3)
        self.assertIn("webnovel blocking_count", merge["markdown"])
        self.assertEqual(merge.get("blocking_count"), 0)

        doctor = build_merged_doctor_report(self.project, chapter=2)
        self.assertIn("summary", doctor)
        self.assertIn("tracking_drift", doctor["summary"])
        self.assertIn("webnovel_doctor", doctor["sections"])


if __name__ == "__main__":
    unittest.main()
