# 交接 · 会话 C（trae-visual）· 任务卡 C

日期：2026-12-06
状态：已完成，停在「已完成」，未提交（未执行 git add/commit/push，未执行 just start/sync）。

## 1. 做到哪

任务卡 C 三块都做完：

1. **课节模板 v2**：eyebrow → h1 → 「学完能做什么」→ keypoint 结论 → SVG → 公式盒（原生 `<var>/<sub>/<sup>`）→ quiz → 现象/根因/修法 → 来源。修 `[hidden]{display:none!important}`；加 `@page` + `break-inside: avoid`；1440 / 390 不横向滚动；正文 16px（移动端 15px）；只用本地资源。
2. **落地页 v2**：`docs/index.html` 改成「证据仪表盘 + 元件丝印」融合版，首屏一句话 + 一条命令 + 一张课节截图，下面讲证据 / check 规则 / 路线 / 截图 / 现状。旧「深蓝渐变 + 居中终端 + 三张功能卡」已删。
3. **两套海报**（都做了，1200×1600）：`poster-silkscreen.html`（阻焊绿 / 金丝印 / 白色引脚编号 / DIP-40 + 位域条）、`poster-redgreen.html`（左坏课红标注、右修好全绿 + 规则条）。`docs/assets/poster.html` 未动。

## 2. 改了 / 新建的文件

新建：

- `src/syllab/templates/course/assets/lesson.css`（课节 v2 样式：器件手册风、公式盒、quiz、pit 表、打印、响应式）
- `src/syllab/templates/course/assets/quiz.js`（点选即时反馈，~60 行，无依赖）
- `docs/assets/poster-silkscreen.html`
- `docs/assets/poster-redgreen.html`
- `handoff/from-visual.md`（本文件）

改写：

- `src/syllab/templates/course/lessons/0001-课程导览.html`（v2 结构）
- `src/syllab/templates/course/lessons/0003-检索练习.html`（v2 结构，3 个 quiz）
- `src/syllab/templates/course/lessons/0002-示例-待修.html`（接新样式，**保留 4 个故意错误**：LaTeX 残留、缺笔记面板、无 quiz、前向引用第 0005 课）
- `src/syllab/templates/course/assets/notes-panel.css`（色板对齐 v2、`[hidden]` 修复、focus-visible、打印隐藏）
- `src/syllab/templates/course/assets/notes-panel.js`（加 `lesson` 字段、aria-expanded、Esc 关闭）
- `docs/index.html`

没碰：`examples/**`、`src/syllab/cli.py`、`tests/**`、`README.md`、`docs/assets/*.png`、`docs/assets/poster.html`。

## 3. 真实命令输出（验证）

```text
$ uv run syllab init demo --path <tmp>
$ uv run syllab check <tmp>/demo-course
0002-示例-待修.html  R1 公式残留   错误  正文里有 $...$ LaTeX 源码，纯文件打开不会渲染
0002-示例-待修.html  R2 笔记面板   错误  缺少 notes-panel.css / notes-panel.js
0002-示例-待修.html  R3 练习       错误  没有 .quiz 练习块
0002-示例-待修.html  R5 前向引用   错误  引用了第 0005 课，学生还没学到
共 3 课：4 个错误，0 个提醒。        exit 1
```

0001、0003 没有任何规则行。去掉坏课、课号连续后：

```text
$ uv run syllab check <tmp>/green-course
全部通过：没有发现规范问题。
共 2 课：0 个错误，0 个提醒。        exit 0
```

`uv run syllab --help` 列出 8 个命令；`plan` / `status` / `notes` / `review` / `lesson` / `export` 在同一模板工作区全部跑通，`export` 产出的 `site/` 含 `lesson.css`、`quiz.js`、`notes-panel.css/js`。

## 4. 浏览器检查结果

Edge headless 截图（1440 / 390 / 1200×1600），截图在 `%TEMP%\syllab-visual-shots\`：

- `lesson-1440.png` / `lesson-390.png` / `lesson1-390-tall.png` / `lesson3-1440.png` / `lesson3-390.png`：结构完整，390px 下「现象/根因/修法」表堆叠成卡片，SVG 与公式盒可读，无右侧裁切。
- `index-1440.png` / `index-390.png`：首屏命令 + 截图 + 按钮正常，仪表盘 / 寄存器 / 规则表 / 路线 / 截图 / 现状依次排开。
- `poster-a2.png` / `poster-b3.png`：两套海报内容都落在 1200×1600 内（第一版 DIP 引脚与封装错位、海报 B 页脚溢出，已修）。

浏览器自动化（`http://localhost:8765`，本地静态服务）：

