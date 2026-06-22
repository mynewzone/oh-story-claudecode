#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""将 oh 创作审查与 webnovel reviewer 结果合并为统一报告块（Phase 6）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))
if str(_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_DIR))

from oh_compat import resolve_consistency_mode  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402

from data_modules.review_schema import parse_review_output  # noqa: E402

SCHEMA_VERSION = "oh-review-merge/v1"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return payload if isinstance(payload, dict) else {}


def load_review_blocking(project_root: Path, chapter: int) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    review_path = project_root / ".webnovel" / "tmp" / "review_results.json"
    raw = _read_json(review_path)
    if not raw:
        return {
            "ok": False,
            "chapter": chapter,
            "review_results_path": str(review_path),
            "blocking_count": 0,
            "issues_count": 0,
            "blocking_issues": [],
            "error": "missing_review_results",
        }

    parsed = parse_review_output(chapter=chapter, raw=raw)
    normalized = parsed.to_dict()
    blocking_issues = [issue for issue in normalized.get("issues", []) if issue.get("blocking")]
    return {
        "ok": True,
        "chapter": chapter,
        "review_results_path": str(review_path),
        "blocking_count": int(normalized.get("blocking_count") or 0),
        "issues_count": int(normalized.get("issues_count") or 0),
        "blocking_issues": blocking_issues,
        "review_result": normalized,
    }


def render_fusion_markdown(
    *,
    chapter: int,
    creative_summary: str,
    consistency_summary: str,
    review_payload: dict[str, Any],
) -> str:
    blocking_count = int(review_payload.get("blocking_count") or 0)
    lines = [
        "## 融合审查（consistency_mode=on）",
        "",
        f"- **章节**：第 {chapter} 章",
        f"- **webnovel blocking_count**：{blocking_count}",
        "",
        "### 一、创作质量（oh agents）",
        creative_summary.strip() or "（见上文 Verdict Summary / Findings）",
        "",
        "### 二、事实 blocking（reviewer / review-pipeline）",
    ]

    if blocking_count <= 0:
        lines.append("- blocking_count=0，无事实阻断项。")
    else:
        for index, issue in enumerate(review_payload.get("blocking_issues") or [], start=1):
            description = str(issue.get("description") or issue.get("issue") or "未命名问题")
            location = str(issue.get("location") or "")
            fix_hint = str(issue.get("fix_hint") or issue.get("fix") or "")
            lines.append(f"{index}. {description}")
            if location:
                lines.append(f"   - 位置：{location}")
            if fix_hint:
                lines.append(f"   - 修复：{fix_hint}")

    lines.extend(
        [
            "",
            "### 三、推理冲突（consistency-checker）",
            consistency_summary.strip() or "（见上文 consistency-checker FINDINGS / REASONING_CHAINS）",
            "",
        ]
    )
    return "\n".join(lines)


def build_review_merge_report(
    project_root: Path,
    *,
    chapter: int,
    creative_summary: str = "",
    consistency_summary: str = "",
) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    review_payload = load_review_blocking(project_root, chapter)
    markdown = render_fusion_markdown(
        chapter=chapter,
        creative_summary=creative_summary,
        consistency_summary=consistency_summary,
        review_payload=review_payload,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": review_payload.get("ok", False) or review_payload.get("blocking_count", 0) == 0,
        "project_root": str(project_root),
        "chapter": chapter,
        "consistency_mode": resolve_consistency_mode(project_root),
        "blocking_count": review_payload.get("blocking_count", 0),
        "review": review_payload,
        "markdown": markdown,
    }


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="合并 oh 审查与 webnovel reviewer blocking 报告块")
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--chapter", type=int, required=True)
    parser.add_argument("--creative-summary", default="", help="oh 创作质量摘要（可选）")
    parser.add_argument("--consistency-summary", default="", help="consistency-checker 推理摘要（可选）")
    parser.add_argument("--format", choices=["json", "markdown", "text"], default="json")
    args = parser.parse_args()

    report = build_review_merge_report(
        Path(args.project_root),
        chapter=args.chapter,
        creative_summary=args.creative_summary,
        consistency_summary=args.consistency_summary,
    )
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(report["markdown"])
    raise SystemExit(0 if report.get("ok") else 1)


if __name__ == "__main__":
    main()
