#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 oh 长篇 `追踪/*.md` 为 bootstrap 结构化数据（Phase 5）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_CHAPTER_NUM = re.compile(r"第\s*(\d+)\s*章")
_CHAPTER_RANGE = re.compile(r"第\s*(\d+)\s*[-~到]\s*(\d+)\s*章")
_IMPORTANCE_TO_TIER = {"高": "核心", "中": "支线", "低": "装饰"}


@dataclass
class CharacterState:
    name: str
    identity: str = ""
    ability: str = ""
    public_image: str = ""
    foreshadowing_note: str = ""
    relationships: list[str] = field(default_factory=list)
    change_records: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class ForeshadowingItem:
    foreshadow_id: str
    content: str
    planted_chapter: int | None = None
    target_chapter: int | None = None
    status: str = "未回收"
    tier: str = "支线"


@dataclass
class TimelineItem:
    chapter: int
    text: str


@dataclass
class TrackingSnapshot:
    current_chapter: int = 0
    total_words_hint: int = 0
    characters: dict[str, CharacterState] = field(default_factory=dict)
    foreshadowing_pending: list[ForeshadowingItem] = field(default_factory=list)
    foreshadowing_resolved: list[tuple[int, str]] = field(default_factory=list)
    timeline: list[TimelineItem] = field(default_factory=list)