- 0001 课节页：点 Q1 正确选项出现「答对了」；点 Q2 错误选项出现「答错了」，正确选项拿到 `opt correct`（绿框 + 浅绿底）；`scrollWidth === clientWidth`（945），无横向滚动条。
- `docs/index.html`：首屏命令文本存在，`assets/lesson.png` 已加载（naturalWidth 1200）；`scrollWidth === clientWidth`（584），无横向滚动条；`#evidence` 内含「4 个错误」「exit 1」。

打印：`msedge --headless --print-to-pdf` 生成 4 页 A4（`/MediaBox [0 0 594.96 841.92]`），`@page` 生效、内容按页流动。

## 5. 未验证 / 没做

- 打印版式只验到 PDF 页数与纸张尺寸，**没有做视觉核对**（headless 渲染不出 PDF 预览）。
- 390px 只做了截图目视 + 584px 视口的 `scrollWidth` 断言，没有在真 390px 视口上断言 `scrollWidth`。
- 笔记面板只验证了 DOM 注入与样式，没点「笔记」验证 localStorage 写入。
- 落地页三张图仍是旧占位图，已在页面上标「待替换 / 截图待替换」。
- 落地页「现状」里的「待替换」三条依赖会话 B 的三课与视频，尚未更新。
- 课节页的 `prefers-reduced-motion`、`prefers-color-scheme` 未做额外适配（只有浅色一套）。

## 6. 需要 Hermes 做什么

1. **渲染两张海报 PNG**（1200×1600），两套都留，等用户选：
   `msedge --headless=new --disable-gpu --hide-scrollbars --window-size=1200,1600 --screenshot=<out>.png file:///<repo>/docs/assets/poster-silkscreen.html`（`poster-redgreen.html` 同理）。
2. **替换落地页三张占位图**：首屏 `assets/lesson.png` → 真实 C51 课节 1440px 截图；`assets/terminal.png` → check before/after 终端截图；`assets/status.png` → 学习台截图。换完删掉角标（class `todo`）。
3. **更新「现状」区块**：B 的三课、演示视频落地后，把「待替换」三条改成已完成。
4. **课节结构对齐**：如果 v2 结构通过评审，`examples/**` 的课节需要照同一结构写，并引入 `assets/lesson.css` + `assets/quiz.js`（`export` 会自动带上）。
5. **不要修 `lessons/0002-示例-待修.html`**：它是 `check` 演示用的坏课，4 个错误是故意的。

## 2026-12-06 15:10 · Hermes 集成检查

- 两套海报已用 Edge 按 1200×1600 渲染并目视检查：内容完整、无溢出；丝印版更像数据手册，红绿版对比清楚。最终 PNG 由 Hermes 生成，D 不要改 `docs/assets/*.png`。
- `docs/index.html` 仍有 `截图待替换` / `待 Hermes` 占位；Hermes 会在 D 之后替换真实截图，D 不要改 `docs/index.html`。
- 模板与 `examples/**` 目前是两套课节样式（模板用 `lesson.css + quiz.js`，示例用 `lesson.css + lesson.js`）；D 在 README 里分开写“模板”和“示例课程”，不要声称示例已套用模板 v2。
- 笔记面板目前是 localStorage；`syllab notes` 读 `.notes/*.jsonl`，D 不要写“页面笔记自动汇总到 CLI”。

## 2026-12-06 15:50 · Hermes 集成完成

- 已用真实 C51 第 0001 课生成 `docs/assets/lesson.png`（1200×1400），并生成 `terminal.png`（before/after，1600×900）与 `status.png`（1600×900）。
- 已渲染 `poster-silkscreen.png` / `poster-redgreen.png`（1200×1600），两套都保留。
- `docs/index.html` 的“截图待替换 / 待 Hermes”占位已清掉，证据仪表盘改成 `examples/broken-course` vs `examples/c51-course`；三张截图已替换。
- 仍保留的边界：模板与示例是两套课节样式；笔记 localStorage；演示视频待补。
