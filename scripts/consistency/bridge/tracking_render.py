#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CHAPTER_COMMIT + state.json → oh 追踪/*.md 投影渲染（Phase 4 内部模块）。"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from data_modules.commit_artifacts import extraction_dict, extraction_list, extraction_text
from data_modules.state_validator import (
    is_resolved_foreshadowing_status,
    normalize_foreshadowing_tier,
    resolve_chapter_field,
)

PROJECTION_BANNER = (
    "<!-- 本文件由 sync_tracking.py 从 CHAPTER_COMMIT + state.json 投影生成。"
    "手改与 commit 不一致时 doctor_merge 会报 tracking_drift。-->\n\n"
)

_BANNER_RE = re.compile(r"^<!--\s*本文件由 sync_tracking\.py.*?\-->\s*", re.DOTALL)

IDENTITY_KEYS = ("identity", "当前身份", "role", "身份", "title")
ABILITY_KEYS = ("ability", "capabilities", "skills", "当前能力", "能力", "power")
PUBLIC_IMAGE_KEYS = ("public_image", "公众形象", "reputation", "image")
FORESHADOWING_KEYS = ("foreshadowing", "待回收伏笔", "pending_foreshadowing")

TIER_TO_IMPORTANCE = {
    "核心": "高",
    "支线": "中",
    "装饰": "低",
}


def strip_projection_banner(text: str) -> str:
    return _BANNER_RE.sub("", str(text or "").lstrip("\ufeff"))


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return payload if isinstance(payload, dict) else {}


def commit_path(project_root: Path, chapter: int) -> Path:
    return project_root / ".story-system" / "commits" / f"chapter_{chapter:03d}.commit.json"


def list_accepted_commits(
    project_root: Path,
    *,
    up_to_chapter: int | None = None,
) -> list[tuple[int, dict[str, Any]]]:
    commits_dir = project_root / ".story-system" / "commits"
    if not commits_dir.is_dir():
        return []

    items: list[tuple[int, dict[str, Any]]] = []
    for path in sorted(commits_dir.glob("chapter_*.commit.json")):
        match = re.search(r"chapter_(\d+)\.commit\.json$", path.name)
        if not match:
            continue
        chapter = int(match.group(1))
        if up_to_chapter is not None and chapter > up_to_chapter:
            continue
        payload = read_json(path)
        if str(payload.get("meta", {}).get("status") or "") != "accepted":
            continue
        items.append((chapter, payload))
    return items