def _read(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _parse_chapter_ref(raw: str) -> int | None:
    text = str(raw or "").strip()
    if not text or text in {"[待补充]", "-", "—"}:
        return None
    match = _CHAPTER_NUM.search(text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _parse_change_record(line: str) -> tuple[int, str] | None:
    text = line.strip().lstrip("-").strip()
    if not text:
        return None
    range_match = _CHAPTER_RANGE.match(text)
    if range_match:
        chapter = int(range_match.group(1))
        return chapter, text.split("：", 1)[-1].strip() if "：" in text else text
    match = _CHAPTER_NUM.search(text)
    if not match:
        return None
    chapter = int(match.group(1))
    detail = text.split("：", 1)[-1].strip() if "：" in text else text
    return chapter, detail


def parse_character_states(text: str) -> dict[str, CharacterState]:
    characters: dict[str, CharacterState] = {}
    current: CharacterState | None = None
    in_relationships = False
    in_changes = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            name = line[3:].strip()
            current = CharacterState(name=name)
            characters[name] = current
            in_relationships = False
            in_changes = False
            continue
        if current is None:
            continue

        if line.startswith("- **当前身份**："):
            current.identity = line.split("：", 1)[-1].strip()
        elif line.startswith("- **当前能力**："):
            current.ability = line.split("：", 1)[-1].strip()
        elif line.startswith("- **公众形象**："):
            current.public_image = line.split("：", 1)[-1].strip()
        elif line.startswith("- **待回收伏笔**："):
            current.foreshadowing_note = line.split("：", 1)[-1].strip()
        elif line.startswith("- **关键关系**："):
            in_relationships = True
            in_changes = False
        elif line.startswith("- **状态变更记录**"):
            in_relationships = False
            in_changes = True
        elif in_relationships and line.startswith("- "):
            current.relationships.append(line[2:].strip())
        elif in_changes and line.startswith("- "):
            record = _parse_change_record(line[2:])
            if record:
                current.change_records.append(record)

    return characters


def parse_foreshadowing(text: str) -> tuple[list[ForeshadowingItem], list[tuple[int, str]]]:
    pending: list[ForeshadowingItem] = []
    resolved: list[tuple[int, str]] = []
    section = "pending"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if "已回收" in line and line.startswith("##"):
            section = "resolved"
            continue
        if not line.startswith("|") or line.startswith("|----") or "伏笔内容" in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 6:
            continue
        if section == "resolved" and cells[0].startswith("第"):
            chapter = _parse_chapter_ref(cells[0]) or 0
            content = cells[1] if len(cells) > 1 else ""
            if chapter and content:
                resolved.append((chapter, content))
            continue

        foreshadow_id, content, planted_raw, target_raw, status, importance = cells[:6]
        if foreshadow_id in {"ID", "-"} or not content or content == "暂无待回收伏笔":
            continue
        status_norm = "已回收" if status == "已回收" else "未回收"
        item = ForeshadowingItem(
            foreshadow_id=foreshadow_id,
            content=content,
            planted_chapter=_parse_chapter_ref(planted_raw),
            target_chapter=_parse_chapter_ref(target_raw),
            status=status_norm,
            tier=_IMPORTANCE_TO_TIER.get(importance, "支线"),
        )
        if status_norm == "已回收":
            resolved.append((item.planted_chapter or 0, content))
        else:
            pending.append(item)
    return pending, resolved


def parse_timeline(text: str) -> list[TimelineItem]:
    items: list[TimelineItem] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|") or line.startswith("|----") or "故事时间" in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        chapter = _parse_chapter_ref(cells[0])
        if chapter is None:
            continue
        event = cells[1] if len(cells) > 1 else ""
        if event and event != "暂无时间线投影。请先完成 chapter-commit 或 import/bootstrap。":
            items.append(TimelineItem(chapter=chapter, text=event))
    return items


def parse_context_progress(text: str) -> tuple[int, int]:
    current_chapter = 0
    total_words = 0
    for line in text.splitlines():
        if "最后完成章节" in line:
            current_chapter = _parse_chapter_ref(line) or 0
        if "共" in line and "字" in line:
            match = re.search(r"共\s*([\d,，]+)\s*字", line)
            if match:
                total_words = int(match.group(1).replace(",", "").replace("，", ""))
    return current_chapter, total_words


def load_tracking_snapshot(book_root: Path) -> TrackingSnapshot:
    tracking = book_root / "追踪"
    context_text = _read(tracking / "上下文.md")
    current_chapter, total_words = parse_context_progress(context_text)
    characters = parse_character_states(_read(tracking / "角色状态.md"))
    pending, resolved = parse_foreshadowing(_read(tracking / "伏笔.md"))
    timeline = parse_timeline(_read(tracking / "时间线.md"))
    return TrackingSnapshot(
        current_chapter=current_chapter,
        total_words_hint=total_words,
        characters=characters,
        foreshadowing_pending=pending,
        foreshadowing_resolved=resolved,
        timeline=timeline,
    )


def snapshot_to_state_sections(snapshot: TrackingSnapshot, protagonist: str) -> dict[str, Any]:
    entity_state: dict[str, Any] = {}
    relationships: dict[str, Any] = {}

    for name, char in snapshot.characters.items():
        bucket: dict[str, Any] = {
            "canonical_name": name,
            "identity": char.identity,
            "ability": char.ability,
            "public_image": char.public_image,
            "foreshadowing": char.foreshadowing_note,
        }
        entity_state[name] = bucket
        if char.relationships:
            rel_bucket: dict[str, str] = {}
            for rel_line in char.relationships:
                if "与" in rel_line and "：" in rel_line:
                    other_part = rel_line.split("与", 1)[-1]
                    other, _, desc = other_part.partition("：")
                    rel_bucket[other.strip()] = desc.strip() or rel_line
                else:
                    rel_bucket[rel_line] = rel_line
            relationships[name] = rel_bucket

    foreshadowing: list[dict[str, Any]] = []
    for item in snapshot.foreshadowing_pending:
        foreshadowing.append(
            {
                "content": item.content,
                "status": item.status,
                "planted_chapter": item.planted_chapter or 1,
                "target_chapter": item.target_chapter,
                "tier": item.tier,
                "foreshadow_id": item.foreshadow_id,
            }
        )

    return {
        "entity_state": entity_state,
        "relationships": relationships,
        "plot_threads": {"active_threads": [], "foreshadowing": foreshadowing},
        "protagonist_state": {"name": protagonist or next(iter(snapshot.characters), "")},
    }
