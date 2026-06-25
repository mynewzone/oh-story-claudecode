#!/bin/bash
# detect-story-gaps.sh — 检测写作项目中的 5 项缺口
# 设计原则：无缺口时完全静默，不输出任何内容，避免污染 context
set -euo pipefail

# 加载公共函数库（project_root + discover_all_books）
source "$(dirname "$0")/lib/common.sh"

# 后续 awk 解析中文伏笔表 + find/grep 中文路径。Windows 中文系统若导出 GBK 区域设置，
# gawk 会把 UTF-8 状态值按 GBK 多字节解码失败，trim 和 == 比较全乱、每行误报。强制 C
# 区域走字节匹配（UTF-8 字面量 vs UTF-8 内容字节相等）才稳定（issue #164 同类）。本 hook
# 无内嵌 python，可直接在顶部 export。
export LC_ALL=C

ROOT=$(project_root)
OUTPUT=""
HAS_WARNINGS=false

# 1. 新项目检测：没有书名目录（同时支持长篇和短篇项目）
# bash 3.2 兼容：不用关联数组，由 discover_all_books 内部按顺序去重。
declare -a BOOK_DIRS=()
while IFS= read -r dir; do
  [ -n "$dir" ] && BOOK_DIRS+=("$dir")
done < <(discover_all_books)

if [ "${#BOOK_DIRS[@]}" -eq 0 ]; then
  # 完全新项目，没有任何目录结构 — 静默退出
  exit 0
fi