def _pick_mapping_value(data: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = data.get(key)
        if value is None:
            continue
        if isinstance(value, list):
            text = "、".join(str(item).strip() for item in value if str(item).strip())
        else:
            text = str(value).strip()
        if text:
            return text
    return ""


def _flatten_entity_fields(entity_bucket: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in entity_bucket.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                flat[f"{key}.{sub_key}"] = sub_value
                flat[sub_key] = sub_value
        else:
            flat[key] = value
    return flat


def _entity_display_name(entity_id: str, entity_bucket: dict[str, Any]) -> str:
    for key in ("canonical_name", "name", "display_name"):
        value = str(entity_bucket.get(key) or "").strip()
        if value:
            return value
    return entity_id


def _list_entities_from_index(project_root: Path) -> list[dict[str, Any]]:
    db_path = project_root / ".webnovel" / "index.db"
    if not db_path.is_file():
        return []
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, canonical_name, tier, is_protagonist
            FROM entities
            ORDER BY is_protagonist DESC, tier ASC, canonical_name ASC
            """
        ).fetchall()
        conn.close()
    except sqlite3.Error:
        return []
    return [dict(row) for row in rows]


def collect_entity_ids(state: dict[str, Any], project_root: Path) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()

    def add(entity_id: str) -> None:
        text = str(entity_id or "").strip()
        if not text or text in seen:
            return
        seen.add(text)
        ordered.append(text)

    protagonist = str((state.get("protagonist_state") or {}).get("name") or "").strip()
    if protagonist:
        add(protagonist)

    for row in _list_entities_from_index(project_root):
        add(str(row.get("id") or ""))

    entity_state = state.get("entity_state") or {}
    if isinstance(entity_state, dict):
        for entity_id in sorted(entity_state):
            add(entity_id)

    relationships = state.get("relationships") or {}
    if isinstance(relationships, dict):
        for entity_id in sorted(relationships):
            add(entity_id)

    return ordered


def _relationship_lines(
    entity_id: str,
    state: dict[str, Any],
    project_root: Path,
    current_chapter: int,
) -> list[str]:
    lines: list[str] = []
    relationships = state.get("relationships") or {}
    bucket = relationships.get(entity_id) if isinstance(relationships, dict) else None
    if isinstance(bucket, dict):
        for other, desc in sorted(bucket.items()):
            text = str(desc or "").strip()
            if text:
                lines.append(f"  - 与{other}：{text}")
            else:
                lines.append(f"  - 与{other}：关系待补充")

    db_path = project_root / ".webnovel" / "index.db"
    if db_path.is_file():
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT from_entity, to_entity, type, description, chapter
                FROM relationship_events
                WHERE (from_entity = ? OR to_entity = ?) AND chapter <= ?
                ORDER BY chapter ASC, id ASC
                """,
                (entity_id, entity_id, current_chapter),
            ).fetchall()
            conn.close()
            latest: dict[tuple[str, str], sqlite3.Row] = {}
            for row in rows:
                pair = tuple(sorted([str(row["from_entity"]), str(row["to_entity"])]))
                latest[pair] = row
            for row in latest.values():
                other = (
                    str(row["to_entity"])
                    if str(row["from_entity"]) == entity_id
                    else str(row["from_entity"])
                )
                desc = str(row["description"] or row["type"] or "关系待补充").strip()
                chapter = int(row["chapter"] or 0)
                suffix = f"（第{chapter}章变化）" if chapter > 0 else ""
                lines.append(f"  - 与{other}：{desc}{suffix}")
        except sqlite3.Error:
            pass

    deduped: list[str] = []
    seen: set[str] = set()
    for line in lines:
        if line not in seen:
            seen.add(line)
            deduped.append(line)
    return deduped


def _collect_change_records(
    commits: list[tuple[int, dict[str, Any]]],
    entity_id: str,
    *,
    limit: int = 10,
) -> list[str]:
    records: list[tuple[int, str]] = []
    for chapter, payload in commits:
        for delta in extraction_list(payload, "state_deltas"):
            if not isinstance(delta, dict):
                continue
            if str(delta.get("entity_id") or "").strip() != entity_id:
                continue
            field = str(delta.get("field") or delta.get("field_path") or "").strip()
            new_value = str(delta.get("new") or delta.get("new_value") or "").strip()
            if new_value:
                records.append((chapter, f"第{chapter}章：{field} → {new_value}" if field else f"第{chapter}章：{new_value}"))
        for event in extraction_list(payload, "accepted_events"):
            if not isinstance(event, dict):
                continue
            if str(event.get("event_type") or "") != "character_state_changed":
                continue
            subject = str(event.get("subject") or "").strip()
            event_entity = str((event.get("payload") or {}).get("entity_id") or subject).strip()
            if event_entity != entity_id:
                continue
            payload_data = event.get("payload") or {}
            field = str(payload_data.get("field") or payload_data.get("field_path") or "").strip()
            new_value = str(
                payload_data.get("new")
                or payload_data.get("new_value")
                or payload_data.get("new_state")
                or ""
            ).strip()
            if new_value:
                records.append(
                    (
                        chapter,
                        f"第{chapter}章：{field} → {new_value}" if field else f"第{chapter}章：{new_value}",
                    )
                )
    records.sort(key=lambda item: item[0])
    return [text for _, text in records[-limit:]]


def render_character_states_md(
    state: dict[str, Any],
    project_root: Path,
    *,
    current_chapter: int,
    commits: list[tuple[int, dict[str, Any]]],
) -> str:
    lines = [PROJECTION_BANNER.rstrip(), "# 角色状态追踪", ""]
    entity_state = state.get("entity_state") or {}
    if not isinstance(entity_state, dict):
        entity_state = {}

    entity_ids = collect_entity_ids(state, project_root)
    if not entity_ids:
        lines.append("> 暂无角色状态投影。请先完成 chapter-commit 或 import/bootstrap。")
        return "\n".join(lines) + "\n"

    for entity_id in entity_ids:
        bucket = entity_state.get(entity_id) or {}
        if not isinstance(bucket, dict):
            bucket = {}
        flat = _flatten_entity_fields(bucket)
        display_name = _entity_display_name(entity_id, flat)

        lines.append(f"## {display_name}")
        identity = _pick_mapping_value(flat, IDENTITY_KEYS)
        ability = _pick_mapping_value(flat, ABILITY_KEYS)
        public_image = _pick_mapping_value(flat, PUBLIC_IMAGE_KEYS)
        foreshadowing = _pick_mapping_value(flat, FORESHADOWING_KEYS)

        lines.append(f"- **当前身份**：{identity or '待补充'}")
        lines.append(f"- **当前能力**：{ability or '待补充'}")

        rel_lines = _relationship_lines(entity_id, state, project_root, current_chapter)
        lines.append("- **关键关系**：")
        if rel_lines:
            lines.extend(rel_lines)
        else:
            lines.append("  - 待补充")

        lines.append(f"- **公众形象**：{public_image or '待补充'}")
        lines.append(f"- **待回收伏笔**：{foreshadowing or '见 `追踪/伏笔.md`'}")
        lines.append("- **状态变更记录**：")
        change_records = _collect_change_records(commits, entity_id)
        if change_records:
            for record in change_records:
                lines.append(f"  - {record}")
        else:
            lines.append("  - 待补充")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _foreshadowing_rows(state: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    plot_threads = state.get("plot_threads") or {}
    raw_items = plot_threads.get("foreshadowing") if isinstance(plot_threads, dict) else []
    if not isinstance(raw_items, list):
        raw_items = []

    pending: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    for index, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        record = dict(item)
        record["foreshadow_id"] = f"F{index:03d}"
        if is_resolved_foreshadowing_status(record.get("status")):
            resolved.append(record)
        else:
            pending.append(record)
    return pending, resolved


def _importance_from_tier(raw_tier: Any) -> str:
    tier = normalize_foreshadowing_tier(raw_tier)
    return TIER_TO_IMPORTANCE.get(tier, "中")


def render_foreshadowing_md(
    state: dict[str, Any],
    commits: list[tuple[int, dict[str, Any]]],
) -> str:
    pending, resolved = _foreshadowing_rows(state)

    for chapter, payload in commits:
        for event in extraction_list(payload, "accepted_events"):
            if not isinstance(event, dict):
                continue
            event_type = str(event.get("event_type") or "")
            if event_type not in {"open_loop_created", "promise_created"}:
                continue
            if event_type == "open_loop_closed" or event_type == "promise_paid_off":
                continue
            content = str((event.get("payload") or {}).get("content") or event.get("subject") or "").strip()
            if not content:
                continue
            if any(str(item.get("content") or "") == content for item in pending + resolved):
                continue
            pending.append(
                {
                    "foreshadow_id": f"F{len(pending) + len(resolved) + 1:03d}",
                    "content": content,
                    "planted_chapter": chapter,
                    "target_chapter": None,
                    "status": "已埋",
                    "tier": "支线",
                }
            )

    lines = [
        PROJECTION_BANNER.rstrip(),
        "# 伏笔追踪",
        "",
        "## 伏笔状态表（已埋·待回收）",
        "",
        "| ID | 伏笔内容 | 埋设章节 | 预计回收章节 | 状态 | 重要度 |",
        "|----|---------|---------|-------------|------|--------|",
    ]

    if pending:
        for item in pending:
            planted = resolve_chapter_field(item, ["planted_chapter", "added_chapter", "chapter"])
            target = resolve_chapter_field(
                item,
                ["target_chapter", "due_chapter", "deadline_chapter", "resolve_by_chapter"],
            )
            status = "已埋" if not is_resolved_foreshadowing_status(item.get("status")) else "已回收"
            lines.append(
                "| {id} | {content} | 第{planted}章 | {target} | {status} | {importance} |".format(
                    id=item.get("foreshadow_id") or "-",
                    content=str(item.get("content") or "").replace("|", "\\|"),
                    planted=planted if planted is not None else "[待补充]",
                    target=f"第{target}章" if target is not None else "[待补充]",
                    status=status,
                    importance=_importance_from_tier(item.get("tier")),
                )
            )
    else:
        lines.append("| - | 暂无待回收伏笔 | - | - | - | - |")

    lines.extend(["", "## 本段内已回收 / 已兑现", "", "| 章节 | 已回收内容 |", "|------|-----------|"])
    if resolved:
        for item in resolved:
            chapter = resolve_chapter_field(item, ["resolved_chapter", "planted_chapter"]) or "[待补充]"
            content = str(item.get("content") or "").replace("|", "\\|")
            lines.append(f"| 第{chapter}章 | {content} |")
    else:
        lines.append("| - | 暂无 |")

    for chapter, payload in commits:
        for event in extraction_list(payload, "accepted_events"):
            if not isinstance(event, dict):
                continue
            if str(event.get("event_type") or "") not in {"open_loop_closed", "promise_paid_off"}:
                continue
            content = str((event.get("payload") or {}).get("content") or event.get("subject") or "").strip()
            if content:
                lines.append(f"| 第{chapter}章 | {content.replace('|', '\\|')} |")

    return "\n".join(lines) + "\n"


def _chapter_contract(project_root: Path, chapter: int) -> dict[str, Any]:
    return read_json(project_root / ".story-system" / "chapters" / f"chapter_{chapter:03d}.json")


def _timeline_entries(
    commits: list[tuple[int, dict[str, Any]]],
    project_root: Path,
) -> list[tuple[int, str]]:
    entries: list[tuple[int, str]] = []
    for chapter, payload in commits:
        contract = _chapter_contract(project_root, chapter)
        directive = contract.get("chapter_directive") or {}
        if isinstance(directive, dict):
            time_anchor = str(directive.get("time_anchor") or "").strip()
            if time_anchor:
                entries.append((chapter, f"第{chapter}章 | 章纲时间锚点：{time_anchor}"))

        for node in directive.get("must_cover_nodes") or []:
            text = str(node or "").strip()
            if text and any(token in text for token in ("当天", "翌日", "凌晨", "早上", "晚上", "同日", "一夜")):
                entries.append((chapter, f"第{chapter}章 | {text}"))

        summary = extraction_text(payload, "summary_text")
        if summary:
            first_line = summary.splitlines()[0].strip().lstrip("#").strip()
            if first_line:
                entries.append((chapter, f"第{chapter}章 | {first_line}"))

        for scene in extraction_list(payload, "scenes"):
            if not isinstance(scene, dict):
                continue
            when = str(scene.get("time") or scene.get("time_anchor") or "").strip()
            where = str(scene.get("location") or "").strip()
            summary_text = str(scene.get("summary") or "").strip()
            detail = " / ".join(part for part in (when, where, summary_text) if part)
            if detail:
                entries.append((chapter, f"第{chapter}章 | {detail}"))

        meta = extraction_dict(payload, "chapter_meta")
        for key in ("time_anchor", "story_time", "timeline_note"):
            value = str(meta.get(key) or "").strip()
            if value:
                entries.append((chapter, f"第{chapter}章 | {value}"))

        for event in extraction_list(payload, "accepted_events"):
            if not isinstance(event, dict):
                continue
            payload_data = event.get("payload") or {}
            for key in ("time_anchor", "story_time", "when", "timeline"):
                value = str(payload_data.get(key) or "").strip()
                if value:
                    entries.append((chapter, f"第{chapter}章 | {value}"))

    entries.sort(key=lambda item: (item[0], item[1]))
    deduped: list[tuple[int, str]] = []
    seen: set[str] = set()
    for chapter, text in entries:
        if text in seen:
            continue
        seen.add(text)
        deduped.append((chapter, text))
    return deduped


def render_timeline_md(
    commits: list[tuple[int, dict[str, Any]]],
    project_root: Path,
) -> str:
    lines = [
        PROJECTION_BANNER.rstrip(),
        "# 故事时间线",
        "",
        "> 由 accepted CHAPTER_COMMIT 事件与章纲 time_anchor 投影；相对时间标记优先。",
        "",
        "| 章节 | 故事时间 / 事件 |",
        "|------|----------------|",
    ]
    entries = _timeline_entries(commits, project_root)
    if entries:
        for _, text in entries:
            if " | " in text:
                chapter_part, event_part = text.split(" | ", 1)
                lines.append(f"| {chapter_part} | {event_part.replace('|', '\\|')} |")
            else:
                lines.append(f"| - | {text.replace('|', '\\|')} |")
    else:
        lines.append("| - | 暂无时间线投影。请先完成 chapter-commit 或 import/bootstrap。 |")
    return "\n".join(lines) + "\n"


def _read_summary_snippet(project_root: Path, chapter: int) -> str:
    summary_path = project_root / ".webnovel" / "summaries" / f"ch{chapter:04d}.md"
    if not summary_path.is_file():
        return ""
    text = summary_path.read_text(encoding="utf-8").strip()
    for line in text.splitlines():
        cleaned = line.strip().lstrip("#").strip()
        if cleaned and cleaned != "剧情摘要":
            return cleaned
    return text.splitlines()[0].strip() if text else ""


def _count_pending_foreshadowing(state: dict[str, Any]) -> int:
    pending, _ = _foreshadowing_rows(state)
    return len(pending)


def render_context_md(
    state: dict[str, Any],
    commits: list[tuple[int, dict[str, Any]]],
    project_root: Path,
) -> str:
    progress = state.get("progress") or {}
    current_chapter = int(progress.get("current_chapter") or 0)
    total_words = int(progress.get("total_words") or 0)
    last_updated = str(progress.get("last_updated") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    if current_chapter <= 0 and commits:
        current_chapter = commits[-1][0]

    title = str((state.get("project_info") or {}).get("title") or project_root.name)
    lines = [
        PROJECTION_BANNER.rstrip(),
        "# 写作进度",
        "",
        f"- 最后完成章节：第 {current_chapter} 章" if current_chapter > 0 else "- 最后完成章节：暂无",
        f"- 更新时间：{last_updated}",
        f"- 本期完成：accepted commit 投影（{len(commits)} 章）"
        + (f"，约 {total_words} 字" if total_words > 0 else ""),
        f"- 续写接手：**第 {current_chapter + 1} 章**起"
        if current_chapter > 0
        else "- 续写接手：待首章 commit",
        "",
        "## 当前剧情进度",
        "",
    ]

    if commits:
        recent = commits[-3:]
        for chapter, payload in recent:
            snippet = _read_summary_snippet(project_root, chapter) or extraction_text(payload, "summary_text")
            snippet = snippet.splitlines()[0].strip() if snippet else "（无摘要）"
            lines.append(f"- 第 {chapter} 章：{snippet}")
    else:
        lines.append(f"- 《{title}》尚未有 accepted commit，追踪文件为占位投影。")

    lines.extend(
        [
            "",
            "## 当前状态",
            "",
            f"- **活跃伏笔**：{_count_pending_foreshadowing(state)} 条（见 `追踪/伏笔.md`）",
            "- **角色状态**：见 `追踪/角色状态.md`",
            f"- **下一章细纲**：{'待撰写' if current_chapter >= 0 else '待确认'} `大纲/细纲_第{current_chapter + 1}章.md`",
            "- **注意事项**：",
            "  - `追踪/` 为 commit 投影视图；手改后请运行 `doctor_merge.py` 检查 tracking_drift。",
            "  - 真源：`.story-system/commits/` accepted CHAPTER_COMMIT + `.webnovel/state.json`。",
        ]
    )
    return "\n".join(lines) + "\n"


def render_recent_chapter_notes(
    project_root: Path,
    *,
    current_chapter: int,
    commits: list[tuple[int, dict[str, Any]]],
    window: int = 5,
) -> str:
    if current_chapter <= 0:
        return ""

    start = max(1, current_chapter - window + 1)
    lines = [f"## 近{window}章详记（第 {start}-{current_chapter} 章）", ""]
    commit_map = {chapter: payload for chapter, payload in commits}
    for chapter in range(start, current_chapter + 1):
        snippet = _read_summary_snippet(project_root, chapter)
        if not snippet and chapter in commit_map:
            snippet = extraction_text(commit_map[chapter], "summary_text")
        snippet = (snippet or "（无摘要）").splitlines()[0].strip()
        lines.append(f"第 {chapter} 章：{snippet}")
    return "\n".join(lines) + "\n"


def sync_tracking_payload(
    project_root: Path,
    *,
    chapter: int | None = None,
) -> dict[str, Any]:
    project_root = project_root.expanduser().resolve()
    state = read_json(project_root / ".webnovel" / "state.json")
    commits = list_accepted_commits(project_root, up_to_chapter=chapter)
    current_chapter = int((state.get("progress") or {}).get("current_chapter") or 0)
    if chapter is not None:
        current_chapter = max(current_chapter, chapter)
    elif commits:
        current_chapter = max(current_chapter, commits[-1][0])

    context_md = render_context_md(state, commits, project_root)
    recent_notes = render_recent_chapter_notes(project_root, current_chapter=current_chapter, commits=commits)
    if recent_notes:
        context_md = context_md.rstrip() + "\n\n" + recent_notes

    files = {
        "追踪/上下文.md": context_md,
        "追踪/角色状态.md": render_character_states_md(
            state,
            project_root,
            current_chapter=current_chapter,
            commits=commits,
        ),
        "追踪/伏笔.md": render_foreshadowing_md(state, commits),
        "追踪/时间线.md": render_timeline_md(commits, project_root),
    }
    return {
        "ok": True,
        "project_root": str(project_root),
        "chapter": chapter,
        "current_chapter": current_chapter,
        "commit_count": len(commits),
        "files": files,
    }


def write_tracking_files(project_root: Path, files: dict[str, str], *, dry_run: bool = False) -> list[str]:
    written: list[str] = []
    for rel_path, content in files.items():
        target = project_root / rel_path
        if dry_run:
            written.append(str(target))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(str(target))
    return written


def detect_tracking_drift(
    project_root: Path,
    *,
    chapter: int | None = None,
) -> list[dict[str, Any]]:
    payload = sync_tracking_payload(project_root, chapter=chapter)
    drifts: list[dict[str, Any]] = []
    for rel_path, expected in (payload.get("files") or {}).items():
        target = project_root / rel_path
        if not target.is_file():
            continue
        actual = strip_projection_banner(target.read_text(encoding="utf-8"))
        projected = strip_projection_banner(expected)
        if actual.strip() != projected.strip():
            drifts.append(
                {
                    "path": rel_path,
                    "severity": "warning",
                    "message": "追踪文件与 commit 投影不一致（tracking_drift）",
                    "repair": f"运行 sync_tracking.py --project-root \"{project_root}\""
                    + (f" --chapter {chapter}" if chapter is not None else ""),
                }
            )
    return drifts
