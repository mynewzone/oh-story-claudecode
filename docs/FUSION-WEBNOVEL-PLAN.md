# webnovel-writer 深度融合计划（方案 B）

> **分支**：`zjh`  
> **目标**：在保留 oh-story-claudecode 全链路创作能力的前提下，嵌入 webnovel-writer 的 Story System + 写前/写后闸门 + CHAPTER_COMMIT 链，显著增强**长篇连载一致性**。  
> **状态**：Phase 0–7 已完成（2026-06-22）  
> **最后更新**：2026-06-22

---

## 1. 设计原则

### 1.1 保留 vs 替换

| 保留（oh 优势） | 嵌入（webnovel 优势） |
|-----------------|----------------------|
| 扫榜 / 拆文 / 导入 / 去 AI 味 / 封面 | `.story-system/` 合同树 |
| 章节蓝图 Markdown 细纲 | `write-gate`（prewrite / precommit / postcommit） |
| 对标召回、`拆文库/`、`narrative-writer` | `CHAPTER_COMMIT` + accepted 入账 |
| `consistency-checker` 推理审查 | `state.json` / `index.db` / summaries / memory 投影 |
| 人类可读 `追踪/*.md` | `doctor` / `preflight` / `project-status` |
| 短篇 `story-short-write` 轻量链 | —（短篇不启用 Story System） |

### 1.2 真源规则（法律条款）

```text
长篇 + consistency_mode=on：
  权威真源     = accepted CHAPTER_COMMIT（.story-system/commits/）
  机器读模型   = .webnovel/state.json、index.db、summaries/、memory_scratchpad.json
  人类读视图   = 追踪/*.md（由 bridge 投影；手改允许，doctor 报 tracking_drift）

短篇 / consistency_mode=off：
  权威真源     = 追踪/ + 正文（oh 原逻辑）
```

### 1.3 不替换 webnovel-write 全流程

oh 的日更链（对标召回 → narrative-writer → oh 脚本）**保留**；只在其前后插入 webnovel 的 **gate + commit + 投影**，避免丢失文风召回与章节蓝图 craft。

### 1.4 许可证

webnovel-writer 为 **GPL-3.0**，oh 为 **MIT**。本分支采用：

- `scripts/consistency/` 目录 vendoring webnovel 精简子集，目录内保留 `LICENSE-GPL-3.0` 与 `NOTICE.md` 注明来源与许可证；
- 根目录 `LICENSE` 增加「consistency 子系统 GPL-3.0」说明，或整体改为 GPL（实施 Phase 0 时法务确认二选一）；
- README 明确：启用长篇一致性模式需 `pip install -r scripts/consistency/requirements.txt`。

---

## 2. 目标架构

```mermaid
flowchart TB
    subgraph OhShell ["oh 创作外壳"]
        Setup["/story-setup"]
        Plan["story-long-write Phase 3 章节蓝图"]
        Daily["workflow-daily 日更"]
        NW["narrative-writer 起草"]
        CC["consistency-checker 推理"]
        Deslop["normalize / check-ai-patterns"]
    end

    subgraph WnCore ["webnovel 一致性内核"]
        PF["preflight"]
        SS["story-system 合同刷新"]
        PG1["write-gate prewrite"]
        RV["reviewer 事实 blocking"]
        DA["data-agent 提取"]
        PG2["write-gate precommit/postcommit"]
        CM["chapter-commit accepted"]
        PR["projection → state/index/memory"]
    end

    subgraph Bridge ["桥接层（新增 Python）"]
        BP["blueprint_to_contract.py"]
        ST["sync_tracking.py"]
        IB["import_bootstrap.py"]
        DR["doctor_merge.py"]
    end

    subgraph HumanView ["人类视图"]
        TR["追踪/上下文|角色|伏笔|时间线"]
    end

    Setup --> PF
    Plan --> BP --> SS
    Daily --> PG1 --> NW --> CC --> RV --> Deslop --> DA --> PG2 --> CM --> PR
    PR --> ST --> TR
    IB --> CM
```

