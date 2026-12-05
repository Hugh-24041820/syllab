# TRAE 项目规则

先读根目录 `AGENTS.md`，再读 `memory/AGENT.md` → `memory/CONTEXT.md` → `memory/NOTES.md`。本文件只做指针，规则正文不重复。

- 主力开发在 `src/syllab/`；课程模板在 `src/syllab/templates/course/`；演示页在 `docs/`。
- 每次会话结束前更新 `memory/CONTEXT.md`；新的坑写 `memory/NOTES.md`。
- 不提交密钥和个人信息；不编造运行结果。
- 先跑通 `python -m syllab --help`，再改功能；改完跑 `python -m pytest`。
- 不接 LLM API、不做 Textual 全屏 TUI，等 v0.1 验收后再谈。
