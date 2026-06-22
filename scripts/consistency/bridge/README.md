# oh-story-claudecode consistency bridge

本目录承载 oh 与 webnovel Story System 之间的桥接脚本。

| 脚本 | Phase | 说明 |
|------|-------|------|
| `init_consistency_layout.py` | 1 | 初始化 `.story-system/` + `.webnovel/state.json` 双轨骨架 |
| `init_from_oh_settings.py` | 1 | `设定/` → `MASTER_SETTING.json` |
| `oh_blueprint_parser.py` | 2 | oh 细纲 Markdown 解析（内部模块） |
| `blueprint_to_contract.py` | 2 | `大纲/细纲_第N章.md` → chapter/review contract JSON |
| `workflow-consistency.md` | 3 | consistency_mode=on 日更闸门链（步骤 0–14） |
| `sync_tracking.py` | 4 | CHAPTER_COMMIT → `追踪/*.md` 投影 |
| `doctor_merge.py` | 4/6 | oh gaps + webnovel doctor + `tracking_drift` |
| `review_report_merge.py` | 6 | oh 审查 + reviewer blocking_count 融合块 |
| `import_bootstrap.py` | 5 | story-import 后初始化 historical commits |
| `oh_tracking_parser.py` | 5 | 追踪/*.md 解析（bootstrap 内部） |

## Phase 1 用法（story-setup 调用）

```bash
python -X utf8 scripts/consistency/bridge/init_consistency_layout.py \
  --project-root "demo/书名"

python -X utf8 scripts/consistency/bridge/blueprint_to_contract.py \
  --project-root "demo/书名" --chapter 21
```

## Phase 4 用法（日更 Step 13）

```bash
python -X utf8 scripts/consistency/bridge/sync_tracking.py \
  --project-root "demo/书名" --chapter 21

python -X utf8 scripts/consistency/bridge/sync_tracking.py \
  --project-root "demo/书名" --check-drift

python -X utf8 scripts/consistency/bridge/doctor_merge.py \
  --project-root "demo/书名" --chapter 21
```

## Phase 5 用法（story-import bootstrap）

```bash
python -X utf8 scripts/consistency/bridge/init_consistency_layout.py \
  --project-root "demo/书名"

python -X utf8 scripts/consistency/bridge/import_bootstrap.py \
  --project-root "demo/书名"

# >200 章默认 incremental；可指定最近全量窗口
python -X utf8 scripts/consistency/bridge/import_bootstrap.py \
  --project-root "demo/书名" --mode incremental --recent-window 50
```

## Phase 6 用法（审查合并 / doctor）

```bash
# 融合审查块（story-review consistency_mode=on）
python -X utf8 scripts/consistency/bridge/review_report_merge.py \
  --project-root "demo/书名" --chapter 20 --format markdown

# 工程诊断（story-doctor）
python -X utf8 scripts/consistency/bridge/doctor_merge.py \
  --project-root "demo/书名" --chapter 20 --format text
```

## Phase 7 测试

```bash
bash scripts/run-consistency-tests.sh
```

含 bridge 单测、vendored schema/oh_layout 测试、`test_e2e_consistency_chain.py` 端到端冒烟。
