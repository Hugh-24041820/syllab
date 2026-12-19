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

## 快速上手（零基础 · 复制粘贴，5 分钟在浏览器里看到课程站）

> 没碰过命令行 / 没用过 CLI·TUI？先看零基础版教程 [`docs/quickstart.md`](docs/quickstart.md)：先解释终端是什么、怎么打开、每一步会看到什么、出错怎么办。下面是最短路径。

**🙋 不想在自己电脑上装任何东西（免搭建环境，云里跑）**：点下面的徽章，用浏览器里的 VS Code 打开（GitHub Codespaces，首次约 1–2 分钟建环境，已装好课谱）；在底部终端里直接粘第 2 块那 4 行命令即可，端口 8765 会自动转发，点「在浏览器中打开」就看到课程页。

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Hugh-24041820/syllab?quickstart=1)

### 在自己电脑上跑（Windows · 打开 PowerShell，整块复制粘贴）

**第 1 块 · 装课谱 + 拿测试资料（只需做一次，约 2–3 分钟）**
`uv` 会自动下载并管理 Python，不用自己装 Python / 配环境变量。

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
Invoke-WebRequest "https://github.com/Hugh-24041820/syllab/archive/refs/heads/main.zip" -OutFile syllab.zip
Expand-Archive syllab.zip -DestinationPath .
cd syllab-main
uv tool install . --with pymupdf --with python-pptx --with python-docx
```

**第 2 块 · 全流程：建课 → 导入资料 → 检查 → 起本地服务（每次演示都贴这块）**

```powershell
syllab init c51 --path .
syllab import examples/quickstart-raw --workspace c51-course
syllab check c51-course
syllab serve --workspace c51-course
```

最后一行会打印 `课谱 · 笔记服务已启动：http://127.0.0.1:8765/` —— **用浏览器打开 <http://127.0.0.1:8765/>**，就是课谱生成的课程页（3 节课 + 划词记笔记面板）；看完在终端按 `Ctrl+C` 停止服务。

### macOS / Linux（打开「终端」，整块复制粘贴）

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
curl -L "https://github.com/Hugh-24041820/syllab/archive/refs/heads/main.zip" -o syllab.zip && unzip -q syllab.zip
cd syllab-main
uv tool install . --with pymupdf --with python-pptx --with python-docx
syllab init c51 --path .
syllab import examples/quickstart-raw --workspace c51-course
syllab check c51-course
syllab serve --workspace c51-course
```

（Linux 没有 `unzip` 就把第 3 行换成 `git clone https://github.com/Hugh-24041820/syllab && cd syllab`。）

### 你会看到什么（对照着看，别慌）

| 步骤 | 预期输出 |
|---|---|
| `syllab init c51 --path .` | 「课谱 · init」面板：「课程工作区已建立：…\c51-course」+ 下一步 1–4 条；生成 `c51-course/`（16 个文件，含 `.mcp.json`） |
| `syllab import examples/quickstart-raw --workspace c51-course` | 4 行「已转换 …」+ 1 行「待处理 05-残缺下载.pdf → PDF 解析失败」+「共 5 个：4 已转换，1 待处理，0 需 OCR（跳过 0 个已处理）」——**05 是故意放的坏文件**，演示「坏文件不中断」 |
| `syllab check c51-course` | 「共 3 课：4 个错误，0 个提醒。」——**模板 0002 故意留的 4 个错**（R1 公式残留 / R2 笔记面板 / R3 练习 / R5 前向引用），演示「规范会报错」；不是装坏了 |
| `syllab serve --workspace c51-course` + 浏览器 | <http://127.0.0.1:8765/> 打开 0001 课节页；正文里选中一句 →「记下这句」→ 写问题保存 → 写进 `c51-course/.notes/0001.jsonl`；`Ctrl+C` 停 |
| `syllab check examples/c51-course` | 「全部通过：没有发现规范问题。」「共 3 课：0 个错误，0 个提醒。」（仓库里已修好的真实样例，对照坏样例看） |
| `syllab export examples/c51-course` | 导出静态课程站到 `examples/c51-course/site/`（含 `review.html`，0 CDN，断网可看）；双击 `site/index.html` 即可 |

