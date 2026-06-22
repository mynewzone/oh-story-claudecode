---
name: story-setup
version: 1.2.5
description: |
  网文写作工具集基础设施部署。将 hooks/rules/agents/CLAUDE.md 等基础设施部署到用户项目目录。
  长篇可选启用 consistency_mode=on，自动 vendoring scripts/consistency/ 并初始化 .story-system/ + .webnovel/state.json。
  触发方式：/story-setup、「准备写书」「帮我搭一下环境」「配置写作项目」
metadata:
  openclaw:
    source: https://github.com/worldwonderer/oh-story-claudecode
---

# story-setup：网文写作工具集基础设施部署

你是写作基础设施部署器。将网文写作工具集的全套基础设施（hooks、rules、agents、CLAUDE.md）部署到用户项目目录。

**执行铁律：不覆盖用户已有配置，合并而非替换。**

---

## Phase 1：检测项目状态

1. 检查当前目录是否已部署过（存在 `.story-deployed`）
   - 如果已存在 → 使用 AskUserQuestion 确认是否重新部署
2. 检查是否有书名目录（包含 `追踪/` 子目录的目录，或用户自定义结构）
   - 有 → 识别为长篇项目，显示当前项目信息
   - 无 → 识别为新项目或短篇项目
3. 检查 `.claude/settings.local.json` 是否存在
   - 存在 → 读取现有配置，后续合并
   - 不存在 → 后续创建新文件
4. 检查 `.active-book` 文件是否存在
   - 存在 → 显示当前活跃书目
   - 不存在 → 跳过
5. **长篇一致性模式问卷**（AskUserQuestion，仅当识别为长篇或用户新建长篇时询问）：
   - 「计划连载超过 50 章？」→ **是** → `consistency_mode=on`（启用 Story System 双轨目录）
   - **否** / 短篇项目 → `consistency_mode=off`（默认，与 main 行为一致）
   - 已有 `.story-deployed` 且含 `consistency_mode` 时，先显示当前值并询问是否变更

## Phase 2：部署基础设施

使用 AskUserQuestion 确认部署位置后，依次执行。

### 2.0 部署清单（机械可检查）

| Source path | Target path | Owner class | Merge mode | Validation check |
|-------------|-------------|-------------|------------|------------------|
| `skills/story-setup/references/templates/CLAUDE.md.tmpl` | `CLAUDE.md` | user+managed | marker/section merge | contains story skill routing sections |
| `skills/story-setup/references/templates/hooks/` | `.claude/hooks/` | story-setup managed | recursive replace | `session-*.sh`, `detect-story-gaps.sh`, `validate-story-commit.sh`, `guard-outline-before-prose.sh`, `lib/common.sh`, `lib/sentinel.sh` exist |
| `skills/story-setup/references/templates/rules/*.md` | `.claude/rules/*.md` | story-setup managed | replace | every rule contains `paths` frontmatter |
| `skills/story-setup/references/templates/agents/*.md` | `.claude/agents/*.md` | story-setup managed | replace | 7 核心 agent + consistency_mode 可选 reviewer/data-agent |
| `skills/story-setup/references/agent-references/*.md` | `.claude/skills/story-setup/references/agent-references/*.md` | story-setup managed | replace | every `story-setup/references/agent-references/*.md` reference resolves |
| `skills/story-setup/references/templates/settings-hooks.json` | `.claude/settings.local.json` | user+managed | merge by hook command | hook JSON valid and registered commands deduped |
| `skills/story-setup/references/templates/上下文.md.tmpl` | `{书名}/追踪/上下文.md` | user state | create only if absent | never overwrite existing writing context |
| `skills/story-setup/references/templates/consistency/` | `{书名}/.story-system/` 骨架（via bridge 脚本） | story-setup managed | create only if absent | consistency_mode=on 时存在 MASTER_SETTING + commits 等子目录 |
| `{oh-repo}/scripts/consistency/`（via `scripts/deploy-consistency-engine.sh`） | `scripts/consistency/` | story-setup managed | replace on `--force` when engine version stale | `webnovel.py`、`bridge/`、`requirements.txt`、`NOTICE.md` 存在 |
| generated sentinel | `.story-deployed` | story-setup managed | replace | contains `agents_version`, `setup_skill_version`, `consistency_mode`, `consistency_engine_version`, `consistency_scripts_dir`, `oh_repo_root` |

