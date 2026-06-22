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
| `import_bootstrap.py` | 5 | story-import 后初始化 commits |
| `doctor_merge.py` | 6 | oh gaps + webnovel doctor 合并 |

## Phase 1 用法（story-setup 调用）

```bash
python -X utf8 scripts/consistency/bridge/init_consistency_layout.py \
  --project-root "demo/书名"

python -X utf8 scripts/consistency/bridge/blueprint_to_contract.py \
  --project-root "demo/书名" --chapter 21
```
