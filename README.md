# 课谱 Syllab

> 一条命令，开一门课。

![CI](https://github.com/Hugh-24041820/syllab/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

课谱给「用 AI 学工科课程」的人一个课程工作区：CLI 管状态，AI 管内容，HTML 管呈现。教学规范不只写在文档里，而是写成会报错的命令。

## 它解决什么

- AI 讲完就丢：资料散在课件、教材、聊天记录里，没有一处是完整的一门课。
- 换一个 AI 就要重讲：笔记、错题、学习记录留在聊天窗口里，带不走。
- 课件质量靠人肉看：公式残留、缺练习、引用了还没学到的课，没人拦。

## 快速开始

```bash
uv sync --python 3.11 --extra dev
uv run syllab --help
uv run syllab init c51                    # 在当前目录生成 ./c51-course
uv run syllab check examples/c51-course   # 检查仓库里的真实 C51 样例
```

`init` 接受 `--path` 指定父目录；工作区目录名固定为 `<名字>-course`。

## 命令

v0.1 里占位的 `plan` / `lesson` / `notes` / `review` 已全部实现，v2 没有占位命令。

| 命令 | 作用 | v2 状态 |
|---|---|---|
| `init` | 建立课程工作区：目标、资料、课节、记录、模板 | 可运行 |
| `plan` | 按依赖顺序列出课节与前置，支持 `--json` | 可运行 |
| `lesson` | 输出一课的生成提示词与验收标准，不写文件 | 可运行 |
| `check` | 五条确定性规则 + 一条提醒，不调用模型 | 可运行 |
| `notes` | 按课号汇总 `.notes/*.jsonl`（不存在时回退 `notes/`），支持 `--json` | 可运行 |
| `review` | 按「学会了 / 卡点 / 下一步」生成 `review.md` | 可运行 |
| `status` | 一屏学习台：进度、下一课、最近记录 | 可运行 |
| `export` | 导出静态课程站到 `<工作区>/site/` | 可运行 |

退出码：0 成功，1 有错误，2 用法错误。

验证来源：`--help` / `check` / `plan` / `notes` / `status` / `init` / `lesson` / `review` / `export` 均已实跑；`init` 的模板工作区含故意留错的 `0002` 课，`check` 会报 4 个错误，属于演示设计。

## check 的五条规则

规则名与说明取自实际输出（`src/syllab/cli.py`）。

| 规则 | 级别 | 它拦什么 | 怎么修 |
|---|---|---|---|
| R1 公式残留 | 错误 | 正文里有 `$...$` LaTeX 源码，纯文件打开不会渲染 | 用原生 `<var>` / `<sub>` / `<sup>` 加公式盒 |
| R2 笔记面板 | 错误 | 缺少 `notes-panel.css` / `notes-panel.js` | 引入 `../assets/notes-panel.css` 与 `notes-panel.js` |
| R3 练习 | 错误 | 没有 `.quiz` 练习块 | 补练习块 |
| R4 课号 | 错误 | 文件名必须是 `NNNN-*.html`；课号不连续（期望 0001、0002…） | 按依赖顺序连续编号 |
| R5 前向引用 | 错误 | 引用了课号更大的那一课，学生还没学到 | 改成引用更低课号 |
| 前置清单 | 提醒 | 没有写「前置概念」 | 开头补前置清单，只引用更低课号 |

有错误时逐条列出并以退出码 1 结束；全部通过时打印「全部通过：没有发现规范问题。」

## 真实样例：3 课 C51

`examples/c51-course`，每课一个 HTML，含 3 道练习、笔记面板（可选中课节句子、带上原文记笔记）、术语表与章节页码来源，只用本地 CSS / JS。

| 课号 | 主题 | 一句话 |
|---|---|---|
| 0001 | 定时器中断与 LED 跑马灯 | T0 方式 1、20 ms、11.0592 MHz 初值 0xB800，25 次中断换灯；配时间轴、延时滑块与初值计算器 |
| 0002 | 六位数码管动态扫描 | 讲清 `sbit`、P0 上拉、0x3F/0xC0 极性、位码、消隐与鬼影；配扫描步进器与扫描频率滑块 |
| 0003 | 串口方式 1 与帧格式 | SCON=0x50、TH1=0xFD、9600 bit/s 收发回显；配 1+8+1 位时序动画与 11.0592 / 12 MHz 误差对比 |

`uv run syllab plan examples/c51-course` 的实际输出：

```text
          课节计划 · c51-course
┌──────┬─────────────────────────┬──────┐
│ 课号 │ 主题                    │ 前置 │
├──────┼─────────────────────────┼──────┤
│ 0001 │ 定时器中断与 LED 跑马灯 │ —    │
│ 0002 │ 六位数码管动态扫描      │ 0001 │
│ 0003 │ 串口方式 1 与帧格式     │ 0001 │
└──────┴─────────────────────────┴──────┘
```

三张 1920×1080 课节截图在 `examples/c51-course/screenshots/`。

## before / after

坏样例 `examples/broken-course`（1 课，故意留 4 个错误）：

```text
$ uv run syllab check examples/broken-course
0001-待修.html  R1 公式残留  错误  正文里有 $...$ LaTeX 源码，纯文件打开不会渲染
0001-待修.html  R2 笔记面板  错误  缺少 notes-panel.css / notes-panel.js
0001-待修.html  R3 练习      错误  没有 .quiz 练习块
0001-待修.html  R5 前向引用  错误  引用了第 0005 课，学生还没学到
共 1 课：4 个错误，0 个提醒。
有错误，先修完再继续。
# 退出码 1
```

修好之后（`examples/c51-course`，3 课）：

```text
$ uv run syllab check examples/c51-course
全部通过：没有发现规范问题。
共 3 课：0 个错误，0 个提醒。
# 退出码 0
```

## 现在做到哪

- 8 个命令全部可运行；`check` 对坏样例报 4 个错误、退出码 1，对好样例 0 错误 0 提醒、退出码 0。
- 真实 C51 三课 + 一份坏样例；课节模板 v2（结论先行、图先于式、公式盒、练习、现象→根因→修法、来源、打印样式）。
- 工程化：`uv` 锁文件、ruff、pytest-cov、pre-commit、GitHub Actions CI（ruff + format check + pytest）。
- 测试：`uv run pytest -q` 23 passed，覆盖率 73%（2026-12-06 集成记录）。

## 限制

- **不接 LLM API**：`lesson` 只打印提示词，内容由 agent 写；`check` 不调用模型。
- **笔记不落盘到 CLI**：课节页的笔记面板存在浏览器 localStorage；`syllab notes` 读 `.notes/*.jsonl`，页面笔记不会自动汇总过来。
- **只有一门样例**：目前只有 C51 三课；五条规则是通用的，还没按课程扩展。R3 只判断有没有 `.quiz` 块，不判题量与答案分布。
- **模板与示例是两套课节样式**：`src/syllab/templates/course` 用 `lesson.css + quiz.js`；`examples/c51-course` 用 `lesson.css + lesson.js`。示例课程尚未套用模板 v2。
- **演示站已更新**：落地页已换真实 C51 截图与 before/after 终端图；v2 不排演示视频。
- **页面动画是教学模型**：扫描、串口时序不是电气仿真，未做实验台实测；打印样式只验到 A4 页数，未做视觉核对。

## Roadmap

### v2.1（TO DO，不阻塞提交）

- **`syllab import`**：把任意格式的文件复制进 `resources/`，并自动追加 `RESOURCES.md` 一行（资料 / 来源 / 用途 / 使用方式）；仍不做格式解析。
- **本机资料工具链**：把 Hermes 已有的 PDF/PPT/OCR/音频转写流程接成可选适配器；课谱负责归档和来源，解析交给工具。
- **规则包 v2**：按课程扩展 `check`，不只五条通用规则。

### v3（TO DO / 决赛扩充）

- **teach-like 模式**：面向“想学什么就学什么”，先做 mission 摸底问答，再做资源检索与筛选（一手来源、作者可信度、年份、练习/社区），最后排课。
- **资料不足时的降级路径**：没有现成课程材料时，先问清目标与已有基础，再去找高质量资源；不假装有教材。
- **多课程样例**：信号与系统、数据结构等。

### 其他

- LLM 适配：配置 API 后可直连，仍不绑某一家模型。
- TUI：`status` 之外的单屏视图。
- PyPI 发布。

## 目录

```text
src/syllab/                   CLI 源码；一个命令一个模块
src/syllab/templates/course/  init 复制到新工作区的课程模板（v2）
examples/c51-course/          3 课真实 C51 样例
examples/broken-course/       check 演示用坏样例（4 个错误是故意的）
docs/                         产品文档 + GitHub Pages 演示站
docs/演示脚本.md              45–60 秒 / 90 秒演示分镜
docs/assets/                  海报、效果图、截图
tests/                        pytest
handoff/                      两个 Agent 的交接单
memory/                       跨会话记忆三件套
```

## 开发

```bash
uv sync --python 3.11 --extra dev
uv run pre-commit install --hook-type pre-commit --hook-type pre-push
just check                 # ruff + pytest
just sync trae "任务名"     # 跑 pytest 并写入 handoff/STATE.md
```

- 两个 Agent 的同步协议：`handoff/PROTOCOL.md`。
- CI：GitHub Actions 跑 ruff + format check + pytest；`main` 必须绿。
- 不要用全局 `python3`；统一 `uv run`。

## 链接

- GitHub：<https://github.com/Hugh-24041820/syllab>
- 演示站（持续更新）：<https://hugh-24041820.github.io/syllab/>
- 60 秒宣传片：<https://hugh-24041820.github.io/syllab/#video>
- 社区帖：<https://forum.trae.cn/t/topic/609348>
- 青空计划作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
- 赛事：青空计划 · 系统赛道

## 许可

MIT
