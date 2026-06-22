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

from review_report_merge import build_review_merge_report, load_review_blocking  # noqa: E402


class ReviewReportMergeTests(unittest.TestCase):
    def test_blocking_count_from_review_results(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / ".webnovel" / "tmp").mkdir(parents=True)
        payload = {
            "chapter": 3,
            "issues_count": 2,
            "blocking_count": 1,
            "issues": [
                {
                    "description": "角色位置矛盾",
                    "blocking": True,
                    "location": "正文/第003章.md:42",
                    "fix_hint": "统一为营区宿舍",
                },
                {
                    "description": "轻微措辞",
                    "blocking": False,
                },
            ],
        }
        (root / ".webnovel" / "tmp" / "review_results.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        review = load_review_blocking(root, 3)
        self.assertEqual(review["blocking_count"], 1)
        report = build_review_merge_report(root, chapter=3)
        self.assertIn("webnovel blocking_count**：1", report["markdown"])
        self.assertIn("角色位置矛盾", report["markdown"])


if __name__ == "__main__":
    unittest.main()