for BOOK_DIR in "${BOOK_DIRS[@]}"; do
  BOOK_NAME=$(basename "$BOOK_DIR")
  BOOK_OUTPUT=""

  # 2. 正文多但设定少
  CHAPTER_COUNT=0
  SETTING_COUNT=0
  if [ -d "$BOOK_DIR/正文" ]; then
    CHAPTER_COUNT=$(find "$BOOK_DIR/正文" -name "*.md" 2>/dev/null | wc -l | tr -d ' ')
  elif [ -f "$BOOK_DIR/正文.md" ]; then
    CHAPTER_COUNT=1
  fi
  if [ -d "$BOOK_DIR/设定" ]; then
    SETTING_COUNT=$(find "$BOOK_DIR/设定" -name "*.md" 2>/dev/null | wc -l | tr -d ' ')
  fi
  if [ "$CHAPTER_COUNT" -gt 10 ] && [ "$SETTING_COUNT" -lt 3 ]; then
    BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：正文 ${CHAPTER_COUNT} 章，但设定文件只有 ${SETTING_COUNT} 个，建议补充设定。\n"
  fi

  # 4. 过期或异常伏笔线索
  if [ -f "$BOOK_DIR/追踪/伏笔.md" ]; then
    # 仅检查表格数据行中的状态列。正常开放状态（未埋/已埋）不报警，
    # 避免长篇项目每次 SessionStart 都触发全量伏笔审计。
    # 行为回归脚本：scripts/check-hook-regex-sync.sh（区域设置健壮性由 export LC_ALL=C 保证）
    ABNORMAL_FORESHADOW=$(awk -F'|' '
      # 含全角空格 U+3000：LC_ALL=C 下 [[:space:]] 只认 ASCII 空白，单元格用全角空格补白时
      # 会留在 status 里被误判为异常；用交替补上全角空格（不能进字符组，否则触发跨区域 bug）。
      function trim(s) { gsub(/^([[:space:]]|　)+|([[:space:]]|　)+$/, "", s); return s }
      /^\|/ && $0 !~ /^\|[-[:space:]|]+$/ {
        status=trim($6)
        if (status == "" || status == "状态" || status ~ /^状态\{/) next
        if (status == "已过期" || (status != "未埋" && status != "已埋" && status != "已回收")) print
      }
    ' "$BOOK_DIR/追踪/伏笔.md" 2>/dev/null || true)
    if [ -n "$ABNORMAL_FORESHADOW" ]; then
      BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：伏笔.md 中检测到过期或异常的伏笔条目，建议跑 /story-review lean 或做一次伏笔审计。\n"
    fi
  fi

  # 5. 大纲缺失（按项目类型区分判定）
  if [ -d "$BOOK_DIR/正文" ] || [ -f "$BOOK_DIR/正文.md" ]; then
    # 长篇判定：有 追踪/ 视为长篇，要求 大纲/ 目录
    if [ -d "$BOOK_DIR/追踪" ] && [ ! -d "$BOOK_DIR/大纲" ]; then
      BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：已有 正文/ 但缺少 大纲/，建议先搭大纲。\n"
    # 短篇判定：无 追踪/ 视为短篇，要求 小节大纲.md 单文件
    elif [ ! -d "$BOOK_DIR/追踪" ] && [ ! -f "$BOOK_DIR/小节大纲.md" ]; then
      BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：已有正文但缺少 小节大纲.md，建议先搭大纲。\n"
    fi
  fi

  # 6. 章节归档缺口（长篇：有 追踪/ + 正文/）
  if [ -d "$BOOK_DIR/追踪" ] && [ -d "$BOOK_DIR/正文" ]; then
    ARCHIVE_GAP=""
    PYBIN=""
    for c in python3 python py; do
      if "$c" -c "" >/dev/null 2>&1; then PYBIN="$c"; break; fi
    done
    if [ -n "$PYBIN" ]; then
      ARCHIVE_GAP=$(BOOK_DIR="$BOOK_DIR" "$PYBIN" - <<'PY' 2>/dev/null || true
import json, os, re
from pathlib import Path

book = Path(os.environ["BOOK_DIR"])
prose_dir = book / "正文"
arch_dir = book / "追踪" / "chapters"
nums = []
for p in prose_dir.glob("第*章*.md"):
    m = re.match(r"第0*(\d+)章", p.name)
    if m:
        nums.append(int(m.group(1)))
if not nums:
    raise SystemExit(0)
max_ch = max(nums)
missing = []
not_accepted = []
for n in range(1, max_ch + 1):
    ap = arch_dir / f"chapter_{n:03d}.archive.json"
    if not ap.exists():
        missing.append(n)
        continue
    try:
        data = json.loads(ap.read_text(encoding="utf-8"))
    except Exception:
        not_accepted.append(n)
        continue
    if (data.get("meta") or {}).get("status") != "accepted":
        not_accepted.append(n)
lines = []
if missing:
    tail = "..." if len(missing) > 5 else ""
    lines.append("missing:" + ",".join(str(x) for x in missing[:5]) + tail)
if not_accepted:
    tail = "..." if len(not_accepted) > 5 else ""
    lines.append("not_accepted:" + ",".join(str(x) for x in not_accepted[:5]) + tail)
print("\n".join(lines))
PY
)
    fi
    if [ -n "$ARCHIVE_GAP" ]; then
      if printf '%s' "$ARCHIVE_GAP" | grep -q '^missing:'; then
        BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：正文已有第 $(find "$BOOK_DIR/正文" -name '第*章*.md' 2>/dev/null | wc -l | tr -d ' ') 章，但章节归档缺失（$(printf '%s' "$ARCHIVE_GAP" | tr '\n' ' ')）。运行写后步骤 6.5 或 /story-doctor。\n"
      fi
      if printf '%s' "$ARCHIVE_GAP" | grep -q '^not_accepted:'; then
        BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：存在未 accepted 的章节归档（$(printf '%s' "$ARCHIVE_GAP" | tr '\n' ' ')）。需 validate-chapter-archive.js --accept 或回修。\n"
      fi
    fi

    # 角色状态滞后（最后变更章号落后正文 ≥3 章）
    if [ -f "$BOOK_DIR/追踪/角色状态.md" ]; then
      LAST_STATE_CH=$(grep -oE '第[0-9]+章' "$BOOK_DIR/追踪/角色状态.md" 2>/dev/null | sed 's/第//;s/章//' | sort -n | tail -1 || true)
      MAX_PROSE_CH=$(find "$BOOK_DIR/正文" -name '第*章*.md' 2>/dev/null | sed -n 's/.*第0*\([0-9][0-9]*\)章.*/\1/p' | sort -n | tail -1 || true)
      if [ -n "$LAST_STATE_CH" ] && [ -n "$MAX_PROSE_CH" ]; then
        if [ "$((MAX_PROSE_CH - LAST_STATE_CH))" -ge 3 ]; then
          BOOK_OUTPUT+="[WARN] ${BOOK_NAME}：角色状态最后更新约第 ${LAST_STATE_CH} 章，正文已到第 ${MAX_PROSE_CH} 章，追踪可能滞后。\n"
        fi
      fi
    fi
  fi

  # 仅在有问题时输出该书目的信息
  if [ -n "$BOOK_OUTPUT" ]; then
    OUTPUT+="检查：$BOOK_NAME\n$BOOK_OUTPUT"
    HAS_WARNINGS=true
  fi
done

# 3. 全局拆文未完成检测（项目级，非书目级）
GLOBAL_PROGRESS_OUTPUT=""
if [ -d "$ROOT/拆文库" ]; then
  while IFS= read -r -d '' progress_file; do
    GLOBAL_PROGRESS_OUTPUT+="[WARN] 拆文未完成：${progress_file#$ROOT/}，运行 /story-long-analyze 继续。\n"
  done < <(find "$ROOT/拆文库" -name "_progress.md" -print0 2>/dev/null || true)
fi
if [ -n "$GLOBAL_PROGRESS_OUTPUT" ]; then
  OUTPUT+="$GLOBAL_PROGRESS_OUTPUT"
  HAS_WARNINGS=true
fi

# 仅在有警告时输出
if [ "$HAS_WARNINGS" = true ]; then
  printf '%b' "=== 写作缺口检测 ===\n$OUTPUT\n"
fi
