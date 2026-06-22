# oh-story-claudecode consistency bridge

本目录承载 oh 与 webnovel Story System 之间的桥接脚本。

| 脚本 | Phase | 说明 |
|------|-------|------|
| `init_consistency_layout.py` | 1 | 初始化 `.story-system/` + `.webnovel/state.json` 双轨骨架 |
| `init_from_oh_settings.py` | 1 | `设定/` → `MASTER_SETTING.json` |
| `blueprint_to_contract.py` | 2 | 细纲 Markdown → chapter contract JSON |
| `sync_tracking.py` | 4 | CHAPTER_COMMIT → `追踪/*.md` 投影 |
| `import_bootstrap.py` | 5 | story-import 后初始化 commits |
| `doctor_merge.py` | 6 | oh gaps + webnovel doctor 合并 |

## Phase 1 用法（story-setup 调用）

```bash
python -X utf8 scripts/consistency/bridge/init_consistency_layout.py \
  --project-root "demo/书名"

python -X utf8 scripts/consistency/webnovel.py --project-root "demo/书名" preflight
```
