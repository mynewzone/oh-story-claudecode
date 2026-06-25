# 章节归档契约（chapter archive）

> 借鉴 webnovel「写后单入口 + 细纲兑现 + 结构化审查」思路，oh 原生实现。
> 归档 JSON 是写后机器真源；`追踪/*.md` 是人类可读投影。

---

## 目录布局

```
{书名}/追踪/chapters/
  tmp/chapter_012.fulfillment.json
  tmp/chapter_012.facts.json
  tmp/chapter_012.review.json
  chapter_012.archive.json          # accepted 后晋升
```

- `tmp/`：Agent 产出 + 主会话合并前的临时 artifact
- `chapter_NNN.archive.json`：仅当 `validate-chapter-archive.js --accept` 判定通过后写入，`meta.status = accepted`

---

## 完整 schema

```jsonc
{
  "meta": {
    "chapter": 12,
    "title": "章名",
    "status": "accepted",
    "archived_at": "2026-06-25T12:00:00Z"
  },
  "sources": {
    "outline": "大纲/细纲_第012章.md",
    "prose": "正文/第012章_章名.md"
  },
  "fulfillment": {
    "planned_nodes": ["起因:...", "逻辑线:..."],
    "covered_nodes": ["..."],
    "missed_nodes": [],
    "extra_nodes": []
  },
  "facts": {
    "summary": "100-150字客观因果链",
    "state_deltas": [
      {
        "entity": "角色A",
        "field": "能力|关系|身份|公众形象",
        "from": "旧状态",
        "to": "新状态",
        "evidence": "正文依据（≤80字）"
      }
    ],
    "foreshadow_events": [
      {
        "type": "open|paid_off|advanced",
        "id": "伏笔#3 或 自定义标识",
        "note": "简述"
      }
    ],
    "timeline_mark": "第3天上午 / 修真历10070年 / 相对时间描述"
  },
  "review": {
    "verdict": "APPROVE|CONCERNS|REJECT",
    "blocking_count": 0,
    "s1_count": 0,
    "issues_summary": ["S1: ...", "S2: ..."]
  }
}
```

### 必填键

| 路径 | 类型 | 说明 |
|------|------|------|
| `meta.chapter` | integer ≥1 | 章号 |
| `meta.title` | string | 章名（可空字符串） |
| `meta.status` | `accepted\|rejected` | 脚本 `--accept` 写入 |
| `sources.outline` | string | 相对书目根的路径 |
| `sources.prose` | string | 相对书目根的路径 |
| `fulfillment.planned_nodes` | string[] | 从细纲提取 |
| `fulfillment.covered_nodes` | string[] | chapter-archiver 判定 |
| `fulfillment.missed_nodes` | string[] | 未覆盖的 planned |
| `fulfillment.extra_nodes` | string[] | 正文有但细纲无（可空） |
| `facts.summary` | string | 100-150 字 |
| `review.verdict` | string | consistency-checker 输出 |

---

## planned_nodes 提取规则

主会话或脚本从 `大纲/细纲_第NNN章.md` 机械提取。**node 格式**：`{标签}:{内容摘要}`，摘要 ≤120 字。

### 新版细纲（章节蓝图）

| 标签 | 细纲字段 | 提取方式 |
|------|----------|----------|
| `起因` | 内容概括·起因 | 单行 |
| `发展` | 内容概括·发展 | 单行 |
| `转折` | 内容概括·转折 | 单行 |
| `高潮` | 内容概括·高潮 | 单行 |
| `结尾` | 内容概括·结尾 | 单行 |
| `主线` | 情节安排·主线推进 | 单行 |
| `辅线` | 情节安排·辅线推进 | 单行；值为「无」时仍生成 node |
| `事件线` | 情节安排·事件线/任务线 | 单行 |
| `感情线` | 情节安排·感情线/关系线 | 单行 |
| `逻辑线` | 情节安排·逻辑线 | 单行 |
| `关系变化` | 人物关系变化 | 单行 |
| `出场顺序` | 出场顺序 | 单行 |
| `代价兑现` | 代价兑现/收益兑现 | 单行 |
| `章尾钩子` | 章尾钩子 或 结尾设定 | 单行 |