---

## 3. 书项目目录（长篇 consistency_mode=on）

```text
{书名}/
├── .story-system/              # webnovel 写前合同 + 写后 commit（机器真源）
│   ├── MASTER_SETTING.json
│   ├── volumes/
│   ├── chapters/
│   ├── reviews/
│   └── commits/chapter_NNN.commit.json
├── .webnovel/                  # 运行态投影（只读视图，勿手改为主）
│   ├── state.json
│   ├── index.db
│   ├── summaries/
│   ├── memory_scratchpad.json
│   ├── projection_log.jsonl
│   └── tmp/                    # review/extraction artifacts
├── 正文/                       # oh 命名保留
├── 大纲/                       # oh 章节蓝图（人读主入口）
├── 设定/                       # oh 人类设定（与 MASTER_SETTING 双写/同步）
├── 追踪/                       # oh 人类追踪（bridge 投影，可手改）
├── 对标/ / 拆文库/             # oh 不变
└── 审查报告/                   # oh + webnovel review 合并输出
```

---

## 4. 单章写作流程（融合后）

适用于 `story-long-write` → `workflow-daily` 每一章循环。

| 步骤 | 执行者 | 动作 | 失败行为 |
|------|--------|------|----------|
| 0 | 主会话 | `preflight` + `placeholder-scan` | blocking → 停，提示 doctor |
| 1 | 主会话 | 读 oh 细纲 + 追踪 + 上章正文；**状态筛选** | 无细纲 → hook + prewrite 双拦 |
| 2 | bridge | `blueprint_to_contract.py --chapter N` | 生成/更新 `chapter_NNN.json` + review contract |
| 3 | CLI | `story-system refresh` + `write-gate prewrite` | blocking → 不进入起草 |
| 4 | oh | 2.3 对标召回 + 2.4 意图确认 | oh 原逻辑 |
| 5 | agent | `narrative-writer` 起草正文 | — |
| 6 | oh 脚本 | 字数 / 禁用词 / 正文元信息扫描 | 不达标 → 扩充/修复 |
| 7 | agent | `consistency-checker`（lean，推理 S1-S4） | S1 → 必须修复后再 commit |
| 8 | agent | `reviewer` → `review-pipeline` | `blocking_count>0` → 定点修复或用户裁决 |
| 9 | oh 脚本 | normalize-punctuation + check-ai-patterns | 命中 → 回 Step 5-8 |
| 10 | agent | `data-agent` 三 artifact | schema 失败 → 重跑 Step 10 |
| 11 | CLI | `write-gate precommit` + `chapter-commit` | rejected → **不更新追踪、不写下一章** |
| 12 | CLI | `write-gate postcommit` + projections retry | 投影失败 → 只补投影 |
| 13 | bridge | `sync_tracking.py --chapter N` | 更新 `追踪/` 四文件 + `上下文.md` 进度 |
| 14 | CLI | `backup --chapter N`（可选 git） | 警告不阻断 |

**批量日更**：Step 13 完成后再进入 N+1；禁止并发多章 agent。

---

## 5. 实施阶段

### Phase 0：分支基础设施（预估 1–2 天）

**目标**：可安装、可 preflight，不改变默认行为。

| 任务 | 产出 |
|------|------|
| 创建 `scripts/consistency/`，vendoring webnovel 精简模块 | `webnovel.py`、`data_modules/`（preflight, write-gate, story-system, chapter-commit, projection, doctor, state_manager, index_manager, memory 核心） |
| 添加 `requirements.txt`、`NOTICE.md`、`LICENSE-GPL-3.0` | 依赖清单与许可证 |
| `.story-deployed` 扩展字段 | `consistency_engine_version`、`consistency_mode: off\|on` |
| 文档 | 本文件 + README「长篇一致性模式」小节 |

**验收**：

```bash
python scripts/consistency/webnovel.py --project-root demo/xxx preflight
# exit 0 或明确报错缺失 .story-system（预期）
```

