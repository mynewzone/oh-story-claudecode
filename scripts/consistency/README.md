# Consistency Engine (webnovel-writer vendored subset)

本目录 vendoring 自 [webnovel-writer](https://github.com/lingfengQAQ/webnovel-writer) v6.2.0 的 Python 一致性子系统，供 oh-story-claudecode `zjh` 分支长篇 `consistency_mode=on` 使用。

## 许可证

`scripts/consistency/` 下源自 webnovel-writer 的代码遵循 **GPL-3.0**，见同目录 `LICENSE-GPL-3.0` 与 `NOTICE.md`。oh-story-claudecode 其余部分仍为 MIT。

## 写书项目内 vendoring

`/story-setup` 在 `consistency_mode=on` 时会将本目录复制到 `{写书项目根}/scripts/consistency/`（见仓库根 `scripts/deploy-consistency-engine.sh`）。独立写书仓库无需再手动指向 oh 源仓库。

手动部署：

```bash
bash scripts/deploy-consistency-engine.sh --project-root /path/to/writing-project --oh-repo /path/to/oh-story-claudecode
```

## 依赖

```bash
python -m pip install -r scripts/consistency/requirements.txt
```

要求 Python >= 3.10。

## 快速验证

```bash
# 引擎自检（不指定书项目）
python -X utf8 scripts/consistency/webnovel.py preflight

# 指定 oh demo 书目录（预期：引擎 OK，Story System 未就绪提示）
python -X utf8 scripts/consistency/webnovel.py --project-root "demo/让你管账号，你高燃混剪炸全网" preflight

# Phase 7：bridge + 核心 pytest
bash scripts/run-consistency-tests.sh
```

## 命令入口

统一 CLI：

```bash
python -X utf8 scripts/consistency/webnovel.py --project-root "<书项目根>" <子命令>
```

Phase 0 可用子命令：`preflight`、`where`、`doctor`、`write-gate`、`chapter-commit` 等（与上游 webnovel 一致）。

## consistency_mode

默认 `off`（oh 原 Markdown 追踪）。Phase 1 起在 `.story-deployed` 增加：

```yaml
consistency_mode: on
consistency_engine_version: 0.1.0-phase1
```

详见 `docs/FUSION-WEBNOVEL-PLAN.md`。
