# .story-deployed 扩展字段（zjh / consistency 融合）

> Phase 0 定义 schema；Phase 1 起由 `/story-setup` 写入（`consistency_mode=on` 时长篇额外初始化书目录双轨结构）。

在原有 `agents_version`、`setup_skill_version` 等字段基础上，长篇一致性模式增加：

```yaml
consistency_mode: off          # off | on；默认 off，与 main 行为一致
consistency_engine_version: 0.1.0-phase1
```

## consistency_mode

| 值 | 行为 |
|----|------|
| `off` | oh 原逻辑：`追踪/*.md` 为事实账本，无 Story System |
| `on` | 启用 `scripts/consistency/`：CHAPTER_COMMIT 为权威，追踪/ 为投影 |

## 检测

```bash
python -X utf8 scripts/consistency/webnovel.py preflight
python -X utf8 scripts/consistency/webnovel.py --project-root "demo/书名" preflight
```

详见 [FUSION-WEBNOVEL-PLAN.md](./FUSION-WEBNOVEL-PLAN.md)。
