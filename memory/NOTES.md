# 经验与坑（memory/NOTES.md）

> 追加式；每条 1–3 行，只写以后还会用到的。重复先合并。

- 2026-12-05：TRAE CN 的项目规则入口用 `.trae/rules/project_rules.md`，内容只做指针，正文仍在 `AGENTS.md` + `memory/`，避免两份规则打架。
- 2026-12-05：Windows 终端中文宽度不能靠 `len()` 补空格；用 Rich 的 Table/Panel，自动处理 CJK 宽度。
- 2026-12-05：`check` 先做确定性规则（正则 + HTML 解析），不接模型；否则无法复现、现场容易翻车。
- 2026-12-05：初赛帖的 30 字和 500 字是系统解析字段，改帖后要重新“提交参赛贴”，不要只改社区帖。
- 2026-12-05：海报/效果图只收 PNG/JPG；Edge headless 渲染 HTML 出 PNG，比手工截图稳定。
- 2026-12-05：GitHub Pages 从 `main /docs` 发布；`docs/index.html` 是入口，`docs/assets/` 放图片。
