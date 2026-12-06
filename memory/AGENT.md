# 长期规则（memory/AGENT.md）

> 本文件是「课谱」项目的宪法。状态会变，规则不常变；改规则先改这里，再到 `NOTES.md` 记一条“为什么改”。上限 100 行。

## 1. 项目定位

- 产品名：**课谱 Syllab**（暂名，可在决赛前改；改名要同步 README、海报、帖子、命令名）。
- 一句话：把「用 AI 学一门课」变成可初始化、可检查、可复习、可带走的学习工程。
- 参赛：青空计划南昌高校 AI 黑客松，**系统赛道**，单人。
- 硬截止：初赛 2026-12-06 23:59（北京时间）；决赛 2026-12-19。
- 用户：王彦淇，南昌航空大学电子信息工程 2024 级；TRAE CN 主力开发，Hermes 做规范/素材/验收。

## 2. 目录

| 路径 | 放什么 |
|---|---|
| `src/syllab/` | CLI 源码；一个命令一个模块，入口 `cli.py` |
| `src/syllab/templates/course/` | `syllab init` 复制到新课程工作区的模板 |
| `tests/` | pytest；至少覆盖 `check` 的每条规则 |
| `docs/` | 产品文档 + GitHub Pages 演示站（`index.html` + `assets/`） |
| `docs/assets/` | 海报、效果图、截图（PNG，提交用） |
| `handoff/` | 两个 Agent 的交接单 |
| `memory/` | 本目录三件套；只放跨任务事实，不写流水账 |

- 根目录只放 `AGENTS.md`、`README.md`、`pyproject.toml`、`.gitignore` 和上述目录。
- 生成物 `site/`、`.venv/`、`__pycache__/` 不入库。
- 用户要查看的成品另放 `D:\桌面`，仓库保留源文件。

## 3. 产品原则

1. **状态在文件里**：课程工作区是唯一事实源，不依赖聊天记录或云端。
2. **规范可检查**：教学规范要落成 `syllab check` 的规则，不能只写在 README。
3. **AI 可替换**：CLI 不绑定某一家模型；默认输出提示词，配置 API 才直连。
4. **产物可带走**：每课 HTML、学习记录、复习稿、静态站都是普通文件。
5. **先窄后宽**：v1 只服务「工科课程 + 有 AI agent 的学习者」，不做全学科平台。

## 4. CLI 约定

- 命令：`init` / `plan` / `check` / `notes` / `review` / `status` / `export`。
- 默认非交互，支持 `--json`；TUI 只出现在 `status`，不做多级全屏。
- 所有命令接受工作区路径参数；退出码：0 成功，1 有错误，2 用法错误。
- 输出中文；表格用 Rich，不用手工空格对齐（中文宽度会错）。
- 不把 LLM 调用放进 `check`；规则先做确定性检查，模型只做建议。

## 5. 写作

- 中文结论先行、短句、表格优先；不用“笔者 / 本研究 / 致力于打造”。
- 区分【事实】【推断】【待确认】；没有来源的数字不写。
- 作品简介如实写“能跑什么、不能跑什么”；不把 mock 说成已完成。
- 面向用户的文档先给“现在该做什么”，再给背景。

## 6. Git 与协作

- `main` 保持可运行；功能分支 `trae/<name>` 或 `hermes/<name>`。
- 提交信息：`feat: ...` / `fix: ...` / `docs: ...` / `test: ...` / `chore: ...`。
- 提交前：`uv run syllab --help`、`just sync <agent> "<task>"`；至少有一条真实命令输出。
- 两个 Agent 不同时改同一文件；交接单写清“做到哪 / 下一步 / 验收”。
- 同步协议：开工读 `handoff/STATE.md` + `handoff/to-<agent>.md`；用 `just start` 占锁；收工写 `memory/CONTEXT.md` + `handoff/to-<other>.md` + `just end`。
- 重要测试用 `uv run python scripts/log_run.py ... -- pytest -q` 落 ledger；pre-push 测试失败禁止推送。
- 不改写别人的提交历史；不 force push `main`。

## 7. 禁止

- 不提交密钥、`.env`、个人信息、未脱敏的课程材料。
- 不编造测试通过、用户数量、性能数字。
- 不把赛事规则、评审结论写成“官方说的”，除非有来源和日期。
- 不在仓库里放几百 MB 的录屏/模型；大文件放外部并在 README 写链接。