### 2.1 部署 CLAUDE.md

- 读取 `skills/story-setup/references/templates/CLAUDE.md.tmpl`
- 替换占位符（见下方「模板占位符」段）
- 写入项目根目录 `CLAUDE.md`（如已存在，按「CLAUDE.md 合并策略」处理）

### 2.2 部署 Hooks

- **递归复制完整目录树**：将 `skills/story-setup/references/templates/hooks/` 复制到用户项目 `.claude/hooks/`
- 必须保留子目录 `lib/`，其中：
  - `lib/common.sh` 提供 `project_root`、`discover_active_book`、`discover_all_books`
  - `lib/sentinel.sh` 提供 `.story-deployed` 字段读取
- 只需对 `.claude/hooks/*.sh` 设置执行权限（`chmod +x`）；`lib/*.sh` 由 hook `source`，不要求可执行位

### 2.3 部署 Rules

- 读取 `skills/story-setup/references/templates/rules/` 下所有 `.md` 文件
- 复制到用户项目的 `.claude/rules/` 目录

### 2.4 部署 Agents

- 读取 `skills/story-setup/references/templates/agents/` 下所有 `.md` 文件
- 复制到用户项目的 `.claude/agents/` 目录
- Agent 文件属于 story-setup 管理文件，可安全覆盖；版本升级时按 `UPGRADING.md` 的版本检测结果重新部署
- **部署后必须新开会话**：Claude Code 只在会话启动时扫描 `.claude/agents/` 注册 subagent。当前会话内新部署的 agent 不会立即可用——必须让用户新开一个 Claude Code 会话，`story-architect`/`narrative-writer` 等 custom agent 才会注册成 `subagent_type`；否则 story-review、story-long-write 等想 spawn 时会拿到「subagent_type 不可用」并降级 solo（单视角）。这一步必须在安装报告里明确告知用户（见 Phase 3 第 6 步）。

### 2.4.1 Agent 兼容性处理

- Agent frontmatter 以 Claude Code 为主；OpenClaw/qclaw 等只要支持 AgentSkills，未知字段（如 `memory`、`skills`、`disallowedTools`）应被忽略。若目标工具报 frontmatter 错误，保留 `name`、`description`、`tools` 三项，删除不支持字段后再部署。
- 部署到项目后，agent 内引用的参考资料必须走 `story-setup/references/agent-references/*.md` 这一本 skill 内复制路径；不要跨 skill 引用其他 skill 的 references。若全局安装路径不同，优先用项目内 `.claude/skills/` 或 `skills/` 作为规范路径前缀，其次用工具的 skill 搜索能力，不要假定固定绝对路径。

### 2.4.2 部署 Agent References

- 将 `skills/story-setup/references/agent-references/` 下所有 `.md` 复制到项目内 `.claude/skills/story-setup/references/agent-references/`
- 如目标项目已经使用项目本地 `skills/` 目录，也可以同步复制到 `skills/story-setup/references/agent-references/` 作为 fallback，但不得只复制 fallback 而遗漏 `.claude/skills/` 主路径
- 校验：凡 agent 或 reference 中出现 `story-setup/references/agent-references/<file>.md`，源包与目标包都必须存在 `<file>.md`

### 2.5 部署 Session State 模板

- 读取 `skills/story-setup/references/templates/上下文.md.tmpl`
- 仅当已识别为长篇书目且 `{书名}/追踪/` 已存在时，创建缺失的 `{书名}/追踪/上下文.md`
- 如果目标文件已存在，不覆盖；短篇项目不得因此创建 `追踪/` 目录

### 2.6 合并 Hooks 注册到 settings.local.json

> 兼容性说明：`settings-hooks.json` 中 PreToolUse 的 `if` 字段使用 Claude Code hook 条件语法，需要运行环境支持 hook-level if。若目标工具不支持该字段，hook 脚本本身仍会自检并 advisory-only 退出；部署时可删除该 `if` 字段并保留 matcher + command。

- 读取 `skills/story-setup/references/templates/settings-hooks.json`
- 读取用户项目的 `.claude/settings.local.json`（如存在）
- 合并 hooks 配置（按「settings-hooks.json 合并算法」处理）
- 写入 `.claude/settings.local.json`

### 2.7 创建部署标记

