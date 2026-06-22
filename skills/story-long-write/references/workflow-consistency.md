# workflow-consistency.md：consistency_mode=on 单章闸门链

> 当项目根 `.story-deployed` 中 `consistency_mode: on` 且书目录存在 `.story-system/` 时，日更/单章写作在 oh 创作链前后嵌入 webnovel 写前/写后闸门与 CHAPTER_COMMIT。
>
> `consistency_mode=off` 时**不读本文**，走 `workflow-daily.md` 原 Step 2 或 SKILL.md Phase 4 原路径。

## 环境变量

```bash
# CONSISTENCY_SCRIPTS：优先 {项目根}/scripts/consistency（/story-setup vendoring）
# PROJECT_ROOT：长篇书目录（含 追踪/、正文/、.story-system/）
export CONSISTENCY_SCRIPTS="{项目根}/scripts/consistency"
export PROJECT_ROOT="{书名目录}"
```

解析顺序（与 `oh_compat.resolve_consistency_scripts_dir` 一致）：

1. `.story-deployed` 的 `consistency_scripts_dir`（相对项目根）
2. 项目内 `scripts/consistency/`（默认 vendoring 路径）
3. sentinel `oh_repo_root` + `/scripts/consistency/`（fallback）

Windows 上统一用 `python -X utf8`；探测解释器顺序 `python3 → python → py`（勿直接用可能触发 Store 占位的 `python3`）。

## 模式判定

1. 读项目根 `.story-deployed` 的 `consistency_mode`（`lib/sentinel.sh` 或 Read）
2. `off` 或缺失 → 走 oh 原流程
3. `on` 但书目录无 `.story-system/` → **blocking**，提示 `/story-setup` 或 `init_consistency_layout.py`

## 单章循环（步骤 0–14）

**批量日更**：第 N 章 Step 11–13 全部完成（accepted commit）后，才允许开始 N+1。禁止多章 agent 并发。

| 步 | 执行者 | 动作 | 失败 |
|----|--------|------|------|
| 0 | 主会话 | `preflight` + `placeholder-scan` | blocking → 停，提示 doctor |
| 1 | 主会话 | 读细纲 + 追踪 + 上章正文；状态筛选（同 workflow-daily 2.2） | 无细纲 → hook + 不进入 3 |
| 2 | bridge | `blueprint_to_contract.py --chapter N` | 无 contract → 不进入 3 |
| 3 | CLI | `write-gate --stage prewrite` | `ok:false` → **不起草** |
| 4 | oh | 对标召回 + 意图确认（workflow-daily 2.3–2.4） | oh 原逻辑 |
| 5 | agent | `narrative-writer` 起草正文 | — |
| 6 | oh | 字数 / 元信息 / 禁用词扫描 | 不达标 → 回 5 |
| 7 | agent | `consistency-checker`（lean，S1–S4） | S1 → 必须修复后再 8 |
| 8 | agent | `reviewer` → `review-pipeline` | `blocking_count>0` → 定点修复或用户裁决 |
| 9 | oh 脚本 | `normalize-punctuation` + `check-ai-patterns` | 命中 → 回 5–8 |
| 10 | agent | `data-agent` 三 artifact | schema 失败 → 重跑 10 |
| 11 | CLI | `write-gate precommit` + `chapter-commit` | rejected → **不更新追踪、不写下一章** |
| 12 | CLI | `write-gate postcommit` | 投影失败 → 只补投影，不手动改 state |
| 13 | bridge | `sync_tracking.py --chapter N` 投影 `追踪/` 四文件 | 失败 → 重跑投影，禁止手改冒充 |
| 14 | CLI | `backup --chapter N`（可选） | 警告不阻断 |

### Step 0：preflight

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" preflight
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" placeholder-scan --format json
```

任一 blocking → 停止本章，输出 repair 提示；不进入 Step 1。

### Step 2：细纲 → 合同

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/blueprint_to_contract.py" \
  --project-root "$PROJECT_ROOT" --chapter N
```

细纲更新后须 `--force` 重生成。验收：`.story-system/chapters/chapter_NNN.json` 与 `reviews/chapter_NNN.review.json` 存在。

