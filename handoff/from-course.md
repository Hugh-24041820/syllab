# TRAE 会话 B（trae-course）交接

## 2026-12-06 · 任务卡 B · 第 0001 课完成

### 本步改动

- 新增 `examples/c51-course/lessons/0001-定时器中断与LED跑马灯.html`。
- 新增共用资源 `examples/c51-course/assets/lesson.css`、`lesson.js`。
- 复制外部参考组件 `calc51.js`、`calc51.css` 到课程 assets；来源为 `D:\文档\单片机学习\03-教学\assets\`，未修改组件内容。
- 更新 `notes-panel.js`：若页面存在 `.notes-panel`，将笔记按钮与抽屉挂载到该区域。
- 删除旧占位课 `0001-课程导览.html`、`0002-示例-待修.html`、`0003-检索练习.html`。

### 验证命令与真实结果

1. `uv run syllab check examples/c51-course`
   - 首次退出码 1：旧 `0001-课程导览.html` 未删除，报告“共 2 课：1 个错误，课号不连续，期望 0002”。
   - 删除旧占位课后重跑，退出码 0。
   - 关键输出：`共 1 课：0 个错误，0 个提醒。`

### 第 0001 课验收点

- T0 方式 1、20 ms、11.0592 MHz 初值 0xB800；`interrupt 1`；25 次中断换灯。
- 8 位 LED、时间轴、代码行联动、延时滑块与 calc51 初值计算器。
- 3 道 quiz，正确答案位置分别为 B / C / A。
- 已挂载 `.notes-panel`，含术语表链接与章节页码来源。

### 未验证

- 本步尚未做浏览器截图、移动端与打印实测；留待三课完成后统一验证。

## 2026-12-06 · 任务卡 B · 第 0002 课完成

### 本步改动

- 新增 `examples/c51-course/lessons/0002-六位数码管动态扫描.html`。
- 复制外部参考组件 `seg7.js`、`seg7.css` 到课程 assets；来源为 `D:\文档\单片机学习\03-教学\assets\`，未修改组件内容。

### 验证命令与真实结果

- `uv run syllab check examples/c51-course`
- 退出码 0。
- 关键输出：`共 2 课：0 个错误，0 个提醒。`

### 第 0002 课验收点

- 前置仅引用第 0001 课的 10 ms 节拍。
- 讲清 `sbit`、P0 上拉、0x3F/0xC0 极性、位码、消隐与鬼影。
- 六位扫描步进器、扫描频率滑块、000000→000009 计数器、段码解码器、扫描延时计算器。
- 3 道 quiz，正确答案位置分别为 B / C / A。
- 已挂载 `.notes-panel`，含术语表链接与章节页码来源。

### 未验证

- 本步尚未做浏览器截图、移动端与打印实测；留待三课完成后统一验证。

## 2026-12-06 · 任务卡 B · 第 0003 课完成

### 本步改动

- 新增 `examples/c51-course/lessons/0003-串口方式1与帧格式.html`。
- 更新 `lesson.js`：UART 波特率变化时同步刷新 12 MHz 的最近 TH1。

### 验证命令与真实结果

- `uv run syllab check examples/c51-course`
- 退出码 0。
- 关键输出：`共 3 课：0 个错误，0 个提醒。`

### 第 0003 课验收点

- 前置仅引用第 0001 课的定时器基础。
- 讲清 SCON、SBUF、TI/RI、T1 方式 2、1+8+1 帧格式与低位先行。
- 实验为 11.0592 MHz、SCON=0x50、TH1=0xFD、9600 bit/s 收发回显。
- UART 位时序动画、波特率滑块、11.0592 MHz 与 12 MHz 误差对比。
- 3 道 quiz，正确答案位置分别为 B / C / B。
- 已挂载 `.notes-panel`，含术语表链接与章节页码来源。

### 未验证

- 本步尚未做浏览器截图、移动端与打印实测；留待三课完成后统一验证。

## 2026-12-06 · 任务卡 B · 坏样例完成

### 本步改动

- 新增 `examples/broken-course/lessons/0001-待修.html`。
- 故意保留四类问题：`$...$` 公式、完全缺少笔记面板、零 quiz（少于 3 个）、前向引用第 0005 课。

### 验证命令与真实结果

- `uv run syllab check examples/broken-course`
- 退出码 1（符合预期）。
- 关键输出：`共 1 课：4 个错误，0 个提醒。`
- 四条错误分别为 R1 公式残留、R2 笔记面板、R3 练习、R5 前向引用。

### 未验证

- 本步尚未做浏览器截图、移动端与打印实测；留待三课完成后统一验证。

## 2026-12-06 · 任务卡 B · 收工总结

### 做到哪

任务卡 B 已完成：`examples/c51-course` 为 3 课真实 C51 课程；`examples/broken-course` 为 1 课、恰好 4 个错误的 check 演示样例。未执行 `git add/commit/push`，未切分支，未执行 `just start/sync`。

### 改了哪些文件

- 课程正文：`examples/c51-course/lessons/0001-定时器中断与LED跑马灯.html`、`0002-六位数码管动态扫描.html`、`0003-串口方式1与帧格式.html`。
- 课程资源：`examples/c51-course/assets/lesson.css`、`lesson.js`、`calc51.css/js`、`seg7.css/js`、`notes-panel.js`。
- 课程说明：`MISSION.md`、`RESOURCES.md`、`syllabus.md`、`reference/glossary.md`。
- 坏样例：`examples/broken-course/lessons/0001-待修.html`。
- 视频截图：`examples/c51-course/screenshots/0001-1920x1080.png`、`0002-1920x1080.png`、`0003-1920x1080.png`。
- 删除旧占位课与旧开课记录；本交接文件为 `handoff/from-course.md`。

### 最终验证命令 + 退出码 + 关键输出

1. `uv run syllab check examples/c51-course`
   - 退出码 0；`共 3 课：0 个错误，0 个提醒。`
2. `uv run syllab check examples/broken-course`
   - 退出码 1（预期）；`共 1 课：4 个错误，0 个提醒。`
3. `uv run syllab export examples/c51-course`
   - 退出码 0；输出目录为 `examples/c51-course/site/`。
4. `uv run syllab --help`
   - 退出码 0；列出 `init/plan/check/status/export/lesson/notes/review`。
5. `node --check examples/c51-course/assets/lesson.js`
   - 退出码 0；`lesson.js syntax: OK`。
6. 逐课静态断言（`uv run python -`）
   - 退出码 0；三课均 `quiz=3 notes=1 latex=False external=False`。
7. 真实浏览器交互验证（本地导出站）
   - 0001：滑块从 20 ms 改为 60 ms，LED/时间轴更新；quiz 正确反馈只写入本题。
   - 0002：六位扫描步进、20 ms/位慢扫提示、计数器单步 +1、quiz 反馈均通过。
   - 0003：10 位 UART 帧、发送/接收完成日志、波特率滑块上限 28800 bit/s、quiz 反馈均通过。
   - 三课控制台均为空错误列表。
8. 390 px 响应式验证（同源 iframe 实测）
   - 三课 `innerWidth=390`、`scrollWidth=375`、`bodyScrollWidth=375`；375 为 15 px 滚动条占位，无水平溢出。
9. 截图
   - 浏览器原生截图物理尺寸 1920×1264，裁去下方 184 px，得到三张 1920×1080 PNG；已抽查 0001/0002，无空白或拉伸。

### 浏览器实测中发现并修复的问题

- `lesson.js` 选择器辅助函数参数顺序兼容不完整，导致 quiz 反馈串题；已修正作用域归一化。
- 0002 计数器位于扫描卡外部，初始化根节点过窄；已改为整个实验 section。
- UART 波特率计算在 115200 边界返回空值；滑块上限已修正为当前 T1 方式 2/SMOD=0 配置可实现的 28800 bit/s，并改用 floor/ceil 最近重装值。
- 修复后重新导出并回归三课交互，控制台无错误。

### 未验证 / 没做

- 打印样式已静态核对：存在 `@page`、`break-inside: avoid`、打印隐藏控制项与代码换行；未生成 PDF 或连接实体打印机验证。
- 未做真实实验台电气测量；页面中的扫描、UART 动画是教学模型，不是电气仿真。
- Edge/Chrome 无头截图命令在本机返回退出码 13，未采用；最终截图来自浏览器工具原生 1920 px 物理像素截图。

### 需要 Hermes 或其他会话做什么

- 直接使用 `examples/c51-course/screenshots/` 三张 1920×1080 PNG 作为视频素材。
- 集成时保留 `examples/broken-course`，不要把它合并进好样例。
- 若后续修改 `src/syllab/cli.py` 的导出行为，请重跑本交接中的三条验收命令。
- 本会话没有修改 `docs/**`、`src/**`、`tests/**`、`memory/**` 或 `handoff/to-*.md`。

## 2026-12-06 15:10 · Hermes 集成检查

- `uv run syllab check examples/c51-course`：0 errors，exit 0。
- `uv run syllab check examples/broken-course`：4 errors，exit 1。
- 三张 1920×1080 截图已核对尺寸与画面，可用于视频素材。
- `plan` / `lesson` 原先只解析列表式 `syllabus.md`，已由 Hermes 兼容表格写法；本课程无需改格式。
- 已知边界：示例课节用 `examples/c51-course/assets/lesson.css + lesson.js`，与模板 v2 的 `lesson.css + quiz.js` 是两套；D 在 README 里分开写。
