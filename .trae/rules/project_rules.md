# TRAE 项目规则

先读根目录 `AGENTS.md`，再读 `memory/AGENT.md` → `memory/CONTEXT.md` → `memory/NOTES.md` → `handoff/STATE.md` → `handoff/to-trae.md`。规则正文不在这里重复；同步协议见 `handoff/PROTOCOL.md`。

## 开工 / 收工

- 开工：`just start trae "任务名"`；被拒绝说明 Hermes 正在工作，不要抢文件。
- 每次重要测试：`just sync trae "任务名"`（或 `uv run python scripts/log_run.py --agent trae --task "任务名" -- pytest -q`）。
- 收工：更新 `memory/CONTEXT.md` + `handoff/to-hermes.md`，`just end trae`，提交推送。

## 开发

- 统一用 `uv run`，不要用全局 `python` / `python3`。
- 主力 `src/syllab/`；课程模板 `src/syllab/templates/course/`；演示页 `docs/`。
- 不接 LLM API、不做 Textual 全屏 TUI；v2 只做计划书里的 P0/P1。
- 不改 `docs/assets/*.png`（Hermes 生成）；改 `docs/assets/*.html` 前先在 `handoff/to-hermes.md` 说一声。
- 一次只改一个命令/页面；先写失败测试，再实现；每步贴 `just sync` 输出。
- 不新增依赖；需要加先在 `handoff/to-hermes.md` 写理由。

## M4

- 前端 / 文案可以放开；Python 核心逻辑必须测试驱动、小 diff。
- 不自动 `git push`；不 force push；不提交 `.env` / 密钥 / 个人信息。
