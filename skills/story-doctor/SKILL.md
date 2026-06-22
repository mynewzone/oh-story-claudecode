---
name: story-doctor
version: 1.0.0
description: |
  长篇一致性诊断。合并 oh 缺口检测、webnovel doctor 与 tracking_drift，用于续写前/日更后健康检查。
  触发方式：/story-doctor、/诊断、「跑一下 doctor」「检查 Story System」「追踪漂移」
metadata:
  openclaw:
    source: https://github.com/worldwonderer/oh-story-claudecode
---

# story-doctor：一致性诊断

你是长篇项目医生。在 `consistency_mode=on` 或已启用 Story System 的书项目上，合并运行：

1. **webnovel doctor**（`.story-system/`、投影、commit、state/index 健康）
2. **oh gaps**（`detect-story-gaps.sh`：设定/大纲/Story System 缺口）
3. **tracking_drift**（手改 `追踪/` 与 commit 投影不一致）

**不替代** `/story-review` 的正文创作质量审查；doctor 关注工程与事实链健康，review 关注文本与结构。

---

## Phase 0：范围判定

1. 解析用户指定的书目录；未指定时读 `.active-book` 或当前活跃长篇目录。
2. 读 `.story-deployed` 的 `consistency_mode`：
   - `off` 且书目录无 `.story-system/` → 仅运行 oh gaps（设定/大纲/伏笔异常），报告提示「未启用 Story System」。
   - `on` 或存在 `.story-system/` → 运行完整 doctor_merge。
3. 可选 `--chapter N`：检查截止第 N 章的 commit/合同/投影状态（用户未给章节时默认 state.progress.current_chapter）。

---

## Phase 1：执行诊断

```bash
export CONSISTENCY_SCRIPTS="{repo}/scripts/consistency"
export PROJECT_ROOT="{书名目录}"

python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/doctor_merge.py" \
  --project-root "$PROJECT_ROOT" \
  --chapter N \
  --format text
```

JSON 输出（供脚本解析）：

```bash
python -X utf8 "$CONSISTENCY_SCRIPTS/bridge/doctor_merge.py" \
  --project-root "$PROJECT_ROOT" --format json
```

### 报告解读

| 区块 | 含义 | 典型修复 |
|------|------|----------|
| webnovel doctor | commit 缺失、投影失败、合同不完整 | 补 commit、重跑投影、`blueprint_to_contract` |
| oh gaps | 设定过少、缺 Story System、伏笔异常 | `/story-setup`、`import_bootstrap`、补设定 |
| tracking_drift | `追踪/` 与 commit 不一致 | `sync_tracking.py --chapter N` 或 retcon |

**blocking > 0**：暂停日更写下一章，先按 repair 提示修复。  
**tracking_drift > 0**：WARN，不自动覆盖手改；用户选择重投影或保留并备注。

---

## Phase 2：输出摘要

```md
=== Story Doctor 报告 ===
项目：{书名}
consistency_mode: on | off
chapter: {N}

## 摘要
- blocking: {n}
- warnings: {n}
- tracking_drift: {n}
- oh_gap_warnings: {n}

## 优先修复项
{按 severity 列出前 5 条 repair}

## 下一步
- blocking=0 且 drift=0 → 可继续 `/story-long-write` 日更
- 有 drift → 运行 sync_tracking 或确认手改意图
- 缺 Story System → `/story-setup` 或 `import_bootstrap.py`
```

---

## 流程衔接

| 时机 | 跳转到 |
|------|--------|
| 正文质量问题 | `/story-review lean` |
| 追踪漂移修复 | `sync_tracking.py`（见 workflow-consistency Step 13） |
| 导入后首次检查 | `import_bootstrap.py` 完成后自动建议本 skill |
| 环境未部署 | `/story-setup` |

---

## 语言

- 跟随用户语言；中文遵循《中文文案排版指北》。
