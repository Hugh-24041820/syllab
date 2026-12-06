# from-campaign · 宣传效果图（campaign cards）

> 会话：TRAE `trae-campaign`（任务卡 E）· 2026-12-06 · 第二轮按用户 v2 + 修改意见重做。
> 只动 `docs/assets/campaign/**` 与本文件；未改 `docs/index.html`、`docs/assets/*.png`、`src/**`、`examples/**`、`tests/**`、`README.md`、`memory/**`、`handoff/to-*.md`；未执行 `git add/commit/push`，未执行 `just start/sync`。

## 做到哪

5 张全部完成（5/5），每张都有单文件 HTML + 1200×1600 PNG。**本轮以用户上传的 v2 HTML 为基线**（已覆盖第一版），并按修改意见做了第二轮调整。

## 文件清单

| 文件 | 说明 |
|---|---|
| `docs/assets/campaign/01-resources.html` / `.png` | 资料统一归档 |
| `docs/assets/campaign/02-one-command.html` / `.png` | 一条命令开一门课 |
| `docs/assets/campaign/03-check.html` / `.png` | 规范该由代码报错 |
| `docs/assets/campaign/04-notes-review.html` / `.png` | 笔记随手记，复习有清单 |
| `docs/assets/campaign/05-open-source.html` / `.png` | 0 依赖纯本地，整门课打包带走 |
| `docs/assets/campaign/shot-notes-crop.png` | 04 用：`docs/assets/notes-panel.png` 的笔记面板区域局部裁剪（510×440，未改原图） |
| `docs/assets/campaign/shot-status-crop.png` | 04 用：`docs/assets/status.png` 的终端面板局部裁剪（1202×484，未改原图） |

PNG 渲染命令：`msedge --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1200,1600 --screenshot=<name>.png file:///<name>.html`

## 本轮改了什么

1. **去掉标语句号**：5 张的 `h1` 与 `.sub` 末尾句号全部删除（其余说明文字未动）。
2. **04 截图放大**：原 `status.png` 在右栏只有 422px 宽、字完全看不清。改为从两张真实截图裁出局部放大图——笔记面板区 510×440、今日学习台终端 1202×484——分别按 450px 与 1056px 宽展示，图内文字可读；标题栏标注「局部放大」。
3. **04 底部空白**：原 v2 内容偏短、页脚 `margin-top:auto` 导致下方约 150px 空洞；改为「上图下宽」两行布局（笔记面板 + records 卡 / 今日学习台通栏），空白消除。
4. **01/02/03/05 底部空白**：统一按「放大核心展示区 15–20% + 标题与主图之间留白 48–52px」填充，没有用 `space-between` 硬扯。实测主图底到页脚线的间距：01 27px、02 31px、03 43px、04 31px、05 39px；内容最下沿 1531px（安全线 1536px），无溢出、无裁切。
5. **01 文件名对齐真实输出**：v2 里 `lessons/` 注释写成 `0002-示例.html · 0003-练习.html`，已改回 `init` 实跑的真实文件名 `0002-示例-待修.html · 0003-检索练习.html`。
6. 04 标题栏文字缩短并加 `white-space:nowrap`，避免在 450px 栏内折成两行。

## 每张的标题与核心证据

1. **01-resources** — 「告别零散文件夹，课程资料统一归档」
   证据：`init` 真实生成的工作区目录树（`MISSION.md` / `RESOURCES.md` / `records/0001-开课.md` 高亮）+ `RESOURCES.md` 资料溯源表。
2. **02-one-command** — 「一条命令，开一门课」
   证据：`uv run syllab init c51` 真实输出（共生成 14 个普通文件）+ `uv run syllab plan examples/c51-course` 真实课节计划表（0001/0002/0003 + 前置）。
3. **03-check** — 「提示词约束太弱，规范该由代码报错」
   证据：红绿状态寄存器（修前 exit 1 · 4 ERR / 修后 exit 0 · PASS）为主角 + 精简后的 `check examples/broken-course` 4 条真实错误。
4. **04-notes-review** — 「笔记随手记，复习有清单」
   证据：笔记面板局部放大图、今日学习台局部放大图、`records/0001-开课.md` 真实内容（学会了 / 卡点 / 下一步）。
5. **05-open-source** — 「0 依赖纯本地，整门课打包带走」
   证据：MIT / 0 个外部依赖 / 8 个命令 / 23 passed 四格参数条 + `examples/c51-course/site/` 真实导出树。

## 数字来源

- `8` 个命令、`5+1` 条规则、`4 个错误 / exit 1`、`0 错误 / exit 0`、`23 passed`、`73%` 覆盖率：README、`docs/index.html`、`handoff/STATE.md`。
- `14 个普通文件`：`uv run syllab init c51 --path <系统临时目录>` 实跑后递归计数。
- `plan` 输出：本次实跑 `uv run syllab plan examples/c51-course`。
- 为取真实 `init` 输出，在 `%TEMP%\syllab-campaign-tmp` 跑过一次 `init`，仓库内未新增文件；该临时目录可直接删除。

## 未验证 / 需要你确认

- **01 资料表是示意行**：v2 表格把模板 `RESOURCES.md` 里留空的「来源 / 类型」填成了具体值（课程大纲、实验平台、学习资料、PDF / 图片）。模板原文件这些格子是空的，若要严格对齐真实模板，需要改回空白或换成真实课程资料。
- 只在 Edge headless（1200×1600）渲染并自检，未在 Chrome / Firefox 复验；未做移动端检查。
- 字体用本地栈，渲染机实际落到 Microsoft YaHei + Cascadia Mono；换机器回退到其他字体时字宽会变，标题可能多折一行，需要复渲。
- 04 两张局部图是裁剪放大（非重绘），笔记面板裁剪区取自 1200×1400 原图的右下区域；如需展示整页课节，请另用 `docs/assets/notes-panel.png` 原图。
- 未做演示视频、未改帖子、未动 `docs/初赛帖-v2.md`。

## 需要 Hermes 做什么

1. 复渲核对（可选）：用上面的命令重出 5 张 PNG；如换渲染机请复看标题是否仍为 1–2 行。
2. 决定帖子效果图取舍：`docs/初赛帖-v2.md` 目前 4 张效果图为 `terminal.png` / `lesson.png` / `status.png` / `notes-panel.png`；建议用 `campaign/03-check.png` 替换 `terminal.png`（同主题、字更大），或把 5 张 campaign 作为补充图。替换前请同步改帖子里的图片路径与图注。
3. 若要提交，请自行 `git add docs/assets/campaign handoff/from-campaign.md` 并提交（本次未提交）。
