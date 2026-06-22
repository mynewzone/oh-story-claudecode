#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 oh 长篇 `大纲/细纲_第N章.md` 章节蓝图。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

try:
    from chapter_outline_loader import parse_chapter_execution_directive, parse_chapter_plot_structure
except ImportError:  # pragma: no cover
    from scripts.chapter_outline_loader import (  # type: ignore
        parse_chapter_execution_directive,
        parse_chapter_plot_structure,
    )


_SECTION_ALIASES = {
    "内容概括": "summary",
    "内容概括（五段式）": "summary",
    "情节安排": "plot_lines",
    "情节安排（多线）": "plot_lines",
    "人物关系和出场顺序": "characters",
    "情节细化": "detail",
    "结尾设定和钩子": "ending",
}

_SUMMARY_LABELS = {
    "起因": "cause",
    "发展": "development",
    "转折": "turn",
    "高潮": "climax",
    "结尾": "ending",
}

_PLOT_LINE_LABELS = {
    "主线推进": "main_line",
    "辅线推进": "sub_line",
    "事件线": "event_line",
    "事件线 / 任务线": "event_line",
    "任务线": "event_line",
    "感情线": "emotion_line",
    "感情线 / 关系线": "emotion_line",
    "关系线": "emotion_line",
    "逻辑线": "logic_line",
}

_CHARACTER_LABELS = {
    "出场顺序": "appearance_order",
    "人物关系变化": "relationship_changes",
    "视角/信息差": "information_gap",
    "视角": "information_gap",
    "信息差": "information_gap",
}

_DETAIL_LABELS = {
    "情节点序列": "beat_sequence",
    "代价兑现 / 收益兑现": "cost_payoff",
    "代价兑现": "cost_payoff",
    "收益兑现": "cost_payoff",
}

_ENDING_LABELS = {
    "结尾设定": "ending_setup",
    "章尾钩子": "chapter_end_hook",
}

_LEGACY_LABELS = {
    "核心事件": "core_events",
    "字数目标": "word_target",
    "目标情绪": "target_emotion",
    "章首钩子": "chapter_open_hook",
    "爽点": "highlight",
    "章尾钩子": "chapter_end_hook",
    "出场角色": "appearance_order",
}


def _clean_line(line: str) -> str:
    text = str(line or "").strip()
    text = re.sub(r"^[\-\*•]+\s*", "", text)
    text = re.sub(r"^\d+[\.、]\s*", "", text)
    return text.strip()


def _heading_level(line: str) -> int:
    match = re.match(r"^(#{1,6})\s+", line.strip())
    return len(match.group(1)) if match else 0


def _heading_title(line: str) -> str:
    return re.sub(r"^#{1,6}\s+", "", line.strip())


def _match_label(line: str, labels: dict[str, str]) -> tuple[str, str] | None:
    cleaned = _clean_line(line)
    for label, field in labels.items():
        match = re.match(rf"^{re.escape(label)}\s*[：:]\s*(.*)$", cleaned)
        if match:
            return field, match.group(1).strip()
    return None


def _split_list_value(value: str) -> list[str]:
    text = value.strip()
    if not text or text in {"无", "无显性", "[待补充]"}:
        return []
    parts = re.split(r"[、,，；;|/]+", text)
    return [part.strip() for part in parts if part.strip()]


def _collect_bullets(lines: list[str]) -> list[str]:
    items: list[str] = []
    for line in lines:
        cleaned = _clean_line(line)
        if cleaned:
            items.append(cleaned)
    return items


def _find_blueprint_path(outline_dir: Path, chapter: int) -> Path | None:
    if not outline_dir.is_dir():
        return None
    candidates = [
        outline_dir / f"细纲_第{chapter}章.md",
        outline_dir / f"细纲_第{chapter:03d}章.md",
        outline_dir / f"细纲_第{chapter:02d}章.md",
    ]
    for path in candidates:
        if path.is_file():
            return path
    for path in sorted(outline_dir.glob("细纲_第*章*.md")):
        match = re.search(r"细纲_第0*(\d+)章", path.name)
        if match and int(match.group(1)) == chapter:
            return path
    return None