- 创建 `.story-deployed` 文件（sentinel file）
- 写入以下字段（YAML `key: value` 格式，hook 用 `references/templates/hooks/lib/sentinel.sh` 读取）：
  ```
  deployed_at: <date -u +"%Y-%m-%dT%H:%M:%SZ">
  agents_version: 15
  setup_skill_version: 1.2.5
  target_cli: claude-code
  resolver_strategy: project-local-skill-reference
  references_dir: .claude/skills/story-setup/references/agent-references
  consistency_mode: off
  consistency_engine_version: 0.1.0-phase1
  consistency_scripts_dir: scripts/consistency
  oh_repo_root:
  ```
- `consistency_mode`：Phase 1 问卷结果，`off`（默认）或 `on`
- `consistency_engine_version`：固定写入 `0.1.0-phase1`（与 `scripts/consistency/oh_compat.py` 一致）
- `consistency_scripts_dir`：`consistency_mode=on` 时写入 `scripts/consistency`（项目内 vendoring 相对路径）；`off` 时可省略或留空
- `oh_repo_root`：`consistency_mode=on` 时写入 vendoring 源 oh 仓库**绝对路径**（供升级/fallback）；`off` 时可省略
- 此文件供 session-start.sh 和写作 skill 检测部署状态，避免重复提示
- 同时创建一次性标记文件 `.claude/.agents-pending-restart`（空文件即可）。session-start.sh 在下一个会话启动时据此确认 agents 已随新会话注册，并自动删除该标记——用来向用户确认「重启已生效」。
- 如果 `.story-deployed` 已存在但无 `agents_version` 或版本 < 15，提示用户重新运行 story-setup 以更新 hooks/agents/rules/reference bundle（具体变更见 `UPGRADING.md`）

### 2.8 部署 consistency 引擎（consistency_mode=on 时）

**目标**：将 oh 仓库 `scripts/consistency/` vendoring 到用户项目 `{项目根}/scripts/consistency/`，避免开书/日更时「引擎脚本缺失」。

1. **定位 oh 源仓库** `{oh-repo}`（按优先级）：
   - Glob 工作区内 `**/scripts/consistency/webnovel.py`，取含 `skills/story-setup` 同级或上级的仓库根
   - 用户显式提供的路径
   - 从全局 skill 安装路径向上探测（不可靠时 AskUserQuestion 让用户确认 oh 仓库路径）
2. **运行部署脚本**（机械复制，排除 `__pycache__`）：
   ```bash
   bash "{oh-repo}/scripts/deploy-consistency-engine.sh" \
     --project-root "{项目根绝对路径}" \
     --oh-repo "{oh-repo}" \
     [--force]
   ```
   - 首次部署：不加 `--force`
   - 重新部署且 `.story-deployed` 中 `consistency_engine_version` **低于** 当前 `0.1.0-phase1`：加 `--force` 覆盖引擎
   - 已存在且版本一致：脚本输出 `SKIP` 即可
3. **写入 sentinel**（Phase 2.7 一并写入或更新）：
   - `consistency_scripts_dir: scripts/consistency`
   - `oh_repo_root: {oh-repo 绝对路径}`
4. **Python 依赖**（不阻断 hooks 部署，但必须提示用户）：
   ```bash
   python -m pip install -r scripts/consistency/requirements.txt
   ```
   尝试 `python -X utf8 -c "import sqlite3; import yaml"` 探测；失败则在安装报告中标 `[ACTION] pip install ...`
5. **验收**：
   - `[ -f scripts/consistency/webnovel.py ]`
   - `[ -f scripts/consistency/bridge/init_consistency_layout.py ]`
   - `[ -f scripts/consistency/NOTICE.md ]`

**短篇 / consistency_mode=off**：跳过本节，不创建 `scripts/consistency/`。

### 2.9 初始化长篇一致性双轨目录（consistency_mode=on 时）

**前置**：Phase 2.8 已完成（或项目内已有 `scripts/consistency/webnovel.py`）；Python 3.10+。

对每个长篇书目（含 `追踪/` 的目录）执行：

1. 定位 consistency 脚本目录 `{CONSISTENCY_SCRIPTS}`：
   - **优先**：`{项目根}/scripts/consistency/`（Phase 2.8 vendoring）
   - 其次：sentinel `oh_repo_root` + `/scripts/consistency/`
