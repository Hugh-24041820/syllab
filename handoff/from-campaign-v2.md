# 交接单 · F 会话（trae-campaign-v2）

## 2026-12-06 · 产品宣传图 v2（5 张 1600×900）

**完成 5 张**，全部 1600×900，Edge headless 渲染，HTML + PNG 成对交付。旧 `docs/assets/campaign/**`、brand、docs/index.html、现有 `docs/assets/*.png`、`src/**`、`examples/**`、README、memory、handoff/to-*.md 均未改动；未 `git add/commit/push`，未 `just start/sync`（按任务卡）。

### 文件清单（`docs/assets/campaign-v2/`）

| 文件 | 说明 |
|---|---|
| `01-resources.html` / `.png` | 资料统一归档 |
| `02-one-command.html` / `.png` | 一条命令开一门课 |
| `03-check.html` / `.png` | 规范由代码报错 |
| `04-selection.html` / `.png` | 选中那句话就地记问题 |
| `05-open-source.html` / `.png` | 0 依赖纯本地 |
| `shot-site-index.png` | 05 的缩略图素材：本次用 Edge headless 渲染 `examples/c51-course/site/index.html`（1200×800），仓库里原本没有 |

### 每张的标题 / 证据

| # | H1（原标语，未改字） | 主图证据来源 | 3 个功能点 | 底部胶囊 |
|---|---|---|---|---|
| 01 | 告别零散文件夹，课程资料统一归档 | `examples/c51-course/` 真实目录树（9 行，文件名照实）+ `RESOURCES.md` 真实 4 行：课件 第 4 章 p103–106 / 教材 6.1.2、6.2.1、6.3.1 / `lab-01-marquee/main.c` / `03-教学/assets/seg7.js` | 来源可追溯 / 换 AI 接着教 / 普通文件 | RESOURCES.md / MISSION.md / records/ |
| 02 | 一条命令，开一门课 | 本次实跑 `uv run syllab init c51`（exit 0）与 `uv run syllab plan examples/c51-course`（exit 0）的真实输出；`14 files` 为实跑后统计 | 建目录 / 排前置 / 落成文件 | 8 commands / 14 files / 0 setup |
| 03 | 提示词约束太弱，规范该由代码报错 | `docs/assets/terminal.png` 像素级裁切（before 面板 x22–790 y22–380、after 面板 x809–1577 y22–205，坐标按像素扫描确定）+ 红/绿状态卡 | 公式残留 / 缺练习 / 前向引用 | 4 ERR → 0 / exit 1 → 0 / 5 rules |
| 04 | 选中那句话，就地记问题 | `selection-note.png`（高亮 x240–1000 y213–275、「记下这句」x581–654 y280–309）+ `selection-quote.png`（抽屉 x1219–1577 y658–918） | 选中即记 / 原文跟随 / 复习有清单 | 不用跳页面 / 不用复述 / localStorage |
| 05 | 0 依赖纯本地，整门课打包带走 | `examples/c51-course/site/` 真实导出树（index.html + 3 课 + 8 个 assets）+ `shot-site-index.png` | MIT / 0 CDN / export 带走 | 8 commands / 23 tests / 73% |

### 口径处理（按 README「限制」段改过措辞）

- 01 的 `notes/` 说明写成「`syllab notes` 汇总 `.notes/*.jsonl`」，没写「笔记面板写入」——页面笔记只在 localStorage，不会自动汇总。
- 04 的第三个功能点写成「笔记存在浏览器 localStorage，复习时逐条回看」，并在图上写明「只记录问题与原文；答疑由你选的 agent 接手」，没有出现「AI 随时答疑」。
- 01 的课节文件名用完整真实名（`0001-定时器中断与LED跑马灯.html`），没有缩写。

### 未验证项