**不改**：现有 skill 默认路径；`consistency_mode` 默认 `off`。

---

### Phase 1：story-setup 扩展（预估 2–3 天）

**目标**：长篇项目一键启用双轨目录。

| 任务 | 文件 |
|------|------|
| setup 问卷：「计划连载 >50 章？」→ 启用 consistency | `skills/story-setup/SKILL.md` |
| 部署清单新增 | `.story-system/` 骨架模板、`MASTER_SETTING.json` 占位 |
| 从 oh `设定/` 生成初始 MASTER_SETTING 的脚本 | `scripts/consistency/bridge/init_from_oh_settings.py` |
| 扩展 `detect-story-gaps.sh` | 检测 consistency_mode=on 但缺 `.story-system/` |
| 更新 `.story-deployed` sentinel | `consistency_mode`、`consistency_engine_version` |

**验收**：新长篇 `/story-setup` 后同时存在 `追踪/` 与 `.story-system/`；短篇/关闭模式仅 `追踪/`。

---

### Phase 2：章节蓝图 → 合同桥接（预估 3–4 天）

**目标**：oh Markdown 细纲驱动 webnovel prewrite gate。

| 任务 | 说明 |
|------|------|
| `blueprint_to_contract.py` | 解析 `大纲/细纲_第N章.md` 字段 → `chapter_NNN.json` |
| 字段映射 | 内容概括五段 → `must_cover_nodes`；情节安排多线 → `chapter_directive`；结尾钩子 → `chapter_end_open_question`；禁区 → `forbidden_zones` / `blocking_rules` |
| `story-long-write` Phase 3 末尾 | 细纲落盘后自动跑 bridge（或 hook 提示） |
| 扩展 `guard-outline-before-prose.sh` | consistency_mode=on 时额外检查 `chapter_NNN.json` 存在 |

**映射表（草案）**：

| oh 细纲字段 | webnovel contract 字段 |
|-------------|------------------------|
| 内容概括·起因/发展/转折/高潮/结尾 | `must_cover_nodes[]` |
| 情节安排·逻辑线 | `chapter_directive.logic_line` |
| 目标情绪 | `review_contract.target_emotion` |
| 人物关系/出场顺序 | `chapter_directive.appearance_order` |
| 结尾设定和钩子 | `chapter_directive.chapter_end_open_question` |
| 字数目标 | `chapter_directive.word_target` |

**验收**：有细纲无 json → prewrite blocking；细纲更新 → 重新生成 json。

---

### Phase 3：日更链嵌入 gate + commit（预估 4–5 天）★核心

**目标**：accepted commit 成为续写前提。

| 任务 | 文件 |
|------|------|
| 重写 `workflow-daily.md` Step 2 循环 | 插入 §4 流程表步骤 0–14 |
| 更新 `story-long-write/SKILL.md` Phase 4/5 | 引用 consistency 子流程；`consistency_mode=off` 走原路径 |
| 新增 agent 部署（可选 vendoring） | `reviewer.md`、`data-agent.md` 到 templates/agents/（与 oh 7 agent 并存） |
| context 任务书 | oh 意图确认写入 `chapter_directive.goal`，不替换 story-explorer 召回 |
| commit rejected 规则 | 明确禁止手动改 `追踪/` 冒充完成 |

**验收**（demo 书续写 smoke test）：

1. 第 21 章无细纲 → prewrite 拦截  
2. 有细纲写完 → accepted commit + 投影 done  
3. `追踪/角色状态.md` 与 state.json  protagonist 一致  
4. 故意写 S1 冲突 → rejected，追踪不更新  

---

### Phase 4：sync_tracking 桥接（预估 2–3 天）

**目标**：oh 工具链继续读 `追踪/`，底层来自 commit。

