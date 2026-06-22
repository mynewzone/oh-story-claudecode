#!/usr/bin/env bash
# deploy-consistency-engine.sh — 将 oh 仓库 scripts/consistency/ vendoring 到写书项目
#
# 用法：
#   bash scripts/deploy-consistency-engine.sh --project-root /path/to/writing-project
#   bash scripts/deploy-consistency-engine.sh --project-root . --force
#
# 由 /story-setup（consistency_mode=on）或 CI 调用；也可手动执行。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OH_REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
SOURCE=""
PROJECT_ROOT=""
FORCE=false

usage() {
  cat <<'EOF'
Usage: deploy-consistency-engine.sh --project-root <dir> [--oh-repo <dir>] [--force]

  --project-root   写书项目根目录（将创建/更新 scripts/consistency/）
  --oh-repo        oh-story-claudecode 仓库根（默认：本脚本的上级目录）
  --force          覆盖已有 scripts/consistency/（版本升级时使用）
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --project-root)
      PROJECT_ROOT="${2:-}"
      shift 2
      ;;
    --oh-repo)
      OH_REPO="${2:-}"
      shift 2
      ;;
    --force)
      FORCE=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "未知参数: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ -z "$PROJECT_ROOT" ]; then
  echo "错误：必须指定 --project-root" >&2
  usage >&2
  exit 1
fi

PROJECT_ROOT="$(cd "$PROJECT_ROOT" && pwd -P)"
SOURCE="$OH_REPO/scripts/consistency"
TARGET="$PROJECT_ROOT/scripts/consistency"

if [ ! -f "$SOURCE/webnovel.py" ]; then
  echo "错误：源引擎不存在: $SOURCE/webnovel.py" >&2
  echo "请确认 --oh-repo 指向 oh-story-claudecode 仓库根目录。" >&2
  exit 1
fi

mkdir -p "$PROJECT_ROOT/scripts"

if [ -d "$TARGET" ] && [ -f "$TARGET/webnovel.py" ] && [ "$FORCE" != true ]; then
  echo "SKIP: $TARGET 已存在（加 --force 可覆盖）"
  exit 0
fi

if [ "$FORCE" = true ] && [ -d "$TARGET" ]; then
  rm -rf "$TARGET"
fi

copy_tree() {
  local src="$1"
  local dst="$2"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a \
      --exclude '__pycache__' \
      --exclude '*.pyc' \
      --exclude '.pytest_cache' \
      "$src/" "$dst/"
    return
  fi
  cp -R "$src" "$dst"
  find "$dst" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
  find "$dst" -type d -name '.pytest_cache' -exec rm -rf {} + 2>/dev/null || true
}

copy_tree "$SOURCE" "$TARGET"

# 机械验收
for required in webnovel.py bridge/init_consistency_layout.py requirements.txt NOTICE.md; do
  if [ ! -f "$TARGET/$required" ]; then
    echo "错误：部署后缺少 $TARGET/$required" >&2
    exit 1
  fi
done

echo "OK: consistency 引擎已部署到 $TARGET"
echo "oh_repo_root: $OH_REPO"