def parse_oh_blueprint(text: str) -> dict[str, Any]:
    """解析 oh 章节蓝图 Markdown，兼容旧版细纲与新版章节蓝图。"""
    raw = str(text or "")
    if not raw.strip():
        return {}

    parsed: dict[str, Any] = {
        "summary": {},
        "plot_lines": {},
        "characters": {},
        "detail": {},
        "ending": {},
        "legacy": {},
        "unknown_sections": {},
        "chapter_title": "",
        "source_format": "oh_blueprint",
    }

    lines = raw.splitlines()
    current_section = "legacy"
    current_field = ""
    section_buffer: list[str] = []
    legacy_buffer: list[str] = []

    def flush_legacy_buffer(field: str) -> None:
        if not legacy_buffer:
            return
        if field == "core_events":
            parsed["legacy"]["core_events"] = _collect_bullets(legacy_buffer)
        else:
            parsed["legacy"][field] = " ".join(_collect_bullets(legacy_buffer)).strip()
        legacy_buffer.clear()

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if current_field == "core_events":
                flush_legacy_buffer("core_events")
            current_field = ""
            continue

        level = _heading_level(stripped)
        if level >= 3:
            title = _heading_title(stripped)
            chapter_match = re.match(r"第\s*0*(\d+)\s*章[：:]\s*(.+)", title)
            if chapter_match:
                parsed["chapter_title"] = chapter_match.group(2).strip()
            section_key = _SECTION_ALIASES.get(title)
            if section_key:
                if current_field == "core_events":
                    flush_legacy_buffer("core_events")
                current_section = section_key
                current_field = ""
                section_buffer = []
                continue
            if title.startswith("第") and "章" in title:
                current_section = "legacy"
                current_field = ""
                continue
            parsed.setdefault("unknown_sections", {})[title] = ""
            current_section = "unknown"
            current_field = title
            continue

        if level == 2 and stripped.startswith("##"):
            title = _heading_title(stripped)
            if title.startswith("细纲"):
                current_section = "legacy"
                current_field = ""
            continue

        if level == 1 and stripped.startswith("#"):
            title = _heading_title(stripped)
            if title.startswith("细纲"):
                current_section = "legacy"
                current_field = ""
            continue

        label_maps = {
            "summary": _SUMMARY_LABELS,
            "plot_lines": _PLOT_LINE_LABELS,
            "characters": _CHARACTER_LABELS,
            "detail": _DETAIL_LABELS,
            "ending": _ENDING_LABELS,
            "legacy": _LEGACY_LABELS,
        }.get(current_section, _LEGACY_LABELS)

        matched = _match_label(stripped, label_maps)
        if matched:
            field, value = matched
            if current_field == "core_events":
                flush_legacy_buffer("core_events")
            current_field = field
            if current_section == "legacy" and field == "core_events":
                if value:
                    legacy_buffer.append(value)
                continue
            if current_section == "unknown":
                unknown = parsed.setdefault("unknown_sections", {})
                key = current_field or field
                unknown[key] = value
                continue
            target = parsed[current_section] if current_section != "legacy" else parsed["legacy"]
            if field in {"appearance_order", "core_events"}:
                target[field] = _split_list_value(value) if value else []
            elif field == "beat_sequence":
                target[field] = [value] if value else []
            else:
                target[field] = value
            continue

        if current_field:
            if current_section == "legacy" and current_field == "core_events":
                legacy_buffer.append(stripped)
                continue
            if current_section == "unknown":
                unknown = parsed.setdefault("unknown_sections", {})
                key = current_field
                prev = str(unknown.get(key) or "").strip()
                cleaned = _clean_line(stripped)
                unknown[key] = f"{prev}\n{cleaned}".strip() if prev else cleaned
                continue
            target = parsed[current_section] if current_section != "legacy" else parsed["legacy"]
            if current_field in {"appearance_order", "core_events", "beat_sequence"}:
                target.setdefault(current_field, [])
                cleaned = _clean_line(stripped)
                if cleaned:
                    target[current_field].append(cleaned)
            elif current_field in target and isinstance(target[current_field], str):
                target[current_field] = f"{target[current_field]} {_clean_line(stripped)}".strip()
            else:
                target[current_field] = _clean_line(stripped)

    if current_field == "core_events":
        flush_legacy_buffer("core_events")

    return parsed


