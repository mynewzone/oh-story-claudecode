#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""oh gaps + webnovel doctor + tracking_drift 合并诊断（Phase 4/6）。"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))
if str(_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_DIR))

from data_modules.doctor import build_doctor_report, format_doctor_report  # noqa: E402
from oh_compat import oh_repo_root, resolve_consistency_mode  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402
from tracking_render import detect_tracking_drift  # noqa: E402

SCHEMA_VERSION = "oh-doctor-merge/v1"


def _candidate_gap_scripts() -> list[Path]:
    root = oh_repo_root()
    candidates = [
        root / ".claude" / "hooks" / "detect-story-gaps.sh",
        root / "skills" / "story-setup" / "references" / "templates" / "hooks" / "detect-story-gaps.sh",
    ]
    return [path for path in candidates if path.is_file()]


def run_oh_gaps(project_root: Path | None = None) -> dict[str, Any]:
    script = next(iter(_candidate_gap_scripts()), None)
    if script is None:
        return {
            "ok": True,
            "source": "detect-story-gaps.sh",
            "skipped": True,
            "message": "detect-story-gaps.sh 未找到",
            "output": "",
            "warnings": [],
        }

    env = os.environ.copy()
    env.setdefault("LC_ALL", "C")
    if project_root is not None:
        env["STORY_PROJECT_ROOT"] = str(project_root)

    try:
        completed = subprocess.run(
            ["bash", str(script)],
            cwd=str(script.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "ok": False,
            "source": str(script),
            "skipped": False,
            "message": str(exc),
            "output": "",
            "warnings": [],
        }

    output = (completed.stdout or "").strip()
    warnings = [line.strip() for line in output.splitlines() if line.strip().startswith("[WARN]")]
    return {
        "ok": completed.returncode == 0,
        "source": str(script),
        "skipped": False,
        "returncode": completed.returncode,
        "output": output,
        "warnings": warnings,
    }


def build_merged_doctor_report(
    project_root: Path,
    *,
    chapter: int | None = None,
    deep: bool = False,
) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    webnovel_report = build_doctor_report(project_root, chapter=chapter, deep=deep)
    oh_gaps = run_oh_gaps(project_root)
    drifts = []
    if resolve_consistency_mode(project_root) == "on":
        drifts = detect_tracking_drift(project_root, chapter=chapter)

    drift_checks = [
        {
            "id": f"tracking_drift.{item['path']}",
            "status": "warning",
            "severity": "warning",
            "message": item["message"],
            "path": item["path"],
            "repair": item["repair"],
        }
        for item in drifts
    ]

    gap_checks = [
        {
            "id": f"oh_gaps.{index + 1}",
            "status": "warning",
            "severity": "warning",
            "message": warning,
            "path": "",
            "repair": "按 WARN 提示补全设定/大纲/Story System，或运行 sync_tracking.py 重投影。",
        }
        for index, warning in enumerate(oh_gaps.get("warnings") or [])
    ]

    merged_checks = list(webnovel_report.get("checks") or []) + gap_checks + drift_checks
    blocking = sum(1 for item in merged_checks if item.get("severity") == "blocker")
    warnings = sum(1 for item in merged_checks if item.get("severity") == "warning")

    return {
        "schema_version": SCHEMA_VERSION,
        "ok": blocking == 0,
        "project_root": str(project_root),
        "chapter": chapter,
        "consistency_mode": resolve_consistency_mode(project_root),
        "summary": {
            "blocking": blocking,
            "warnings": warnings,
            "tracking_drift": len(drifts),
            "oh_gap_warnings": len(oh_gaps.get("warnings") or []),
        },
        "sections": {
            "webnovel_doctor": webnovel_report,
            "oh_gaps": oh_gaps,
            "tracking_drift": drifts,
        },
        "checks": merged_checks,
    }


def format_merged_report(report: dict[str, Any], output_format: str = "text") -> str:
    if output_format == "json":
        return json.dumps(report, ensure_ascii=False, indent=2)

    lines = [
        f"{'OK' if report.get('ok') else 'WARN'} doctor_merge",
        f"project_root: {report.get('project_root')}",
        f"consistency_mode: {report.get('consistency_mode')}",
        (
            "summary: "
            f"blocking={report.get('summary', {}).get('blocking', 0)}, "
            f"warnings={report.get('summary', {}).get('warnings', 0)}, "
            f"tracking_drift={report.get('summary', {}).get('tracking_drift', 0)}"
        ),
        "",
        "## webnovel doctor",
        format_doctor_report(report.get("sections", {}).get("webnovel_doctor") or {}, "text"),
    ]

    oh_gaps = report.get("sections", {}).get("oh_gaps") or {}
    if oh_gaps.get("output"):
        lines.extend(["", "## oh gaps", oh_gaps["output"]])

    drifts = report.get("sections", {}).get("tracking_drift") or []
    if drifts:
        lines.extend(["", "## tracking_drift"])
        for item in drifts:
            lines.append(f"- {item['path']}: {item['message']}")
            lines.append(f"  repair: {item['repair']}")
    return "\n".join(lines)


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="合并 oh gaps、webnovel doctor 与 tracking_drift")
    parser.add_argument("--project-root", required=True, help="长篇书目录")
    parser.add_argument("--chapter", type=int, help="检查截止章节")
    parser.add_argument("--deep", action="store_true", help="深度 doctor 检查")
    parser.add_argument("--format", choices=["json", "text"], default="json")
    args = parser.parse_args()

    report = build_merged_doctor_report(
        Path(args.project_root),
        chapter=args.chapter,
        deep=args.deep,
    )
    print(format_merged_report(report, args.format))
    raise SystemExit(0 if report.get("ok") else 1)


if __name__ == "__main__":
    main()
