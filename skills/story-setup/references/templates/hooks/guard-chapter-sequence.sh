#!/bin/bash
# guard-chapter-sequence.sh — PreToolUse(Write|Edit|MultiEdit) 章节顺序守卫
# 首建第 N 章正文（N>1）前，上一章须有 accepted 章节归档。
# 正文已存在（续写/改稿/去AI味）一律放行；解析不确定 exit 0。
set -euo pipefail

source "$(dirname "$0")/lib/common.sh"
export LC_ALL=C

HOOK_INPUT="${CLAUDE_TOOL_INPUT:-}"
if [ -z "$HOOK_INPUT" ] && [ ! -t 0 ]; then
  HOOK_INPUT="$(cat)"
fi
export HOOK_INPUT

extract_target_path() {
  local PYBIN=""
  for c in python3 python py; do
    if "$c" -c "" >/dev/null 2>&1; then PYBIN="$c"; break; fi
  done
  [ -z "$PYBIN" ] && return 1
  "$PYBIN" - <<'PY'
import json, os, sys

raw = os.environ.get("HOOK_INPUT", "")
if not raw:
    sys.exit(1)
try:
    obj = json.loads(raw)
except Exception:
    sys.exit(1)

def dig(value):
    if isinstance(value, dict):
        for k in ("file_path", "path", "filePath"):
            v = value.get(k)
            if isinstance(v, str) and v:
                return v
        for k in ("tool_input", "input", "parameters", "args"):
            found = dig(value.get(k))
            if found:
                return found
    return ""

p = dig(obj)
if not p:
    sys.exit(1)
sys.stdout.buffer.write(p.encode("utf-8"))
PY
}

archive_accepted() {
  local book_dir="$1"
  local prev_num="$2"
  local padded
  padded="$(printf '%03d' "$prev_num")"
  local archive="$book_dir/追踪/chapters/chapter_${padded}.archive.json"
  [ -f "$archive" ] || return 1
  local PYBIN=""
  for c in python3 python py; do
    if "$c" -c "" >/dev/null 2>&1; then PYBIN="$c"; break; fi
  done
  [ -z "$PYBIN" ] && return 1
  ARCHIVE_PATH="$archive" "$PYBIN" - <<'PY'
import json, os, sys
path = os.environ.get("ARCHIVE_PATH", "")
try:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    sys.exit(1)
status = (data.get("meta") or {}).get("status")
sys.exit(0 if status == "accepted" else 1)
PY
}

TARGET="$(extract_target_path 2>/dev/null || true)"
[ -z "$TARGET" ] && exit 0

ROOT=$(project_root)
case "$TARGET" in
  /*) ABS="$TARGET" ;;
  *)  ABS="$ROOT/$TARGET" ;;
esac

BASE="$(basename "$ABS")"
PARENT="$(basename "$(dirname "$ABS")")"

[ "$PARENT" = "正文" ] || exit 0
case "$BASE" in
  第*章*.md) ;;
  *) exit 0 ;;
esac

# 已存在则放行
[ -f "$ABS" ] && exit 0

NUM="$(printf '%s' "$BASE" | sed -n 's/^第0*\([0-9][0-9]*\)章.*/\1/p')"
[ -z "$NUM" ] && exit 0

# 第 1 章无前置归档要求
[ "$NUM" -le 1 ] && exit 0

BOOK_DIR="$(dirname "$(dirname "$ABS")")"
# story-import 迁移放行
[ -d "$ROOT/拆文库/$(basename "$BOOK_DIR")" ] && exit 0

PREV=$((NUM - 1))
if ! archive_accepted "$BOOK_DIR" "$PREV"; then
  padded_prev="$(printf '%03d' "$PREV")"
  printf '%s\n' "⛔ 写正文被拦截：第 ${NUM} 章需要先完成第 ${PREV} 章章节归档。" >&2
  printf '%s\n' "   要求：${BOOK_DIR#$ROOT/}/追踪/chapters/chapter_${padded_prev}.archive.json 存在且 meta.status=accepted。" >&2
  printf '%s\n' "   按 story-long-write 写后步骤 6.5 完成 chapter-archiver + validate-chapter-archive.js --accept。" >&2
  printf '%s\n' "   旧项目可批量补归档，或从下一章起启用；见 chapter-archive-contract.md。" >&2
  exit 2
fi

exit 0