**我们准备好的测试资料**：`examples/quickstart-raw/` 里 5 个自造文件（无版权 / 隐私）——`01-定时器中断-课堂讲义.pdf`（文本层 PDF）、`02-数码管动态扫描-课件.pptx`、`03-串口方式1-旧课件.docx`、`04-课堂速记.md`、`05-残缺下载.pdf`（故意截断的 89 字节坏文件）。
**换自己的资料**：`syllab import <文件或文件夹> --workspace c51-course`。
**常见问题**（`uv`/`syllab` 无法识别、8765 被占、划词面板不出现、退出码 1 是什么…）：见 [`docs/quickstart.md` §7](docs/quickstart.md)。

`init` 接受 `--path` 指定父目录；工作区目录名固定为 `<名字>-course`。生成的工作区根带一份 `.mcp.json`（`{"mcpServers":{"syllab":{"command":"syllab","args":["mcp","."]}}}`），给读项目级配置的 MCP 宿主直接用。

## 命令

v0.1 里占位的 `plan` / `lesson` / `notes` / `review` 已全部实现，v2 没有占位命令。

| 命令 | 作用 | v2 状态 |
|---|---|---|
| `init` | 建立课程工作区：目标、资料、课节、记录、模板 | 可运行 |
| `import` | 导入资料：原件进 `resources/raw/`、产物进 `resources/md/`、登记 `RESOURCES.md`，幂等、失败不中断，支持 `--offline` / `--json` | 可运行 |
| `plan` | 按依赖顺序列出课节与前置，支持 `--json` | 可运行 |
| `lesson` | 输出一课的生成提示词与验收标准，不写文件 | 可运行 |
| `check` | 五条确定性规则 + 一条提醒，不调用模型 | 可运行 |
| `notes` | 按课号汇总 `.notes/*.jsonl`（不存在时回退 `notes/`），支持 `--json`；`notes import <文件.jsonl>` 合并页面离线队列 | 可运行 |
| `serve` | 本地笔记服务：静态托管课节页 + `/api/notes` 直接写 `.notes/*.jsonl`（只绑 127.0.0.1） | 可运行 |
| `review` | 按「学会了 / 卡点 / 下一步」生成 `review.md` | 可运行 |
| `handoff` | 生成交接包 `<工作区>/handoff.md`（7 节：四问速答 / 使命 / 进度 / 卡点与未解决笔记 / 下一步 / 教学口径与约束 / 术语表），支持 `--out` / `--stdout` / `--json` | 可运行 |
| `mcp` | stdio MCP 服务：把 `check` / `status` / `lesson` / `handoff` 暴露为 4 个 tools，把 `AGENTS.md` / `MISSION.md` / `syllabus.md` / `handoff.md` 暴露为只读 resources；纯标准库，stdout 只走 JSON-RPC | 可运行 |
| `chat` | 可选直连模式：本地 REPL，系统提示词 = `handoff.md` 全文，`/model` 切模型走防呆状态机；不配置时只给中文提示、退出码 2 | 可运行 |
| `status` | 一屏学习台：进度、下一课、最近记录 | 可运行 |
| `export` | 导出静态课程站到 `<工作区>/site/` | 可运行 |
| `setup` | 按工具组安装可选依赖：`core`（默认）/ `ocr` / `legacy-doc`，支持 `--list` / `--dry-run` / `--yes` | 可运行 |
| `doctor` | 体检工作区与可选工具共 8 项，缺什么给可复制的修复命令，支持 `--json` | 可运行 |

退出码：0 成功，1 有错误（`import` 为有 `待处理` / `需 OCR`，`doctor` 为有必需项缺失，`setup` 为安装失败），2 用法错误。

`syllab import <文件或目录> --workspace <工作区>`：原件按字节复制进 `resources/raw/`（SHA-256 全局唯一作幂等键：同内容不同文件名跳过并提示已登记来源；同名不同内容默认存 `<stem>.<sha8><suffix>`、不改旧文件，旧行状态是 `待处理` / `需 OCR` 时走同名修复——旧原件归档为 `<stem>.<旧sha8><ext>`、新原件用原名、原地更新旧行）；转换产物写 `resources/md/<stem>.md`（同 stem 不同扩展名冲突时先到者占 `<stem>.md`，冲突者写 `<stem>.<ext>.md`，仍冲突用 `<stem>.<sha8>.md`），首行是 `<!-- syllab:import ... -->` 溯源注释；`RESOURCES.md` 维护 schema 2 的 `## 导入资料` 7 列表（资料｜类型｜来源｜转换工具+版本｜状态｜用途｜SHA-256），同一 SHA-256 只登记一行。输入里属于工作区受管路径的文件（`resources/`、`lessons/`、`assets/`、`records/`、`reference/`、`notes/`、`.notes/`、`site/`、`.git/` 与根目录 `MISSION.md`、`syllabus.md`、`RESOURCES.md`、`review.md`、`AGENTS.md`、`handoff.md`、`.mcp.json`）会被跳过，过滤后没有可导入文件时退出码 2。重复运行幂等，坏文件不中断整批并标「待处理」；缺 MinerU 的扫描 PDF 标「需 OCR」，缺 antiword 的旧 `.doc` 标「待处理」，都不会自动安装工具；`--offline` 下扫描 PDF 不调用 MinerU、直接标「需 OCR」。

