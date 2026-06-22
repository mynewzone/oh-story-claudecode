#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CHAPTER_COMMIT + state.json → oh 追踪/*.md 投影（Phase 4）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BRIDGE_DIR = Path(__file__).resolve().parent
_CONSISTENCY_DIR = _BRIDGE_DIR.parent
if str(_CONSISTENCY_DIR) not in sys.path:
    sys.path.insert(0, str(_CONSISTENCY_DIR))
if str(_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_DIR))

from oh_compat import resolve_consistency_mode  # noqa: E402
from runtime_compat import enable_windows_utf8_stdio  # noqa: E402
from tracking_render import (  # noqa: E402
    detect_tracking_drift,
    sync_tracking_payload,
    write_tracking_files,
)


def sync_tracking(
    project_root: Path,
    *,
    chapter: int | None = None,
    dry_run: bool = False,
) -> dict:
    project_root = project_root.expanduser().resolve()
    mode = resolve_consistency_mode(project_root)
    if mode != "on":
        return {
            "ok": False,
            "error": "consistency_mode_off",
            "message": "consistency_mode 未启用；追踪仍由 oh 手更维护。",
            "project_root": str(project_root),
        }

    if not (project_root / ".story-system").is_dir():
        return {
            "ok": False,
            "error": "missing_story_system",
            "message": "缺少 .story-system/，请先运行 init_consistency_layout.py 或 /story-setup。",
            "project_root": str(project_root),
        }

    payload = sync_tracking_payload(project_root, chapter=chapter)
    written = write_tracking_files(project_root, payload["files"], dry_run=dry_run)
    drift = detect_tracking_drift(project_root, chapter=chapter) if not dry_run else []
    return {
        **payload,
        "dry_run": dry_run,
        "written": written,
        "drift_before_sync": drift,
    }


def main() -> None:
    enable_windows_utf8_stdio()
    parser = argparse.ArgumentParser(description="将 CHAPTER_COMMIT 投影到 oh 追踪/*.md")
    parser.add_argument("--project-root", required=True, help="长篇书目录")
    parser.add_argument("--chapter", type=int, help="同步截止章节（默认全部 accepted commit）")
    parser.add_argument("--dry-run", action="store_true", help="只生成内容，不写文件")
    parser.add_argument(
        "--check-drift",
        action="store_true",
        help="仅检查 tracking_drift，不写文件",
    )
    parser.add_argument("--format", choices=["json", "text"], default="json")
    args = parser.parse_args()

    project_root = Path(args.project_root)
    if args.check_drift:
        drifts = detect_tracking_drift(project_root, chapter=args.chapter)
        result = {
            "ok": len(drifts) == 0,
            "project_root": str(project_root.resolve()),
            "chapter": args.chapter,
            "drift_count": len(drifts),
            "drifts": drifts,
        }
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            if result["ok"]:
                print("OK tracking drift: none")
            else:
                print(f"WARN tracking drift: {len(drifts)} file(s)")
                for item in drifts:
                    print(f"- {item['path']}: {item['message']}")
        raise SystemExit(0 if result["ok"] else 1)

    result = sync_tracking(project_root, chapter=args.chapter, dry_run=args.dry_run)
    if args.format == "json":
        printable = dict(result)
        if not args.dry_run:
            printable.pop("files", None)
        print(json.dumps(printable, ensure_ascii=False, indent=2))
    else:
        status = "OK" if result.get("ok") else "ERROR"
        print(f"{status} sync_tracking")
        print(f"project_root: {result.get('project_root')}")
        if result.get("error"):
            print(f"error: {result.get('error')} — {result.get('message')}")
        else:
            print(f"commits: {result.get('commit_count')}")
            for path in result.get("written") or []:
                print(f"written: {path}")
    raise SystemExit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