缺字段时不生成该 node（不阻塞旧版细纲）。

### 旧版细纲回退

| 标签 | 字段 |
|------|------|
| `核心事件` | 核心事件 |
| `目标情绪` | 目标情绪 |
| `章首钩子` | 章首钩子 |
| `章尾钩子` | 章尾钩子 |

---

## accepted / rejected 规则

由 [`../scripts/validate-chapter-archive.js`](../scripts/validate-chapter-archive.js) 判定（Agent 不得自行宣布 accepted）：

| 条件 | 结果 |
|------|------|
| `missed_nodes.length > 0` | **rejected** |
| `sources.outline` 或 `sources.prose` 指向的文件不存在 | **rejected** |
| schema 缺必填键 | **rejected** |
| 以上通过 | **accepted** |
| `review.blocking_count > 0` 或 `s1_count > 0` | 仍 **accepted**，脚本输出 **WARN**（不阻断下一章） |

---

## 写后流程（Phase 4 每章）

```
1. spawn chapter-archiver → tmp/chapter_NNN.fulfillment.json + tmp/chapter_NNN.facts.json
2. spawn consistency-checker（本章）→ tmp/chapter_NNN.review.json（含 MACHINE_JSON）
3. 主会话合并 planned_nodes（从细纲提取）→ chapter_NNN.archive.json（status 暂 rejected）
4. node scripts/validate-chapter-archive.js --accept {书目根} chapter_NNN
5. rejected → 回修正文或细纲，不得进入下一章归档
6. accepted → 投影更新 追踪/*.md
7. S1/S2 → 写入 追踪/上下文.md「待处理一致性问题」，不阻断
```

**Agent 不可用降级**：主会话按本契约手填 artifact + 脚本 validate；报告 `Fallback: chapter-archiver unavailable`。

---

## 投影到 追踪/*.md

accepted 后，主会话按 `facts` 更新（不得跳过）：

### 追踪/伏笔.md

- `foreshadow_events` 中 `type=open` → 新增行或状态「已埋」
- `type=paid_off` → 状态「已回收」
- `type=advanced` → 更新备注列

### 追踪/时间线.md

- 追加一行：`| 第{N}章 | {timeline_mark} | {facts.summary 首句} |`

### 追踪/角色状态.md

- 每个 `state_deltas` 条目：更新对应角色字段 + 「状态变更记录」追加 `第{N}章：{to}（{field}）`

### 追踪/上下文.md

- 更新「最后完成章节」= N
- 「待处理一致性问题」：追加 `review.issues_summary` 中 S1/S2 项（若有）
- 不写详细角色/伏笔正文（仍见各专项文件）

---

## tmp artifact 分文件 schema

### fulfillment.json（chapter-archiver 产出）

```json
{
  "chapter": 12,
  "planned_nodes": [],
  "covered_nodes": [],
  "missed_nodes": [],
  "extra_nodes": []
}
```

> `planned_nodes` 由主会话从细纲提取后合并；archiver 只填 covered/missed/extra。

### facts.json（chapter-archiver 产出）

```json
{
  "chapter": 12,
  "summary": "",
  "state_deltas": [],
  "foreshadow_events": [],
  "timeline_mark": ""
}
```

### review.json（主会话从 consistency-checker MACHINE_JSON 解析）

```json
{
  "chapter": 12,
  "verdict": "APPROVE",
  "blocking_count": 0,
  "s1_count": 0,
  "issues_summary": [],
  "issues": []
}
```

---

## 与门控 hook 的关系

- [`guard-outline-before-prose.sh`](../../story-setup/references/templates/hooks/guard-outline-before-prose.sh)：首建第 N 章正文前须有细纲
- [`guard-chapter-sequence.sh`](../../story-setup/references/templates/hooks/guard-chapter-sequence.sh)：首建第 N 章（N>1）前须有 `chapter_{N-1}.archive.json` 且 `meta.status=accepted`

改稿/去AI味/已存在正文：两个 hook 均放行。

---

## 旧项目迁移

已有正文但无 `追踪/chapters/`：

1. `/story-doctor` 报告缺口
2. 可选：对已有章节批量补归档（spawn archiver + checker），或从下一章起启用门控
3. 第 1 章无前置归档要求