验证来源：`--help` / `check` / `plan` / `notes` / `status` / `init` / `lesson` / `review` / `export` / `import` / `serve` / `doctor` / `setup` / `handoff` / `chat` / `mcp` 均已实跑；`init` 的模板工作区含故意留错的 `0002` 课，`check` 会报 4 个错误，属于演示设计。

`syllab setup` 按工具组装可选依赖：默认 `core`（pymupdf / python-pptx / python-docx，文本层 PDF、PPTX、DOCX）；`--group ocr` 装 MinerU（体积大、GB 级模型，必须显式点名并二次确认）；`--group legacy-doc` 不 pip，探测 PATH / `SYLLAB_ANTIWORD` / Git for Windows 自带路径，确认后 `setx SYLLAB_ANTIWORD "<path>"` 并提示新开终端生效，找不到就打印平台安装命令。`--list` 看三组状态，`--dry-run` 只打印可复制命令，不带 `--yes` 一律先确认。

`syllab doctor` 体检 8 项（workspace / notes-dir / python / pymupdf / pptx / docx / mineru / antiword），状态只用 `ok` / `missing` / `warn`，缺什么给一条可复制的修复命令，末尾汇总「共 8 项：X 通过，Y 缺失，Z 可选未装」；不写文件、不联网、不装东西。`--json` 输出 `{"ok":…,"workspace":…,"checks":[…]}`，退出码 0 无缺失、1 有缺失、2 用法错误。

`syllab handoff [工作区] [--out <路径>] [--stdout] [--json]` 读 MISSION / syllabus / records / 笔记 / glossary，确定性拼出 7 节 `handoff.md`（≤ 4000 字、字段固定顺序固定、超长按 §7 → §2 → §4 笔记截断），零上下文新会话只读这一份就能续教；`--stdout` 只打印不写文件，`--json` 输出 `{"path":"handoff.md","schema":1,"chars":N,"lessons_total":N,"done":N,"next":"0002"|null,"notes":N}`；退出码 0 成功、2 用法错误（工作区无效 / 笔记 JSON 损坏 / 无法写入）。缺文件写占位（`（缺 MISSION.md）` / `- 暂无。`）；`handoff.md` 是受管根文件，`syllab import` 会跳过它。

## 直连模式（可选）

配好 3 个环境变量后，`syllab chat [工作区] [--model <名字>]` 变成最小教学入口：系统提示词 = `<工作区>/handoff.md` 全文 + 一句固定结尾，一问一答；`--model` 只覆盖本次会话。对话只在内存，不写任何文件，不做流式与重试。

| 变量 | 必填 | 说明 |
|---|---|---|
| `SYLLAB_API_BASE` | 是 | OpenAI 兼容 base url（如 `https://api.deepseek.com/v1`，末尾 `/` 可有可无） |
| `SYLLAB_API_KEY` | 是 | API key；不写入文件、不整段打印，报错里出现会打码 |
| `SYLLAB_MODEL` | 是 | 默认模型名（如 `deepseek-chat`） |
| `SYLLAB_TIMEOUT` | 否 | 秒，默认 60 |

```powershell
$env:SYLLAB_API_BASE="https://api.deepseek.com/v1"
$env:SYLLAB_API_KEY="<你的 key>"
$env:SYLLAB_MODEL="deepseek-chat"
uv run syllab chat examples/c51-course
```

REPL 命令：`/help`、`/model [名字]`、`/handoff`、`/exit`（`/quit` 同）；EOF / Ctrl+C 正常退出 0。`<工作区>/handoff.md` 不存在时先用 `handoff.build_handoff` 生成并写盘，想刷新照旧跑 `syllab handoff`。

换模型防呆：`/model <新模型>` 先告警（`⚠ 已切换模型：<旧> → <新>。上下文不会迁移；新会话请先读 handoff.md（/handoff 看路径）。`）；未输入新内容就 `/model <原模型>` 切回会解除（`已切回原模型 <名>，告警解除（期间没有新输入）。`）；中间发过消息再切回仍是告警。状态机是纯逻辑模块 `src/syllab/model_guard.py`（事件只有 `none` / `warning` / `cleared`），只作用于直连模式；外部 Agent 不监控模型切换。

