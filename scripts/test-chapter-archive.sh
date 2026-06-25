#!/bin/bash
# test-chapter-archive.sh — validate-chapter-archive.js regression fixtures
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
if [ -z "$REPO_ROOT" ]; then
  echo "Error: not in a git repository"
  exit 1
fi

SCRIPT="$REPO_ROOT/skills/story-long-write/scripts/validate-chapter-archive.js"
FIXTURE="$REPO_ROOT/skills/story-long-write/scripts/fixtures/chapter-archive-fixture"
ARCHIVE="$FIXTURE/追踪/chapters/chapter_001.archive.json"

if [ ! -f "$SCRIPT" ]; then
  echo "FAIL: missing $SCRIPT"
  exit 1
fi

node "$SCRIPT" --check "$FIXTURE" 1
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "FAIL: expected accepted fixture to pass --check (exit 0), got $rc"
  exit 1
fi

# rejected: missed_nodes non-empty
REJECTED="$FIXTURE/追踪/chapters/chapter_002.archive.json"
node "$SCRIPT" --check "$FIXTURE" 2
rc=$?
if [ "$rc" -eq 0 ]; then
  echo "FAIL: expected rejected fixture (missed_nodes) to fail"
  exit 1
fi

# accept writes status
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cp -R "$FIXTURE/." "$TMP/"
node "$SCRIPT" --accept "$TMP" 1
grep -q '"status": "accepted"' "$TMP/追踪/chapters/chapter_001.archive.json"

echo "PASS: validate-chapter-archive.js fixtures"
