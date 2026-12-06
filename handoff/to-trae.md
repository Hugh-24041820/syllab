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

---

# v2 任务卡（2026-12-06 11:35）

> 先读 `handoff/PROTOCOL.md`。开工 `just start trae "v2-core"`；每完成一个可验证点 `just sync trae "v2-core"`；收工更新 `memory/CONTEXT.md` + `handoff/to-hermes.md` + `just end trae`。
> 计划全文：`D:\文档\青空计划黑客松\.hermes\plans\2026-12-06_0938-syllab-v2.md`
>
> **并行会话约定（2026-12-06 11:40）**：A/B/C 三个会话并行，D 收尾；并行会话只改自己拥有的文件，**不执行 git commit/push**，不执行 `just start/sync`；最后由 Hermes/集成会话统一验证和提交。每会话把结果写 `handoff/from-<name>.md`。

## 研究结论（已确认，直接用）

- **课节骨架**沿用 `D:\文档\电子课程设计\07-供电电源学习\lessons\0001-ac-to-dc-three-steps.html`：eyebrow → h1 → 可验收目标 → keypoint 结论 → SVG → 代入数字的公式 → quiz → 自测 → “出错时怎么查”。
- **三个 C51 课例与来源**（来自 `D:\文档\单片机学习`）：
  1. `0001` T0 定时中断 + LED 跑马灯；课件第 4 章 p103–106；教材 6.1.2、6.2.1、6.3.1。
  2. `0002` 六位数码管动态扫描；课件第 6 章 p126–127、第 7 章 p49/p57；教材 8.2.1–8.2.3。
  3. `0003` 串口方式 1 与帧格式；教材 7.2.3、7.3.1–7.3.2；课件第 9 章 p2/p11/p12/p34。
- **可视化资产**：`D:\文档\单片机学习\03-教学\assets\seg7.js` + `seg7.css`（段码/扫描/计数）、`calc51.js` + `calc51.css`（定时器初值计算）。`lab-02-seg6-display-c51.html` 是最完整的课节模板参考（119KB，**不要整文件复制**）。
- **课例代码**：`03-教学\练习\lab-01-marquee\main.c`（GBK，转 UTF-8）、`lab-02-seg6\main.c`、`lab-04-clock\main.c`。删“实验N 报告”字样；不要拷 `main.uvgui.*` 和报告素材图。
- **讲解模式**：结论先行、图先于式、公式带代入算例、对比表带“用途”列、用真实错题做 pitfall（参考 `D:\文档\信号系统\lessons\0002-卷积.html` 与 `assets\lesson.css`）。
- **已知坑**：T0=`interrupt 1`、T1=`interrupt 3` 别错；段码 0x3F/0xC0 取决于驱动器极性；方式 1 不自动重装；`SCON=0x40` 无 REN 收不到；`[hidden]` 会被 `display:block` 覆盖；打印缺 `@page`/`break-inside`。

## 任务卡 A：v2-core（约 90 分钟）

**目标**：把 `plan` / `notes` / `review` / `lesson` 从占位变可用。

**先读**：`AGENTS.md`、`memory/AGENT.md`、`memory/CONTEXT.md`、`src/syllab/cli.py`、`tests/test_check.py`、`examples/c51-course/`。

**允许改**：`src/syllab/cli.py`、新增 `tests/test_plan.py` / `test_notes.py` / `test_review.py` / `test_lesson.py`。

**禁止**：接 LLM API；改 `check` 已有 5 条规则；改 `docs/assets/*.png`；新增依赖；自动 `git push`。

**行为**：

- `plan`：读 `syllabus.md`，输出课号/主题/前置表格；支持 `--json`。
- `notes`：读 `.notes/*.jsonl`，按课号分组，输出条数；支持 `--json`。
- `review`：读 `records/*.md`，生成 `review.md`（学会了 / 卡点 / 下一步）；空记录也要能生成。
- `lesson`：输出某一课的生成提示词，包含课号、标题、前置、术语、quiz 要求、验收标准；只打印，不写文件。

**验收**：

```bash
uv run syllab plan examples/c51-course
uv run syllab notes examples/c51-course
uv run syllab review examples/c51-course
uv run syllab lesson 0002 examples/c51-course
uv run pytest -q          # 至少 10 个用例；覆盖率 ≥55%
```

四个命令分四次 commit；每次 commit 前 `just sync trae "v2-core"`。

## 任务卡 B：真实 C51 三课（约 150 分钟，P0）

**目标**：`examples/c51-course` 3 课全绿；`examples/broken-course` 1 课 4 个错误。

**先读**：`docs/产品定位.md` 第 5 节、`src/syllab/templates/course/`、`memory/AGENT.md`、上面的“研究结论”。

**允许改**：`examples/c51-course/lessons/`、`examples/c51-course/assets/`、`examples/c51-course/reference/glossary.md`、`examples/c51-course/records/`、新增 `examples/broken-course/`。

**禁止**：整段复制教材/课件；写姓名/学号；用 `$...$`；前向引用；外部 CDN/字体；改 `check` 规则。

**三课要求**：

1. `0001-定时器中断与LED跑马灯.html`
   - 前置：无；讲机器周期、TMOD/TH0/TL0、EA/ET0/TR0、`interrupt 1`。
   - 实验：11.0592MHz、20ms、P2 八位 LED 跑马灯；`calc51.js` 算初值。
   - 可视化：8 位 LED 阵列 + 时间轴 + 代码行高亮；延时滑块。
   - 3 quiz：12MHz/50ms 的 TH0/TL0；`interrupt 1` vs `interrupt 3`；忘重装的现象。