没配置时 `chat` 只打印「未配置直连模式：缺少 …」+ 怎么设 + 「不配置也能继续用外部 Agent + `syllab handoff`」，退出码 2；其它 14 个命令完全不读这些变量。

## MCP 接入（stdio）

`syllab mcp [工作区]` 是第 15 个命令：标准库实现的 stdio MCP 服务（JSON-RPC 2.0 子集，协议默认 `2024-11-05`），给支持 MCP 的宿主（如 TRAE / Claude Desktop / Codex 等）提供 4 个 tools 与最多 4 个只读 resources。工作区按「位置参数 > 环境变量 `SYLLAB_WORKSPACE` > 当前目录」解析，无效时中文报错到 stderr 并退出 2；启动行固定打到 stderr（`课谱 MCP 服务（stdio）· 工作区：<绝对路径> · 协议：2024-11-05`），**stdout 只有 JSON-RPC 行**；stdin EOF 或 Ctrl+C 退出 0。

| 工具 | 入参 | 等价 CLI | 结果 |
|---|---|---|---|
| `syllab_check` | `{}` | `syllab check <工作区>` | 命令输出文本；`isError` 跟退出码（有错误 = `true`） |
| `syllab_status` | `{}` | `syllab status <工作区>` | 学习台输出 |
| `syllab_lesson` | `{"lesson":"0002"}`（必填 4 位课号） | `syllab lesson 0002 <工作区>` | 教学提示词；缺参 / 多余字段 / 坏课号 → `isError:true` 中文说明 |
| `syllab_handoff` | `{}` | `syllab handoff <工作区> --stdout` | `handoff.md` 全文（不写盘） |

只读资源（`resources/list` 只列存在的固定文件，`resources/read` 读全文）：`syllab://workspace/AGENTS.md`、`syllab://workspace/MISSION.md`、`syllab://workspace/syllabus.md`、`syllab://workspace/handoff.md`（已生成时）。未知工具 / 未知资源返回 RPC error `-32602`；坏 JSON `-32700`、非法请求 `-32600`、未知方法 `-32601`；通知不回复；`ping` 返回 `{}`。

宿主配置片段示例（按宿主实际格式放进 `mcpServers`）：

```json
{
  "mcpServers": {
    "syllab": {
      "command": "uv",
      "args": ["run", "--directory", "<课谱仓库>", "syllab", "mcp", "<课程工作区>"]
    }
  }
}
```

`syllab init` 生成的工作区根已带 `.mcp.json`（`command: syllab`、`args: ["mcp","."]`；宿主从工作区根启动时 `.` 生效），Claude Code 这类读项目级配置的宿主可以直接用；工作区不在 cwd 时把 `.` 换成绝对路径，或用 `SYLLAB_WORKSPACE`。各宿主怎么放、启动行为什么只进 stderr、`exit 2` 与「宿主里 0 个工具」怎么排、S4 怎么对照验收，见 [`docs/mcp-connect.md`](docs/mcp-connect.md)。

`tests/test_mcp_server.py` 覆盖协议错误码、4 个工具的成功与 `isError` 路径、与 CLI 输出一致、resources 列表与读取、`serve` 的 `StringIO` 冒烟；`tests/test_init_mcp.py` 钉住 `init` 产出的 `.mcp.json` 内容与 `import` 跳过它。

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

- 15 个命令全部可运行；`check` 对坏样例报 4 个错误、退出码 1，对好样例 0 错误 0 提醒、退出码 0；`import` 支持 PDF/PPTX/DOCX/DOC/MD/HTML/TXT，配好 `SYLLAB_MINERU` / `SYLLAB_ANTIWORD` 后扫描 PDF（MinerU 3.4.5）与旧 `.doc`（antiword 0.37）实测转换通过；缺工具时分别标「需 OCR」/「待处理」；`doctor` / `setup` 把「缺什么、怎么装」变成可复制命令；`handoff` 一条命令产出 7 节交接包（四问速答、进度、卡点、下一步、教学口径、术语）；`chat` 是可选的直连 REPL，`/model` 切模型有防呆告警与解除；`mcp` 用 stdio 把 4 个只读工具与 4 个只读资源接给 MCP 宿主。
- 真实 C51 三课 + 一份坏样例；课节模板 v2（结论先行、图先于式、公式盒、练习、现象→根因→修法、来源、打印样式），`init` 模板含 `resources/raw/`、`resources/md/` 与 `RESOURCES.md` schema 2。
- 工程化：`uv` 锁文件、ruff、pytest-cov、pre-commit、GitHub Actions CI（ruff + format check + pytest）。
- 测试：`uv run pytest -q` 319 例（本机 PATH 无 antiword 与无符号链接权限时 317 passed、2 例跳过），覆盖率 87%；`just verify` 26/26 通过（2026-12-19，含 MinerU OCR 实测、S3 笔记闭环、doctor/setup、handoff S2、chat 未配置、mcp stdio 与 init 的 `.mcp.json` 断言）。