### Step 3：prewrite 门

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  write-gate --chapter N --stage prewrite --format json
```

解析 JSON：`ok` 必须为 true。`errors[]` 含 `phase_not_ready_for_prewrite` 或 `prewrite_validator_blocking` 时停止。

**意图写入合同**：Step 4 确认的写作意图（一句话）应写入 `chapter_directive.goal`；可重跑 `blueprint_to_contract.py --force` 或在 agent prompt 中约束 narrative-writer 对齐细纲 goal 字段。

### Step 5–6：起草与 oh 硬门槛

与 `workflow-daily.md` Step 2 末尾相同：narrative-writer → 字数验证 → 钩子/爽点 → 元信息扫描 → 禁用词。

### Step 7：consistency-checker

```text
Agent(subagent_type: "consistency-checker", prompt: "
项目目录：{PROJECT_ROOT}
检查范围：第{N}章 正文/第NNN章_*.md
检查类型：事实冲突+伏笔断线+角色属性不一致+逻辑线兑现
")
```

- **S1（阻断）**：必须修复正文后重新跑 Step 7–9，才能 commit
- S2–S4：记录，不单独阻断 commit（除非用户要求）

### Step 8：reviewer + review-pipeline

部署检测：`.claude/agents/reviewer.md` 存在则 spawn；否则主会话按 reviewer 模板手工审查，输出 JSON 到 `.webnovel/tmp/review_results.json`。

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  review-pipeline --chapter N \
  --review-results ".webnovel/tmp/review_results.json" \
  --report-file "审查报告/第{N}章_webnovel_review.md"
```

`blocking_count > 0` → 定点改正文或 AskUserQuestion 裁决；**不得**跳过 commit 直接改 `追踪/`。

### Step 9：去 AI 味脚本

对实际落盘正文路径运行（主会话执行，非 narrative-writer）：

```bash
node scripts/normalize-punctuation.js "正文/第NNN章_*.md"
node scripts/check-ai-patterns.js --check "正文/第NNN章_*.md"
```

命中 → 回 Step 5–8。

### Step 10：data-agent

部署检测：`.claude/agents/data-agent.md`。产出三份 artifact 到 `.webnovel/tmp/`：

- `fulfillment_result.json`
- `disambiguation_result.json`
- `extraction_result.json`

schema 以 data-agent 模板 §7 为唯一真源。失败 → 仅重跑 Step 10。

### Step 11：precommit + chapter-commit

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  write-gate --chapter N --stage precommit --format json

python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  chapter-commit --chapter N \
  --review-result ".webnovel/tmp/review_results.json" \
  --fulfillment-result ".webnovel/tmp/fulfillment_result.json" \
  --disambiguation-result ".webnovel/tmp/disambiguation_result.json" \
  --extraction-result ".webnovel/tmp/extraction_result.json"
```

**rejected 规则（法律条款）**：

- commit `meta.status != accepted` 时，**禁止**手动更新 `追踪/伏笔.md`、`追踪/时间线.md`、`追踪/角色状态.md` 冒充本章已完成
- **禁止**在未 accepted 时开始下一章 prewrite
- 修复路径：改正文 → 重跑 Step 7–11

### Step 12：postcommit

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" \
  write-gate --chapter N --stage postcommit --format json
```

投影失败 → 按 gate 提示补跑 projection；**不要**手改 `.webnovel/state.json` 为主真源。

### Step 13：追踪投影（sync_tracking）

accepted commit + postcommit 投影完成后，由 bridge 将机器真源渲染到 oh 人类视图：

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/sync_tracking.py" \
  --project-root "$PROJECT_ROOT" --chapter N
```

- `追踪/` 四文件（`上下文.md`、`角色状态.md`、`伏笔.md`、`时间线.md`）**仅为投影视图**，真源为 `.story-system/commits/` + `.webnovel/state.json`
- 手改 `追踪/` 允许，但 `doctor_merge.py` 会报 `tracking_drift`；修复方式：重跑 sync 或发起 retcon
- 漂移检查：`sync_tracking.py --check-drift --project-root "$PROJECT_ROOT"`

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/doctor_merge.py" \
  --project-root "$PROJECT_ROOT" --chapter N
```

### Step 14：backup（可选）

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" backup --chapter N
```

失败仅警告。

## Agent 降级

| Agent | 不可用时的降级 |
|-------|----------------|
| reviewer | 主会话按模板输出 `review_results.json`；标注 `Fallback: reviewer unavailable` |
| data-agent | 主会话按模板手写三 artifact；标注 `Fallback: data-agent unavailable` |
| consistency-checker | 主会话按 quality-checklist 事实项检查；S1 等价问题仍须修复 |

## 与 hook 的关系

- `guard-outline-before-prose.sh`：无细纲或无 `chapter_NNN.json` 时拦截 Write/Edit
- `detect-story-gaps.sh`：`consistency_mode=on` 且缺 Story System 时 WARN