| 任务 | 说明 |
|------|------|
| `sync_tracking.py` | 读 commit + state.json → 渲染四份 md |
| `追踪/上下文.md` | progress 元信息 + 近 5 章详记（对齐 workflow-daily 三层摘要） |
| `追踪/角色状态.md` | 对齐 `state-tracking.md` 格式 |
| `追踪/伏笔.md` | 从 `plot_threads.foreshadowing` + index 实体 |
| `追踪/时间线.md` | 从 commit events + 章纲 time_anchor |
| `doctor_merge.py` | oh gaps + webnovel doctor + `tracking_drift` 检查 |

**drift 规则**：手改 `追踪/` 与 commit 不一致 → WARN，提示「以 commit 为准重新 sync 或发起 retcon」。

**验收**：`story-explorer` 查角色/伏笔/进度结果与 query CLI 一致。

---

### Phase 5：story-import 长篇 bootstrap（预估 3–4 天）

**目标**：已有书（如 demo 20 章）接入 Story System。

| 任务 | 说明 |
|------|------|
| `import_bootstrap.py` | 读 `正文/` + 现有 `追踪/` → 批量生成 historical commits 或「快照 commit + 增量」 |
| `story-import/SKILL.md` Phase 3 末尾 | consistency_mode 长篇增加 bootstrap 步骤 |
| 大型作品 >200 章 | 增量 bootstrap（最近 N 章 full commit + 早期卷摘要） |

**验收**：demo《让你管账号…》import/bootstrap 后 preflight OK，可接 Phase 3 写第 21 章。

---

### Phase 6：审查合并 + doctor（预估 2–3 天）

**目标**：oh 创作审查 + webnovel 事实 blocking 一份报告。

| 任务 | 说明 |
|------|------|
| `story-review/SKILL.md` | consistency_mode=on 时长篇追加 webnovel review-pipeline 块 |
| 报告结构 | 「创作质量（oh agents）」/「事实 blocking（reviewer）」/「推理冲突（consistency-checker）」 |
| 新增 `/story-doctor` skill（薄封装） | `doctor_merge.py` + detect-story-gaps |
| 可选 Dashboard | vendoring `dashboard/frontend/dist`，只读 |

**验收**：`/story-review lean` 报告含 webnovel blocking_count；doctor 报 drift 与 projection 失败。

---

### Phase 7：测试、文档、发布（预估 2 天）✅

| 任务 | 说明 |
|------|------|
| pytest | `run-consistency-tests.sh`：bridge 单测 + vendored 核心测试子集 + E2E 冒烟 |
| CI | `cross-platform.yml` 增加 consistency pytest；`check-story-setup-deployment.sh` 扩展 Phase 4–6 检测 |
| `UPGRADING.md` | v15.2 consistency_mode Phase 4–7 升级指引 |
| `CHANGELOG.md` | zjh 分支 Phase 0–7 特性说明 |
| demo 端到端 | `test_e2e_consistency_chain.py`：bootstrap → 细纲合同 → 融合审查 → doctor |

**验收**：pytest 全绿；CI 跑通 `run-consistency-tests.sh`；UPGRADING/CHANGELOG 齐备。

---

## 6. 阶段依赖关系

```text
Phase 0 ──► Phase 1 ──► Phase 2 ──► Phase 3 ──► Phase 4
                              │                      │
                              └──────────► Phase 5 ──┘
Phase 3 + 4 ──► Phase 6 ──► Phase 7
```

**建议迭代顺序**：0 → 1 → 2 → 3 → 4 → 5（demo 验证）→ 6 → 7  

Phase 3 与 4 可并行开发，但集成测试需两者齐备。

---

## 7. 关键文件改动清单

| 路径 | Phase | 改动类型 |
|------|-------|----------|
| `scripts/consistency/**` | 0 | 新增 |
| `scripts/consistency/bridge/*.py` | 2,4,5,6 | 新增 |
| `skills/story-setup/SKILL.md` | 1 | 修改 |
| `skills/story-setup/references/templates/**` | 1,3 | 修改/新增 agent |
| `skills/story-long-write/SKILL.md` | 3 | 修改 |
| `skills/story-long-write/references/workflow-daily.md` | 3 | 修改 |
| `skills/story-long-write/references/state-tracking.md` | 4 | 修改（投影说明） |
| `skills/story-import/SKILL.md` | 5 | 修改 |
| `skills/story-review/SKILL.md` | 6 | 修改 |
| `skills/story-doctor/SKILL.md` | 6 | 新增 |
| `skills/story/SKILL.md` | 6 | 路由 doctor |
| `README.md` | 0,7 | 修改 |
| `.story-deployed` schema | 1 | 扩展 |

