# TRAE 会话 D（trae-docs）交接 · 任务卡 D

日期：2026-12-06
状态：已完成，停在「已完成」。未执行 `git add/commit/push`，未切分支，未执行 `just start/sync/end`。

## 1. 做到哪

任务卡 D 三块都做完：

1. `README.md` 重写为 v2。
2. `CHANGELOG.md` 补 v2 条目，保留 `[0.1.0]`。
3. `docs/演示脚本.md` 新建（45–60 秒保底版 + 90 秒完整版）。

## 2. 改了哪些文件

- `README.md`（重写）
- `CHANGELOG.md`（`[Unreleased]` 补 Added / Changed / Fixed，`[0.1.0]` 原样保留）
- `docs/演示脚本.md`（新建）
- `handoff/from-docs.md`（本文件，新建）

没碰：`src/**`、`examples/**`、`tests/**`、`docs/index.html`、`docs/assets/**`、`pyproject.toml`、`memory/**`、`handoff/to-*.md`、`handoff/STATE.md`。

## 3. 验证了哪些命令（本会话实跑）

| 命令 | 退出码 | 关键输出 |
|---|---:|---|
| `uv run syllab --help` | 0 | 列出 8 个命令：init / plan / check / status / export / lesson / notes / review |
| `uv run syllab check examples/c51-course` | 0 | `全部通过：没有发现规范问题。`；`共 3 课：0 个错误，0 个提醒。` |
| `uv run syllab check examples/broken-course` | 1 | R1 公式残留 / R2 笔记面板 / R3 练习 / R5 前向引用；`共 1 课：4 个错误，0 个提醒。`；`有错误，先修完再继续。` |
| `uv run syllab plan examples/c51-course` | 0 | 3 课表格，前置分别为 —、0001、0001 |
| `uv run syllab notes examples/c51-course` | 0 | `还没有笔记。在课程页里标注疑问后，会写入 .notes/*.jsonl。` |
| `uv run syllab status examples/c51-course` | 0 | `进度 0/3 课`；`下一课 0001-定时器中断与LED跑马灯`；`记录 0 份 · 笔记 0 条` |

README 里的 check 规则名与说明取自实际输出；R4「课号」的两条说明（`文件名必须是 NNNN-*.html`、`课号不连续，期望 NNNN`）与「前置清单」提醒来自 `src/syllab/cli.py` 的规则定义（本会话只做了一次定向检索，未改动代码）。

## 4. 各块检查结果

### README.md

- 含：badges（CI / Python 3.11 / MIT）、一句话「一条命令，开一门课」、它解决什么（3 条）、快速开始、命令表、check 五条规则 + 1 条提醒、3 课真实样例、before/after、现在做到哪、限制、Roadmap、链接、目录、开发。
- 命令表已标明 v2 状态：8 个命令全部「可运行」，v2 没有占位命令；并写明哪些是本会话实跑、哪些依据 A/B/C 交接。
- 已按边界如实写：模板（`lesson.css + quiz.js`）与示例（`lesson.css + lesson.js`）是两套课节样式，示例未套用模板 v2；落地页仍有占位截图、演示站标注「持续更新」；笔记面板是 localStorage，`notes` 读 `.notes/*.jsonl`，未写「页面笔记自动汇总到 CLI」。
- 未使用「笔者 / 本研究 / 致力于打造 / AI 赋能」一类表述。

### CHANGELOG.md

- `[Unreleased]` 只写实际完成项：3 课样例、坏样例、4 个命令（plan / notes / review / lesson）、课节模板 v2、落地页 v2 与两套海报源文件、演示脚本、工程化、双 Agent 同步协议、开发工具。
- Changed 记 `syllabus.md` 表格写法兼容与 `notes-panel` 改动；Fixed 记 B 在浏览器实测中修的三个示例课节问题。
- `[0.1.0]` 历史未改。

### docs/演示脚本.md

- 两版分镜都按「问题 → init → check 坏样例 → 修好全绿 → 学习页/笔记 → status/review → export → 收尾」，每段含时间、画面、字幕/台词、素材文件。
- 规格：1920×1080、30 fps、H.264；Inter + 思源黑体，禁用苹方 / SF Pro；1080p 正文字号 ≥ 28 px。
- 已有素材只引用 `examples/c51-course/screenshots/` 三张 1920×1080 PNG；其余一律标 `待替换`，并注明真实截图由 Hermes 生成。

## 5. 未验证 / 没做

- 未实跑 `init` / `lesson` / `review` / `export`（会写文件，且 `examples/**` 不归本会话）；README 已标注这四个命令的依据来自 A / B / C 交接。
- 未重跑 `uv run pytest -q`；README 里测试通过的表述引自 `handoff/STATE.md`（hermes，cov 73%）与 `handoff/from-core.md`（`22 passed`）。
- 未在全新终端按 README 从 `uv sync` 走一遍完整流程（任务卡 D 的验收项之一）；`uv run` 下的六条命令已实跑通过。
- 未渲染任何图片、未录屏、未生成视频；未改 `docs/index.html` 与 `docs/assets/**`。
- 未做 README 命令的 Windows PowerShell 差异核对（命令均按 `uv run` 写法给出）。

## 6. 需要 Hermes 做什么

1. **渲染视频素材**（1920×1080）：`term-before.png`（`check examples/broken-course` 终端）、`term-after.png`（`check examples/c51-course` 终端）、`lesson-scroll.png` 与 `notes-panel.png`（课节页滚动首帧、笔记抽屉展开态）、`export-index.png`（`examples/c51-course/site/index.html` 首页）、`logo.png`（字标）。建议放 `docs/assets/video/`。
2. **按 `docs/演示脚本.md` 渲染两版视频**：先 45–60 秒保底版，再 90 秒完整版；HTML/CSS 时间轴 + Playwright + ffmpeg。
3. **替换落地页占位图**：`docs/index.html` 首屏 `assets/lesson.png`、`assets/terminal.png`、`assets/status.png` 换成真实截图并删掉 `todo` 角标；更新「现状」区块的「待替换」三条（属 C 的遗留项，D 未改）。
4. **渲染两套海报 PNG**（1200×1600）：`poster-silkscreen.html`、`poster-redgreen.html`，择一定稿。
5. **统一提交**：A / B / C / D 四份改动合并后重跑 `uv run pytest -q`、`uv run syllab check examples/c51-course`、`uv run syllab check examples/broken-course`，再 `git add/commit/push`；README / CHANGELOG 若随最终提交改版本号，把 `[Unreleased]` 改成 `[0.2.0]`。
6. **可选**：在新终端按 README 从 `uv sync --python 3.11 --extra dev` 走到 `uv run syllab check examples/c51-course`，确认 README 可照着跑。