def build_chapter_directive(blueprint: dict[str, Any], outline_text: str) -> dict[str, Any]:
    """将解析结果与 chapter_outline_loader 输出合并为 chapter_directive。"""
    directive = dict(parse_chapter_execution_directive(outline_text) or {})
    plot = parse_chapter_plot_structure(outline_text) or {}

    summary = blueprint.get("summary") or {}
    plot_lines = blueprint.get("plot_lines") or {}
    characters = blueprint.get("characters") or {}
    detail = blueprint.get("detail") or {}
    ending = blueprint.get("ending") or {}
    legacy = blueprint.get("legacy") or {}

    must_cover: list[str] = list(directive.get("must_cover_nodes") or plot.get("mandatory_nodes") or [])
    for key in ("cause", "development", "turn", "climax", "ending"):
        value = str(summary.get(key) or "").strip()
        if value and value not in must_cover:
            must_cover.append(value)
    for event in legacy.get("core_events") or []:
        if event not in must_cover:
            must_cover.append(event)
    if must_cover:
        directive["must_cover_nodes"] = must_cover

    forbidden = list(directive.get("forbidden_zones") or plot.get("prohibitions") or [])
    if forbidden:
        directive["forbidden_zones"] = forbidden

    if plot_lines.get("logic_line"):
        directive["logic_line"] = plot_lines["logic_line"]
    if plot_lines.get("main_line"):
        directive["main_line"] = plot_lines["main_line"]
    if plot_lines.get("sub_line"):
        directive["sub_line"] = plot_lines["sub_line"]
    if plot_lines.get("event_line"):
        directive["event_line"] = plot_lines["event_line"]
    if plot_lines.get("emotion_line"):
        directive["emotion_line"] = plot_lines["emotion_line"]

    appearance = characters.get("appearance_order") or legacy.get("appearance_order") or []
    if appearance:
        directive["appearance_order"] = appearance
        directive.setdefault("key_entities", [])
        for name in appearance:
            if name not in directive["key_entities"]:
                directive["key_entities"].append(name)

    if characters.get("relationship_changes"):
        directive["relationship_changes"] = characters["relationship_changes"]
    if characters.get("information_gap"):
        directive["information_gap"] = characters["information_gap"]

    if legacy.get("target_emotion"):
        directive["target_emotion"] = legacy["target_emotion"]
    if legacy.get("highlight"):
        directive["highlight"] = legacy["highlight"]
    if legacy.get("chapter_open_hook"):
        directive["chapter_open_hook"] = legacy["chapter_open_hook"]

    word_target = legacy.get("word_target") or ""
    match = re.search(r"(\d+)", str(word_target))
    if match:
        directive["word_target"] = int(match.group(1))

    end_hook = ending.get("chapter_end_hook") or legacy.get("chapter_end_hook") or ""
    if end_hook:
        directive["chapter_end_open_question"] = end_hook
    if ending.get("ending_setup"):
        directive["ending_setup"] = ending["ending_setup"]

    if detail.get("beat_sequence"):
        directive["beat_sequence"] = detail["beat_sequence"]
    if detail.get("cost_payoff"):
        directive["cost_payoff"] = detail["cost_payoff"]

    goal_parts = [
        str(legacy.get("highlight") or "").strip(),
        str(plot_lines.get("main_line") or "").strip(),
        str(summary.get("climax") or "").strip(),
    ]
    goal = "；".join(part for part in goal_parts if part)
    if goal:
        directive["goal"] = goal
    elif blueprint.get("chapter_title"):
        directive["goal"] = blueprint["chapter_title"]

    directive["source"] = "blueprint_to_contract"
    directive["oh_blueprint"] = {
        "chapter_title": blueprint.get("chapter_title", ""),
        "summary": summary,
        "plot_lines": plot_lines,
        "characters": characters,
        "detail": detail,
        "ending": ending,
        "legacy": legacy,
        "unknown_sections": blueprint.get("unknown_sections") or {},
    }
    return directive


def load_oh_blueprint(project_root: Path, chapter: int) -> tuple[Path | None, str, dict[str, Any]]:
    outline_dir = project_root / "大纲"
    path = _find_blueprint_path(outline_dir, chapter)
    if path is None:
        return None, "", {}
    text = path.read_text(encoding="utf-8")
    blueprint = parse_oh_blueprint(text)
    return path, text, blueprint