**刻意不改（v1）**：`story-short-write`、`story-short-analyze`、扫榜 scraper、cover、deslop 核心逻辑。

---

## 8. 风险与缓解

| 风险 | 缓解 |
|------|------|
| 双真源打架 | commit 唯一权威；追踪仅投影；doctor drift |
| Python 依赖门槛 | setup 检测 + 清晰错误；consistency_mode 可关 |
| agent 过多 spawn 失败 | 部署检测 + 降级文档；reviewer/data-agent 可主会话 fallback |
| GPL 合规 | NOTICE + 子目录许可证；README 声明 |
| 细纲↔json 映射丢失字段 | blueprint 脚本保留 unknown frontmatter；容错写回 |
| import 大书 bootstrap 慢 | 快照 + 增量；仅最近章 full extraction |
| Windows 中文路径 | 沿用 oh LC_ALL=C hook 策略；pytest 覆盖 |

---

## 9. 完成定义（Definition of Done）

- [x] `consistency_mode=on` 长篇：无 accepted commit 不能写下一章（闸门链 + E2E 冒烟验证 bootstrap/commit）
- [x] prewrite / precommit / postcommit 三门禁可用（vendored write_gates + workflow-consistency）
- [x] `追踪/` 由 sync 自动生成（`sync_tracking.py` + 单测）
- [x] demo 书 bootstrap + 续写链路 E2E 冒烟（`test_e2e_consistency_chain.py`；完整 demo 第 21 章需人工/agent 续写）
- [x] `consistency_mode=off` 与 main 行为回归一致（默认 off；CI 守卫未改默认路径）
- [x] 短篇全流程零回归（未改 story-short-*）
- [x] doctor 合并 oh gaps + webnovel + tracking_drift
- [x] 文档与 UPGRADING 齐备（v15.2 + CHANGELOG zjh 节）

---

## 10. 下一步（开始编码）

融合 Phase 0–7 已完成。可选后续：

1. 向 main 分 Phase 提 PR（见附录 B）。
2. 产品决策：新建长篇是否默认 `consistency_mode=on`。
3. 可选 Dashboard vendoring（Phase 6 遗留项）。

---

## 附录 A：CLI 命令速查（融合后长篇写章）

```bash
# 环境变量（skill 内标准）
export CONSISTENCY_SCRIPTS="{repo}/scripts/consistency"
export PROJECT_ROOT="{书名目录父级或书根}"

python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" preflight
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/blueprint_to_contract.py" --project-root "$PROJECT_ROOT" --chapter N
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" story-system "{goal}" --genre "{genre}" --chapter N --persist --emit-runtime-contracts
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" write-gate --chapter N --stage prewrite --format json
# ... narrative-writer / reviewer / data-agent ...
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" write-gate --chapter N --stage precommit --format json
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" chapter-commit --chapter N --review-result ... --fulfillment-result ... --disambiguation-result ... --extraction-result ...
python -X utf8 "$CONSISTENCY_SCRIPTS/webnovel.py" --project-root "$PROJECT_ROOT" write-gate --chapter N --stage postcommit --format json
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/sync_tracking.py" --project-root "$PROJECT_ROOT" --chapter N
```

## 附录 B：与 main 合并策略

- `zjh` 分 Phase 提 PR，每 Phase 可独立 review。  
- Phase 3 完成前不在 main 默认开启 `consistency_mode`。  
- 全 Phase 7 完成后：`consistency_mode` 默认对新建长篇项目为 `on`（可选，产品决策）。