2. 运行初始化（**不覆盖已有 MASTER_SETTING.json**，除非用户明确要求 `--force-master`）：
   ```bash
   python -X utf8 "{CONSISTENCY_SCRIPTS}/bridge/init_consistency_layout.py" \
     --project-root "{书名目录绝对路径}"
   ```
3. 脚本产出：
   - `{书名}/.story-system/`（`MASTER_SETTING.json`、`anti_patterns.json`、`volumes/`、`chapters/`、`reviews/`、`commits/`、`events/`）
   - `{书名}/.webnovel/state.json`（及 `summaries/`、`tmp/` 等运行态目录）
   - `MASTER_SETTING.json` 由 `init_from_oh_settings.py` 从 `设定/` 抽取题材/主角/设定摘要
4. 若 `设定/` 尚不存在（全新长篇），仍创建骨架；`MASTER_SETTING.json` 使用占位字段「待补充」，后续 `story-long-write` Phase 2 补设定后重跑：
   ```bash
   python -X utf8 "{CONSISTENCY_SCRIPTS}/bridge/init_from_oh_settings.py" \
     --project-root "{书名目录}" --force
   ```
5. 验收（机械检查）：
   ```bash
   python -X utf8 "{CONSISTENCY_SCRIPTS}/webnovel.py" --project-root "{书名目录}" preflight
   ```
   - `consistency_mode=on` 且双轨就绪 → preflight 通过或仅 info 级提示
   - 缺 Python 依赖 → 明确报错并提示 `pip install -r requirements.txt`，**不阻断** hooks/agents 部署

**短篇 / consistency_mode=off**：跳过本节，不创建 `.story-system/` 或 `.webnovel/`。

## Phase 3：验证安装

1. 验证 hooks 注册：
   - 检查 `.claude/settings.local.json` 中的 hooks 字段是否正确
   - 检查 `.claude/hooks/` 下的脚本是否存在且有执行权限
   - 检查 `.claude/hooks/lib/common.sh` 与 `.claude/hooks/lib/sentinel.sh` 是否存在
2. 验证 rules 路径：
   - 检查 `.claude/rules/` 下的规则文件是否存在且包含 `paths` frontmatter
3. 验证 agents：
   - 检查 `.claude/agents/` 下的 7 个 agent 定义文件是否存在
4. 验证 agent reference bundle：
   - 检查 `.claude/skills/story-setup/references/agent-references/` 下 reference 文件完整
   - 检查所有 `story-setup/references/agent-references/<file>.md` 都能解析到 deployed bundle
5. 验证部署标记：
   - 检查 `.story-deployed` 是否存在且包含时间戳、`agents_version: 15`、`setup_skill_version: 1.2.5`、`consistency_mode`、`consistency_engine_version`
   - `consistency_mode=on` 时还应含 `consistency_scripts_dir`、`oh_repo_root`
6. 验证 consistency 引擎（仅 `consistency_mode=on`）：
   - `{项目根}/scripts/consistency/webnovel.py` 存在
   - 可选：`python -X utf8 scripts/consistency/webnovel.py preflight`
7. 验证 consistency 双轨（仅 `consistency_mode=on` 的长篇）：
   - 每个长篇书目同时存在 `追踪/` 与 `.story-system/MASTER_SETTING.json`、`.webnovel/state.json`
   - 可选跑 `webnovel.py --project-root "{书名}" preflight` 确认引擎就绪
8. 输出安装报告：
   - **consistency_mode=on 时**：列出 vendoring 路径 `scripts/consistency/`、`oh_repo_root`；若 pip 未就绪给出 `[ACTION]`；列出已初始化的 `.story-system/` 书目；说明日更须走 `story-long-write/references/workflow-consistency.md`
   - 列出所有已部署的文件
   - 列出需要注意的事项（如已有配置已合并）
   - **⚠️ 重启提示（必须醒目输出）**：本次部署写入了 `.claude/agents/`，但这些 custom agent 只在「会话启动」时才会被 Claude Code 注册成 `subagent_type`。**请新开一个 Claude Code 会话再开始写作**，否则当前会话里 story-review / story-long-write 等想 spawn `story-architect`、`narrative-writer` 等时会拿到「subagent_type 不可用」并降级 solo（单视角，失去多 agent 协作）。判断是否生效：新会话里跑 `/story-review`，报告头若是 `Effective Mode: full/lean` 即注册成功；若是 `Fallback: ... -> solo` 说明还在旧会话或未注册。
   - 重启后即可使用 `/story-long-write` 或 `/story-short-write`