1. 5 张只做了 Edge headless 渲染 + 逐张看图核对（标题 ≤2 行、无溢出、截图完整），**没有**在真实浏览器窗口里按 100% 缩放人工复核。
2. 02 的 init 输出里路径是本次实跑的真实临时路径 `C:\Users\16535\AppData\Local\Temp\f\c51-course`（`init` 总是打印绝对路径，换成相对路径也会被解析成绝对）。路径里带 Windows 用户名，是否可接受需要确认。
3. 02 的 Rich 面板与表格**边框用 CSS 画**，单元格文字逐字取自真实输出。原因：Consolas / 微软雅黑的 CJK 宽度不是 2:1，直接放 box-drawing 字符会错位。文字内容与实跑一致，边框字符不是原样。
4. 03 / 04 的截图是 CSS 裁切现有 PNG，没有重新截图；裁切坐标按像素扫描确定，未做亚像素核对。
5. 05 的缩略图是本次新渲染的，不是仓库既有素材；只确认了渲染结果可读，没有核对导出站与源课节页的链接可用性。
6. 未跑测试、未跑 `just sync`（任务卡要求不跑），所以这批图没有 ledger 记录。

### 需要 Hermes 做什么

1. 核对 5 张的事实口径，重点：02 的 `14 files` / `0 setup`、03 的 `5 rules` 与「4 个错误」、04 的 localStorage 边界、05 的 `0 CDN` / `MIT` / `23 tests` / `73%`。
2. 决定 02 里的临时路径是否要换成更中性的路径（要换需重跑 `init`，我再改 HTML）。
3. 若这 5 张要进初赛帖 v2 的效果图列表，给出顺序、图注文案，以及是否替换现有 4 张（terminal / lesson / status / notes-panel）。
4. 05 的 `shot-site-index.png` 要不要留在仓库里（23 KB，目前在 `campaign-v2/` 内）。

## 2026-12-06 · 版式修订（03 / 04 加层次）

用户要求：03 右侧截图窗口加圆角矩形元素组合；04 两张截图窗口在不遮挡主要内容的前提下重叠一部分。已改并重新渲染，仍为 1600×900。

- **03**：截图窗口背后加两层错位圆角矩形（浅绿 `#DCE8E0` 一层、沉金描边白底一层），向左下各偏移 14px / 28px，与窗口同尺寸，形成叠卡；状态卡宽度 216 → 208，间距 24 → 32，整体仍在右栏 880px 内。截图内容与裁切坐标未变。
- **04**：笔记面板窗口改为绝对定位，压在课节页窗口右下角，垂直重叠 40px、水平从 x470 起；课节页裁切左缘 150 → 200，使「记下这句」按钮与下层窗口左缘留出约 26px 间距。核对结果：高亮句（显示 y110–171）与按钮（显示 x372–444、y176–204）均未被遮挡，重叠区只压到下一节「结论先行」框的上沿。说明文字移到左下（宽 446px），与下层窗口留 24px 间距。
- 未改动：01 / 02 / 05，以及 5 张的文案、标语、胶囊、证据来源。
- 仍未验证：真实浏览器 100% 缩放人工复核（与上一条相同）。

## Hermes 集成处理（2026-12-06 21:00）

- **02 路径已换成中性路径**：重新在 `D:\courses` 实跑 `uv run syllab init c51`，输出为 `D:\courses\c51-course`；HTML 已改并重渲 1600×900，不再出现用户名或 Temp。旧 `D:\courses` 已删除。
- **02 的 CSS 画框保留**：CJK 在 Consolas/雅黑下不是 2:1，直接放 box-drawing 字符会错位；用 CSS 画框、文字逐字来自真实输出，是正确取舍。已在图上保留真实命令与输出。
- **01 / 03 / 04 / 05 事实口径通过**：01 资料行来自真实 `RESOURCES.md`；04 只写“记录问题与原文，答疑由 agent 接手”；05 数字 8 commands / 23 tests / 73% / 0 CDN 与 README 一致。
- **5 张全部作为初赛帖 v2 候选效果图**；顺序 01→02→03→04→05，待帖子文案定稿后接入。
- **02 的 `0 setup` 改为 `0 cloud`**：`uv sync` 仍需一次安装，写“0 setup”会被现场问穿；`0 cloud` 指不依赖云端/数据库，符合实际。已重渲。
- **未提交**：`docs/assets/campaign-v2/**` 与 `handoff/from-campaign-v2.md` 仍由 Hermes 统一提交。
