# 经验与坑（memory/NOTES.md）

> 追加式；每条 1–3 行，只写以后还会用到的。重复先合并。

- 2026-12-05：TRAE CN 的项目规则入口用 `.trae/rules/project_rules.md`，内容只做指针，正文仍在 `AGENTS.md` + `memory/`，避免两份规则打架。
- 2026-12-05：Windows 终端中文宽度不能靠 `len()` 补空格；用 Rich 的 Table/Panel，自动处理 CJK 宽度。
- 2026-12-05：`check` 先做确定性规则（正则 + HTML 解析），不接模型；否则无法复现、现场容易翻车。
- 2026-12-05：初赛帖的 30 字和 500 字是系统解析字段，改帖后要重新“提交参赛贴”，不要只改社区帖。
- 2026-12-05：海报/效果图只收 PNG/JPG；Edge headless 渲染 HTML 出 PNG，比手工截图稳定。
- 2026-12-05：GitHub Pages 从 `main /docs` 发布；`docs/index.html` 是入口，`docs/assets/` 放图片。
- 2026-12-06：统一用 `uv sync --python 3.11 --extra dev` / `uv run ...`；全局 `python3` 是 3.14，不要用。
- 2026-12-06：Typer 的参数默认值会触发 ruff `B008`，已在 `pyproject.toml` 忽略；不要为此改命令签名。
- 2026-12-06：pre-commit 的 `end-of-file-fixer` 会改 `.gitkeep` / Markdown；第一次 `run --all-files` 后要再跑一次并提交。
- 2026-12-06：`just` 用 winget 装到用户目录，当前 Git Bash 不会自动刷新 PATH；临时加 `C:\Users\16535\AppData\Local\Microsoft\WinGet\Packages\Casey.Just_...` 到 PATH。
- 2026-12-06：双 Agent 同步用 `just start/sync/end`；`log_run.py` 写 `handoff/ledger.jsonl` + `handoff/STATE.md`，这两个文件要提交，另一个 Agent 才能看到。
- 2026-12-06：笔记面板选中即记的 `quote` 存在 `quoteEl.dataset.quote`，不要用会被 `hideSelect()` 清空的 `selectedQuote` 保存；用 Playwright 测一遍“选中→按钮→抽屉→localStorage.quote”。
- 2026-12-06：`plan` / `lesson` 要同时兼容列表式和 Markdown 表格式 `syllabus.md`；跨会话交付时先拿真实样例跑一遍，不能只看单元测试。
- 2026-12-06：Edge headless 的 `--window-size=390` 实际 `innerWidth≈518`，截图会裁切；真 390 视口用 Playwright-core（`viewport:{width:390}`）验证。
- 2026-12-06：Edge headless `--screenshot` 必须用绝对路径；相对路径会报“系统找不到指定的路径”。
- 2026-12-06：宣传图/海报底部的 GitHub Pages 用户名可能含学号（`hugh-24041820`）；提交前对图片源码 grep 用户名，改成中性 `SYLLAB · MIT` 后重渲染，不能只清正文。帖子正文只保留一个链接。
- 2026-12-06：本账号 trust level 0 时单帖最多 5 个媒体，第 6 个保存会报错；05 不是必填，保持 5 media，不要刷互动绕过。
- 2026-12-07：TRAE 社区帖支持直接上传 MP4，但青空赛事系统只解析 PNG/JPG 效果图；重提后帖子里的 MP4 不会被提取。视频要么放 Pages 链接，要么用 JPG 封面当效果图，别指望 MP4 进系统作品页。
