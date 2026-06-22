#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oh_compat.resolve_consistency_scripts_dir 单元测试。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_CONSISTENCY_DIR = Path(__file__).resolve().parents[1]
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))

from oh_compat import (  # noqa: E402
    CONSISTENCY_ENGINE_VERSION,
    resolve_consistency_scripts_dir,
)


class TestResolveConsistencyScriptsDir(unittest.TestCase):
    def test_prefers_vendored_project_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "scripts" / "consistency"
            engine.mkdir(parents=True)
            (engine / "webnovel.py").write_text("# stub\n", encoding="utf-8")
            (root / ".story-deployed").write_text(
                "\n".join(
                    [
                        "consistency_mode: on",
                        f"consistency_engine_version: {CONSISTENCY_ENGINE_VERSION}",
                        "consistency_scripts_dir: scripts/consistency",
                        f"oh_repo_root: {Path('/unused/oh').as_posix()}",
                    ]
                ),
                encoding="utf-8",
            )
            resolved = resolve_consistency_scripts_dir(root)
            self.assertEqual(resolved, engine.resolve())

    def test_falls_back_to_oh_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            oh = root / "oh-src"
            engine = oh / "scripts" / "consistency"
            engine.mkdir(parents=True)
            (engine / "webnovel.py").write_text("# stub\n", encoding="utf-8")
            (root / ".story-deployed").write_text(
                f"consistency_mode: on\noh_repo_root: {oh}\n",
                encoding="utf-8",
            )
            resolved = resolve_consistency_scripts_dir(root)
            self.assertEqual(resolved, engine.resolve())


if __name__ == "__main__":
    unittest.main()
