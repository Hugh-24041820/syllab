# 给 TRAE 的任务 001：把 v0.1 跑通

日期：2026-12-05
目标：在 `课谱/` 工作区把 `init` / `check` / `status` / `export` 四个命令跑通，并让 `check` 对坏样例报错、对好样例全绿。

## 先读

1. `AGENTS.md`
2. `memory/AGENT.md`
3. `memory/CONTEXT.md`
4. `docs/产品定位.md` 第 4–6、9 节
5. `docs/决策记录.md`

## 要做的

1. 补完 `src/syllab/cli.py`：Typer 入口，7 个命令（`init`/`plan`/`check`/`notes`/`review`/`status`/`export`），后三个可以先占位。
2. 补完 `src/syllab/templates/course/`：`MISSION.md`、`RESOURCES.md`、`syllabus.md`、`AGENTS.md`、3 个课节 HTML、`assets/notes-panel.css`/`js`、`reference/glossary.md`、`records/`。
3. 在 `examples/c51-course/` 放一个真实课程样例（脱敏）：3 课，其中 `0002` 故意留 3 个错误（LaTeX 公式、缺笔记面板、前向引用第 5 课），用于 `check` 演示。
4. 写 `tests/test_check.py`：5 条规则各一个用例；好样例退出码 0，坏样例退出码 1。
5. 跑通：
   - `python -m syllab --help`
   - `syllab init demo`
   - `syllab check examples/c51-course`（应报错）
   - `syllab check <好样例>`（应全绿）
   - `syllab status examples/c51-course`
   - `syllab export examples/c51-course`
6. 更新 `memory/CONTEXT.md`：做到哪、下一步、卡点。

## 不要做

- 不接 LLM API；`lesson` 只输出提示词。
- 不做 Textual 全屏 TUI；`status` 用 Rich 一屏。
- 不做多课程并发、账号、云同步。
- 不改 `docs/assets/` 里的海报和效果图（Hermes 负责）。
- 不提交 `.venv/`、`site/`、密钥。

## 验收

- `python -m syllab --help` 列出 7 个命令。
- `syllab check examples/c51-course` 至少报 3 条错误，退出码 1。
- 好样例 `check` 全绿，退出码 0。
- `syllab status` 在 80×24 终端不换行、不乱码。
- `syllab export` 生成 `site/index.html`，浏览器能打开。
- `pytest` 全绿。

## 交接

做完在 `handoff/to-hermes.md` 追加一段：做到哪、怎么跑、哪条没验证、需要 Hermes 做什么。
