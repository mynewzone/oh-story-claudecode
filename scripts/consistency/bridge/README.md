# oh-story-claudecode consistency bridge（Phase 1+ 实现）

本目录将承载 oh 与 webnovel Story System 之间的桥接脚本：

| 脚本 | Phase | 说明 |
|------|-------|------|
| `blueprint_to_contract.py` | 2 | 细纲 Markdown → chapter contract JSON |
| `sync_tracking.py` | 4 | CHAPTER_COMMIT → 追踪/*.md 投影 |
| `import_bootstrap.py` | 5 | story-import 后初始化 commits |
| `init_from_oh_settings.py` | 1 | 设定/ → MASTER_SETTING.json |
| `doctor_merge.py` | 6 | oh gaps + webnovel doctor 合并 |

Phase 0 仅占位，无运行时逻辑。