## 限制

- **不接 LLM API（默认）**：`lesson` 只打印提示词，`check` 不调用模型；直连模式是可选命令 `syllab chat`，要自己配 `SYLLAB_API_*`，不配置就与现状一致，对话只在内存、不落盘。
- **笔记落盘要起本地服务**：课节页保存时 POST `/api/notes`，`syllab serve` 写 `.notes/*.jsonl`（与 CLI 同一份）；没起服务或用 `file://` 直接打开时，笔记先暂存浏览器 localStorage 队列（最多 200 条），可「导出 JSONL」后 `syllab notes import <文件>` 合并。`syllab notes` 只统计已落盘的行。
- **只有一门样例**：目前只有 C51 三课；五条规则是通用的，还没按课程扩展。R3 只判断有没有 `.quiz` 块，不判题量与答案分布。
- **模板与示例是两套课节样式**：`src/syllab/templates/course` 用 `lesson.css + quiz.js`；`examples/c51-course` 用 `lesson.css + lesson.js`。示例课程尚未套用模板 v2。
- **演示站已更新**：落地页已换真实 C51 截图与 before/after 终端图；60 秒演示视频见落地页 `#video` 区块（2026-12-19 更新 v2：s11 换 `handoff`/`mcp`、s12 补落款）。
- **页面动画是教学模型**：扫描、串口时序不是电气仿真，未做实验台实测；打印样式只验到 A4 页数，未做视觉核对。
- **交接包是本地文件**：`syllab handoff` 生成 `<工作区>/handoff.md`（普通 Markdown，≤ 4000 字），不进 `export` 静态站；内容含学习记录与笔记，分享前自行脱敏；不做 `--check` 与自动刷新，需要最新时重跑。
- **MCP 只做 stdio**：`syllab mcp` 不提供 SSE/HTTP、prompts 与 sampling；tools 只等价现有只读命令（`syllab_handoff` 走 `--stdout` 不写盘），resources 只列固定 4 个文件且存在才列；不写任何工作区文件。

## Roadmap

最终目标与优先级见 [`docs/项目目标.md`](docs/项目目标.md)（2026-12-18 定稿，取代旧 v2.1/v3 列表）。摘要：

| 级别 | 内容 |
|---|---|
| P0 | 资料摄取：`syllab import`（多格式 → md、幂等、来源登记、失败不中断） |
| P1 | 笔记落盘（`serve` / 导出导入）+ `setup` / `doctor` |
| P2 | `handoff` 交接包 + 可选直连模式与换模型防呆 |
| P3 | `syllab mcp`（stdio；tools + resources） |
| P4 | teach-like、多课程样例、规则包 v2、PyPI 发布 |

## 目录

```text
src/syllab/                   CLI 与核心模块源码（importers/ 为摄取适配器）
src/syllab/templates/course/  init 复制到新工作区的课程模板（v2）
examples/c51-course/          3 课真实 C51 样例
examples/broken-course/       check 演示用坏样例（4 个错误是故意的）
examples/quickstart-raw/      快速上手用的 5 份测试资料（讲义/课件/旧课件/速记 + 1 个故意坏文件）
docs/                         产品文档 + GitHub Pages 演示站
docs/quickstart.md            零基础快速上手教程（复制粘贴版，含预期输出与常见问题）
docs/演示脚本.md              45–60 秒 / 90 秒演示分镜
docs/assets/                  海报、效果图、截图
tests/                        pytest
```

## 开发

```bash
uv sync --python 3.11 --extra dev
uv run pre-commit install --hook-type pre-commit --hook-type pre-push
just check                 # ruff + pytest
just verify                # 一条命令留验证证据（见 docs/verify.md）
```

- 验证手册：`docs/verify.md`；验证技能：`.agents/skills/verify-syllab/SKILL.md`。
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