2. `0002-六位数码管动态扫描.html`
   - 前置：0001（10ms 节拍）；讲 `sbit`、P0 上拉、段码极性、位选、消隐。
   - 实验：6 位显示 000000→000009；1ms/位；扫描频率与鬼影。
   - 可视化：6 位数码管 + 扫描步进 + 段码表；扫描频率滑块（太慢看到鬼影）。
   - 3 quiz：0x3F vs 0xC0 谁对；1ms/位 → 多少 Hz、占空比；消隐写错的现象。
3. `0003-串口方式1与帧格式.html`
   - 前置：0001（定时器做波特率源）；讲 SCON/SBUF/TI/RI、T1 方式 2、帧 1+8+1。
   - 实验：`SCON=0x50`、11.0592MHz、`TH1=0xFD`=9600；串口收发。
   - 可视化：UART 位时序条（起始/8 数据/停止）+ 波特率滑块 + 11.0592 vs 12MHz 误差。
   - 3 quiz：`SCON=0x40` 为什么收不到；0xFD 的来历；ISR 不清 RI 的后果。

**每课必须有**：前置概念、机制讲解（自己的话）、1 个可验证实验、3 个 `.quiz`、笔记面板、术语表链接、来源（章节页码）、移动端/打印可用。

**验收**：

```bash
uv run syllab check examples/c51-course     # 0 errors，exit 0
uv run syllab check examples/broken-course  # 4 errors，exit 1
uv run syllab export examples/c51-course    # site/ 可打开
```

截图交给 Hermes：3 课各一张 1920×1080（视频用），不要裁成竖版。

## 任务卡 C：学习页 / 落地页 / 海报（约 90 分钟）

**目标**：课节页和落地页不再“AI 味”；海报换掉当前深蓝渐变版式。

**先读**：`docs/assets/poster.html`（现有设计 token）、`docs/index.html`、`examples/c51-course/lessons/`、`D:\桌面\课件对比\C-effective-html-freestyle.html`（单文件课程页范本）、`D:\文档\信号系统\assets\lesson.css`（版心/公式盒/pitfall/quiz）。

**允许改**：`src/syllab/templates/course/lessons/*.html`、`assets/notes-panel.css/js`、`docs/index.html`、`docs/assets/*.html`（海报源文件）。

**禁止**：外部 CDN/字体；React/Vue；改 CLI 逻辑；改 `docs/assets/*.png`（Hermes 生成）。

**课节页 v2**：
- 结构：eyebrow（课号·章）→ h1 → 一句“学完能做什么” → keypoint 结论 → SVG/动画 → 公式盒（HTML `<var>/<sub>`，不用 KaTeX/`$...$`）→ quiz → “出错时怎么查”（现象→根因→修法）→ 来源。
- 修 `[hidden]{display:none}`；加 `@media print` 的 `@page`、`break-inside: avoid`、宽表/公式不裁切。
- 1440px / 390px 不横向滚动；焦点态可见；正文 ≥15px。

**落地页 v2**：
- 用“证据仪表盘”或“元件丝印”方向；真实截图 + before/after check；不要“深蓝渐变 + 三张功能卡”。
- 首屏一句话 + 一条命令 + 一张真实课节截图；下面再讲规则/路线。

**海报**：
- 主选“元件丝印”：阻焊绿底、金色丝印、白色引脚编号、40 脚 DIP + 位域条；标题用等宽字，像数据手册封面。
- 备选“红绿批改”：左边坏课红标注，右边修好全绿；像编辑器 diff。
- 尺寸 1200×1600；先出 2 个方向给 Hermes 选，再定稿。

## 任务卡 D：README / 演示脚本 / 视频素材（约 45 分钟）

**目标**：README 能照着跑；演示脚本能直接录；视频素材规格达标。

**允许改**：`README.md`、`CHANGELOG.md`、`docs/演示脚本.md`。

**禁止**：改代码；写未验证的功能；贴个人信息。

**README**：badges、一句话、它解决什么、快速开始（`uv sync`）、命令表、check 五规则、3 课真实样例、限制、Roadmap、链接。结论先行，表格优先，不要“笔者/本研究”。

**演示脚本**：45–60 秒保底版 + 90 秒完整版；分镜：问题 → init → check 坏样例 → 修好全绿 → 学习页/笔记 → status/review → export → 收尾。素材：1920×1080 终端 before/after、课节页滚动、export 首页、logo/字标。

**视频**：Hermes 负责用 HTML/CSS 时间轴 + Playwright/ffmpeg 渲染；TRAE 只做页面和场景。字体用 Inter + 思源黑体（OFL），不要苹方/SF Pro；1080p 正文 ≥28px。

**验收**：新终端按 README 从 `uv sync` 到 `uv run syllab check examples/c51-course` 全成功；`docs/演示脚本.md` 每段有画面/字幕/时长。

---

## M4 使用约束

- 前端/文案/场景设计可以放开；Python 核心逻辑必须测试驱动、小 diff、一次一个命令。
- 不新增依赖；不改 `docs/assets/*.png`；不自动 `git push`；不 force push。
- 如果 TRAE 能切代码模型，任务卡 A/B 的 Python 逻辑切到代码模型；M4 专注任务卡 C/D 的视觉与文案。
