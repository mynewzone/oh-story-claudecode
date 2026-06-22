# workflow-consistency-review.md：consistency_mode=on 审查合并

> 当长篇项目 `consistency_mode: on` 时，`/story-review` 在 oh 多 agent 审查之后追加 webnovel 事实 blocking 块，形成三段式融合报告。

## 何时启用

同时满足：

1. 书目录存在 `.story-system/`
2. `.story-deployed` 中 `consistency_mode: on`（或用户明确要求 Story System 审查）
3. 审查对象为长篇正文（非短篇）

`consistency_mode=off` 时不读本文件，走 `story-review/SKILL.md` 原流程。

## 环境变量

```bash
export CONSISTENCY_SCRIPTS="{repo}/scripts/consistency"
export PROJECT_ROOT="{书名目录}"
```

## 审查顺序（lean / full 均适用）

1. **oh agents**（原 story-review Phase 2–3）
   - lean：`story-architect` + `consistency-checker`
   - full：四 agent 并行
2. **webnovel reviewer**（事实 blocking，与日更 Step 8 同 schema）
   - 部署：`.claude/agents/reviewer.md`
   - 输出：`.webnovel/tmp/review_results.json`
3. **review-pipeline**（生成 blocking_count 与作者视图报告）

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  review-pipeline --chapter N \
  --review-results ".webnovel/tmp/review_results.json" \
  --report-file "审查报告/第{N}章_webnovel_review.md"
```

4. **融合报告块**（追加到 oh 审查报告末尾）

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/review_report_merge.py" \
  --project-root "$PROJECT_ROOT" --chapter N --format markdown
```

或将 CLI 输出的 markdown 手动并入最终报告。

## 融合报告结构（必须包含）

```md
## 融合审查（consistency_mode=on）

- **webnovel blocking_count**：{N}

### 一、创作质量（oh agents）
{story-architect / narrative-writer / character-designer 的 VERDICT 与关键 FINDINGS 摘要}

### 二、事实 blocking（reviewer）
- blocking_count={N}
- {逐条列出 blocking=true 的 issue；N=0 时写「无事实阻断」}

### 三、推理冲突（consistency-checker）
{consistency-checker 的 S1–S4、REASONING_CHAINS、FACTUAL_RECONCILIATION 摘要}
```

**验收字段**：最终报告必须出现字面量 `webnovel blocking_count`（或 `blocking_count:` 于融合节内），便于脚本与用户核对。

## reviewer 不可用时的降级

- 无 `reviewer.md`：主会话按 `workflow-consistency.md` Step 8 模板手写 `review_results.json`，标注 `Fallback: reviewer unavailable`。
- 仍运行 `review-pipeline`；`blocking_count` 来自手写 JSON。
- 融合节照常输出，并注明降级路径。

## 与 chapter-commit 的关系

- 日更链：`blocking_count > 0` → 不得 `chapter-commit accepted`（见 workflow-consistency Step 11）。
- 事后 `/story-review lean`：只诊断，不自动改 commit；修复后重跑 reviewer + review-pipeline。

## 相关命令

| 命令 | 用途 |
|------|------|
| `review-pipeline` | reviewer JSON → 报告 + metrics |
| `review_report_merge.py` | 生成融合 markdown 块 |
| `doctor_merge.py` | 工程健康（非正文质量） |