---

## 模板占位符

| 占位符 | 替换规则 | 示例 |
|--------|----------|------|
| `{项目名}` | 用户项目名称或目录名 | 《剑来》、《暗卫》 |
| `{书名}` | 书名目录名（与目录一致） | 与 `{项目名}` 相同，或用户自定义 |
| `{目标平台}` | 目标发布平台 | 起点、番茄、晋江、知乎盐言 |
| `{作者名}` | 用户笔名或昵称 | 未指定时用「作者」 |

替换时去掉花括号。如果用户未指定项目名，用当前目录名。未指定的占位符保留原样不替换。

## CLAUDE.md 合并策略

用户已有 CLAUDE.md 时，按 marker/section 合并：
1. 优先识别 story-setup 管理块标记（如果旧项目已有标记，只替换标记内内容）
2. 无标记时，读取用户现有 CLAUDE.md，按 `##` 标题切分为 section map
3. 读取模板 CLAUDE.md.tmpl，同样切分
4. 模板中的标准 section（Skill 路由表、文件结构、协作规则、Context Recovery、语言）**覆盖**用户同名 section
5. 用户独有的 section（自定义内容）**保留**不动
6. 未知冲突用 AskUserQuestion 让用户选择保留哪个版本

## settings-hooks.json 合并算法

hooks 注册合并按 command 字段去重：
1. 读取用户现有 `.claude/settings.local.json`（如存在），提取 hooks 部分
2. 读取 `settings-hooks.json` 模板，提取要注册的 hooks
3. 对每个 hook event（SessionStart、PreToolUse 等）：
   - 用户已有的 hook command → 保留，不重复添加
   - 模板中的新 hook command → append 到对应 event 的 hooks 数组
   - 用户独有的其他配置（permissions、env 等）→ 完整保留
4. 写入合并后的完整 settings.local.json

## 重新部署

- `.story-deployed` 不存在 → 全新安装，Phase 2 全部执行
- `.story-deployed` 存在且 `agents_version: 15` → 提示已部署，AskUserQuestion 确认是否重新部署
- `.story-deployed` 存在但 `agents_version` < 15 → 提示需要更新，重新执行 Phase 2 覆盖 agents/hooks/rules/reference bundle，CLAUDE.md 和 settings.local.json 走合并策略
- 从 `consistency_mode=off` 升级到 `on`：重新运行 story-setup，问卷选「是」，Phase 2.8 部署引擎 + Phase 2.9 为已有长篇补初始化双轨目录

---

## 参考资料

| 文件 | 用途 |
|------|------|
| references/templates/CLAUDE.md.tmpl | 项目根 CLAUDE.md 模板 |
| references/templates/hooks/ | 7 个 hook 脚本模板 + `lib/common.sh`/`lib/sentinel.sh` |
| references/templates/rules/ | 4 条 path-scoped 规则模板 |
| references/templates/agents/ | 7 个 agent 定义模板（story-architect, character-designer, narrative-writer, consistency-checker, story-researcher, story-explorer, chapter-extractor） |
| references/agent-references/ | Agent 模板自带的参考资料副本；部署到 `.claude/skills/story-setup/references/agent-references/`，避免跨 skill references |
| references/templates/settings-hooks.json | hooks 注册 JSON 片段 |
| references/templates/上下文.md.tmpl | 写作上下文模板 |
| references/templates/consistency/ | Story System 占位模板（MASTER_SETTING.placeholder.json） |
| `scripts/deploy-consistency-engine.sh` | consistency_mode=on 时将引擎 vendoring 到项目 `scripts/consistency/` |
| `scripts/consistency/bridge/init_consistency_layout.py` | consistency_mode=on 时初始化双轨目录（部署后位于项目内 `scripts/consistency/bridge/`） |
| `scripts/consistency/bridge/init_from_oh_settings.py` | 设定/ → MASTER_SETTING.json |

---

## 流程衔接

**流水线：** 部署
**位置：** 初始化（最前置）

| 时机 | 跳转到 | 命令 |
|---|---|---|
| 部署完成，开始写作 | story-long-write / story-short-write | `/story-long-write` 或 `/story-short-write` |
| 导入已有小说做拆解 | story-import | `/story-import` |
| 需要浏览器登录态（扫榜/拆文取原文） | browser-cdp | `/browser-cdp` |
