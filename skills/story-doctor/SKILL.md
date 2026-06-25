---
name: story-doctor
version: 1.0.0
description: |
  长篇项目一致性体检（只读）。检查细纲/正文/章节归档/追踪滞后、部署版本与 repair 建议。
  触发方式：/story-doctor、/诊断、「跑一下 doctor」「检查 Story System」「追踪漂移」
metadata:
  openclaw:
    source: https://github.com/worldwonderer/oh-story-claudecode
---

# story-doctor：长篇一致性体检

你是长篇项目的**只读体检器**。借鉴 webnovel-doctor 的阶段感知思路，oh 化检查目录、章节归档、追踪滞后与部署版本。

**只读**：不写项目文件、不自动修复、不 spawn 写正文。

**范围**：仅 **长篇**（有 `{书名}/追踪/` 目录）。短篇请用 `/story-review`。

---

## Phase 0：项目识别

1. 解析活跃书目（`.active-book` 或含 `追踪/` 的目录）
2. 若无长篇书目 → 报告「无长篇追踪目录，story-doctor 仅适用于长篇」并结束
3. 读取 `.story-deployed`（若存在）的 `agents_version`、`setup_skill_version`

---

## Phase 1：阶段判定

| 阶段 | 条件 |
|------|------|
| `outline_only` | 有 `大纲/` 无 `正文/` 或正文为空 |
| `writing` | 有 `正文/` 且章数 ≥1 |
| `mature` | 正文章数 >10 |

---

## Phase 2：检查清单

### Blocker（必须修复才能可靠续写）

| ID | 检查 | 修复 |
|----|------|------|
| B1 | 有第 N 章正文（N>1）但缺 `追踪/chapters/chapter_{N-1}.archive.json` 或 status≠accepted | 补跑 Phase 4 步骤 12 / validate-chapter-archive |
| B2 | 首建第 N 章会被 hook 拦：上一章无 accepted 归档 | 同 B1 |
| B3 | 有正文但缺 `大纲/细纲_第{N}.md`（N=最大章号或下一章） | 补建细纲 |
| B4 | `.story-deployed` 存在且 `agents_version` < 15 | 重新 `/story-setup` 并新开会话 |

### Warn

| ID | 检查 | 修复 |
|----|------|------|
| W1 | 正文章数 vs accepted 归档序列不连续（中间缺章） | 批量补归档或 `/story-long-write` 写后 6.5 |
| W2 | `fulfillment.missed_nodes` 存在于 rejected 归档 | 回修正文或细纲 |
| W3 | `追踪/角色状态.md` 最后更新章号落后正文 ≥3 | 投影或手更角色状态 |
| W4 | 正文 >10 章但 `设定/` 文件 <3 | 补设定 |
| W5 | `追踪/伏笔.md` 异常状态行 | `/story-review lean` |
| W6 | 细纲未领先正文（下一章无细纲） | 补建 `细纲_第{N+1}章.md` |
| W7 | review 归档中 S1/S2 在 `上下文.md`「待处理一致性问题」未处理 | 修文或裁定 |

### Info

| ID | 检查 |
|----|------|
| I1 | `追踪/chapters/` 目录不存在（旧项目）→ 建议从下一章启用归档 |
| I2 | `chapter-archiver` agent 未部署 → 写后降级手填 |
| I3 | `追踪/设定变更.md` 缺失 → 见 setting-change-log.md 模板 |

---

## Phase 3：执行方式

优先 **Glob + Read + Grep**（不用 Bash 写文件）：

1. 扫描 `正文/第*章*.md` 提取章号序列
2. 扫描 `追踪/chapters/chapter_*.archive.json`，读 `meta.status` 与 `fulfillment.missed_nodes`
3. 对比细纲 `大纲/细纲_第*章.md` 覆盖率
4. 可选：对最新章 spawn `consistency-checker`（只读，不修改）

若项目已部署 agents，可 spawn `consistency-checker` 做增量事实扫描；否则仅文件系统检查。

---

## 输出格式

```markdown
# Story Doctor 报告

- 书目：{书名}
- 阶段：{outline_only|writing|mature}
- agents_version：{N 或 未部署}

## Blockers
- [B1] ...

## Warnings
- [W1] ...

## Info
- [I1] ...

## 建议下一步
1. ...
```

---

## 参考

- [story-long-write/references/chapter-archive-contract.md](../story-long-write/references/chapter-archive-contract.md)
- [story-long-write/references/setting-change-log.md](../story-long-write/references/setting-change-log.md)
- [story-long-write/references/state-tracking.md](../story-long-write/references/state-tracking.md)

---

## 流程衔接

| 时机 | 跳转 |
|------|------|
| Blocker 含归档缺口 | `/story-long-write` 续写并完成步骤 12 |
| 需结构/AI 审查 | `/story-review lean` |
| 部署过旧 | `/story-setup` |
