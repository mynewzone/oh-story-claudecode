# .story-deployed 扩展字段（zjh / consistency 融合）

> Phase 0 定义 schema；Phase 1 起由 `/story-setup` 写入（`consistency_mode=on` 时长篇额外初始化书目录双轨结构）。  
> Phase 1.1（setup 1.2.5）起自动 vendoring `scripts/consistency/` 到写书项目。

在原有 `agents_version`、`setup_skill_version` 等字段基础上，长篇一致性模式增加：

```yaml
consistency_mode: off          # off | on；默认 off，与 main 行为一致
consistency_engine_version: 0.1.0-phase1
consistency_scripts_dir: scripts/consistency   # consistency_mode=on 时写入
oh_repo_root: /abs/path/to/oh-story-claudecode # vendoring 源仓库（fallback）
```

## consistency_mode

| 值 | 行为 |
|----|------|
| `off` | oh 原逻辑：`追踪/*.md` 为事实账本，无 Story System |
| `on` | 启用项目内 `scripts/consistency/`：CHAPTER_COMMIT 为权威，追踪/ 为投影 |

## consistency_scripts_dir

相对**写书项目根**的路径。`/story-setup` 在 `consistency_mode=on` 时通过 `scripts/deploy-consistency-engine.sh` 复制引擎到此目录，后续 `workflow-consistency.md` / `story-doctor` 优先使用 `{项目根}/{consistency_scripts_dir}/`。

## 检测

```bash
python -m pip install -r scripts/consistency/requirements.txt
python -X utf8 scripts/consistency/webnovel.py preflight
python -X utf8 scripts/consistency/webnovel.py --project-root "demo/书名" preflight
```

详见 [FUSION-WEBNOVEL-PLAN.md](./FUSION-WEBNOVEL-PLAN.md)。
