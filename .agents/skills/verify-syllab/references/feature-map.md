# 课谱功能地图（feature map）

每个条目回答四个问题：**有什么** / **用户怎么到达** / **怎么驱动验证** / **哪里常骗人**。
改到哪块就看哪块；大范围回归直接 `just verify`。

## init

- **有什么**：在当前目录或 `--path` 下建 `<名字>-course` 工作区：MISSION.md、syllabus.md、RESOURCES.md（`> schema: 2` + `## 导入资料` 7 列表头）、lessons/、records/、reference/、assets/、resources/raw/、resources/md/（带 `.gitkeep`），以及给 MCP 宿主用的根文件 `.mcp.json`（`{"mcpServers":{"syllab":{"command":"syllab","args":["mcp","."]}}}`）。P1-3 起不再预建 `notes/`：首次保存笔记由服务创建 `.notes/`。
- **用户怎么到达**：`syllab init c51`（在空目录里）。
- **怎么驱动验证**：`uv run syllab init c51 --path <tmp>`，看 exit 0 与生成文件列表；接着 `check` 应得 4 个错误；`.mcp.json` 应是合法 JSON 且 `mcpServers.syllab.args == ["mcp", "."]`（`just verify` 已含此断言，`tests/test_init_mcp.py` 也钉住）。
- **哪里常骗人**：目录名固定 `<名字>-course`；`--path` 的父目录不存在会报错；模板里的 0002 是故意留错，别修；模板已无 `notes/`，旧工作区若已有 `notes/` 仍优先使用它（`docs/notes.md` §2.1）；`.mcp.json` 受 `rglob` 文本替换但内容里没有 `{{COURSE}}`，不受影响；它是受管根文件，`syllab import` 会跳过它。

## import

- **有什么**：原件按字节复制进 `resources/raw/`（SHA-256 全局唯一作幂等键：同内容不同文件名跳过并提示已登记来源；同名不同内容存 `<stem>.<sha8><suffix>`，只增不改，旧行 `待处理` / `需 OCR` 时同名修复——旧原件归档 `<stem>.<旧sha8>.<ext>`、新原件用原名、原地更新旧行）；转换产物写 `resources/md/`（默认 `<stem>.md`，同 stem 不同扩展名冲突时 `<stem>.<ext>.md` / `<stem>.<sha8>.md`），首行是 `<!-- syllab:import ... -->` 溯源注释；`RESOURCES.md` 维护 `## 导入资料` 7 列表（资料｜类型｜来源｜转换工具+版本｜状态｜用途｜SHA-256，同一 hash 只一行）；输入含工作区受管路径时跳过（过滤后为空 exit 2）；支持 `--offline`（扫描 PDF 不跑 OCR 直接 `需 OCR`）与 `--json`；重复运行幂等、单文件失败不中断。
- **用户怎么到达**：`syllab import <文件或目录>... --workspace <工作区>`（`--workspace` 省略时按 `_resolve_workspace` 规则解析）。
- **怎么驱动验证**：临时 `init` 工作区 → 放入 `tests/fixtures/import/` 的 `scanned.pdf`、`slides.pptx`、`legacy.doc`、`broken.pdf` → `import` 应 exit 1、`resources/raw/` 4 件、`RESOURCES.md` 4 行齐全、broken=待处理、已转换项有可读 md → 去掉坏文件重跑，行数不增且输出含「跳过」；`--offline` 可运行。`just verify` 已含 4 条 S1 断言。
- **哪里常骗人**：缺 MinerU → 扫描 PDF 标「需 OCR」；缺 antiword → 旧 `.doc` 标「待处理」；两者都会让退出码为 1，不是崩溃。写 `RESOURCES.md` 走临时文件 + `os.replace` 与 `RESOURCES.md.lock`，锁拿不到等 5 秒后 exit 2。别对 `examples/c51-course` 直接跑（会写 `resources/` 与 `RESOURCES.md`）。

## plan

- **有什么**：按依赖顺序列课节、前置课号，支持 `--json`；兼容列表式与表格写法 `syllabus.md`。
- **用户怎么到达**：`syllab plan examples/c51-course`。
- **怎么驱动验证**：exit 0，输出含 0001/0002/0003，0002 与 0003 的前置都是 0001。
- **哪里常骗人**：`--json` 输出字段变化不会让 `check` 失败，要单独看。

## check

- **有什么**：五条确定性规则 + 一条提醒：R1 公式残留 `$...$`、R2 笔记面板缺失、R3 没有 `.quiz` 块、R4 课号不连续、R5 前向引用；提醒是前置清单。不调用模型。
- **用户怎么到达**：`syllab check <工作区>`。
- **怎么驱动验证**：好样例 exit 0 +「全部通过」「0 个错误」；坏样例 exit 1 +「4 个错误」+ R1/R2/R3/R5。
- **哪里常骗人**：`examples/c51-course` 与 `examples/broken-course` 是两条相反断言，改规则时两边都要跑；`check` 不检查内容对错，只查形式。

## lesson

- **有什么**：输出某一课的生成提示词与验收标准，不写文件。
- **用户怎么到达**：`syllab lesson 0001 examples/c51-course`（课号在前、工作区在后）。
- **怎么驱动验证**：exit 0，输出含课号；跑前后工作区文件列表不变；非法课号（如 `12`）exit 2。
- **哪里常骗人**：参数顺序反了就报「课号必须是 4 位数字」；它只打印提示词，不会调用任何模型。

## notes

- **有什么**：按课号汇总 `.notes/*.jsonl`（不存在时回退 `notes/`），支持 `--json`；`syllab notes import <文件.jsonl> [--workspace <工作区>] [--json]` 逐行读离线队列（坏行跳过并记 `第 N 行：原因`），合法行整批并入 `.notes/*.jsonl`（补 `v:2` / `id` / `source:"page"` / `synced:true`，缺课号按文件名前缀补），按 id 与内容指纹幂等去重；退出码 0 全成功（含重复）、1 有非法行、2 用法错误。
- **用户怎么到达**：`syllab notes <工作区> --json`；页面连不上服务时「导出 JSONL」，再 `syllab notes import <文件> --workspace <工作区>`。
- **怎么驱动验证**：空库 exit 0 输出「还没有笔记」；`tests/test_notes_cli.py` 覆盖合法 / 重复 / 非法行 / 坏 JSON / 补 id / 文件名补课号 / exit 0-1-2 / `--json`；S3 脚本第 8 步验重复导入 `saved:0, duplicate:1` 且行数不变。
- **哪里常骗人**：`notes import` 走的是普通命令的首参数分派，`--json` 要放在 `import <文件>` 之后；`--workspace` 在汇总模式下也可用，但位置参数优先。页面 queue 是 `synced:false`，落盘后恒 `synced:true`。

## serve

- **有什么**：本地笔记服务（标准库 `ThreadingHTTPServer`，只绑 loopback）：静态托管 `<工作区>/lessons/`、`assets/`，`GET /` 302 到第一个课节；`/api/health`、`/api/notes`（GET 列表 / POST 合并写盘，CORS + OPTIONS 204）。`--host` 非 loopback → 中文报错 exit 2；端口占用 → 提示 `--port` exit 2；Ctrl+C 正常退出。
- **用户怎么到达**：`syllab serve --workspace <工作区> [--host 127.0.0.1] [--port 8765]`，浏览器打开启动行里的课节地址。
- **怎么驱动验证**：`uv run python scripts/s3_scenario.py`（随机空闲端口，等 `/api/health` 就绪）必须 8/8；单测 `tests/test_serve.py` 用随机端口发请求，不在单测里 `serve_forever`。
- **哪里常骗人**：端口被占用时启动行还没打印就 exit 2，别以为是服务卡住；`build_server` 传 `port=0` 会取随机端口（只在测试里用）；服务运行中同时跑 `notes import` 属少见并发，没有跨进程锁。

## review

- **有什么**：把学习记录汇总成 `review.md`（学会了 / 卡点 / 下一步），末尾追加 `## 笔记`：按 `(lesson, ts)` 排序，每条 `- [0001] “<quote 40 字>” → <note 80 字>`（quote 空则省略引号段），无笔记写 `- 暂无。`；笔记 JSON 坏掉时同 `notes` 命令 exit 2。
- **用户怎么到达**：`syllab review <工作区>`。
- **怎么驱动验证**：在临时 `init` 工作区跑，exit 0 且生成 `review.md`；写入笔记后 `## 笔记` 与截断文案都要在；`tests/test_notes_cli.py` 覆盖截断、空态、排序与坏文件。
- **哪里常骗人**：会在工作区写文件，别对 `examples/c51-course` 跑；`## 笔记` 在文末，旧断言只查前三节时容易漏看。

## status

- **有什么**：单屏学习台：进度、下一课、最近记录、下一步提示。
- **用户怎么到达**：`syllab status <工作区>`。
- **怎么驱动验证**：exit 0，输出含「今日学习台」；无记录时显示 0/3。
- **哪里常骗人**：宽度依赖终端列数（`COLUMNS=100` 稳定）；无记录时显示空态，不是错误。

## handoff

- **有什么**：`syllab handoff [工作区] [--out <路径，默认 handoff.md>] [--stdout] [--json]` 读 MISSION / syllabus / records / 笔记 / glossary，确定性生成 7 节交接包 `handoff.md`（四问速答 / 使命 / 进度 / 卡点与未解决笔记 / 下一步 / 教学口径与约束 / 术语表；全文 ≤ 4000 字，超限按 §7 → §2 → §4 笔记截断）。进度：`records/<课号>-*.md` 已完成、仅 `<课号>.jsonl` 无 record 在学；卡点最近 3 条、下一步记录最近 2 条（各 120 字）；笔记最多 8 条按 `(lesson, ts)` 倒序（quote 30 / note 60）；缺文件写占位（`（缺 MISSION.md）` / `- 暂无。`）。`handoff.md` 是受管根文件，`import` 跳过。
- **用户怎么到达**：`syllab handoff <工作区>`；只想看内容用 `--stdout`，脚本用 `--json`（`path/schema/chars/lessons_total/done/next/notes`）。
- **怎么驱动验证**：`uv run syllab handoff --stdout examples/c51-course` 必须 exit 0、7 个节标题齐全、四问速答 4 行非空、含 `0001` 与 `0002` 且不写 `handoff.md`；`just verify` 已含 S2 断言；`tests/test_handoff.py` 覆盖 20 例（状态、截断、排序、占位、幂等、import 跳过、exit 2）。
- **哪里常骗人**：默认会覆盖写 `<工作区>/handoff.md`，别对 `examples/c51-course` 直接跑；`--stdout` 不写文件；除「生成时间」一行外同状态重跑一致；缺文件/空 notes 是占位不是错误，笔记 JSON 坏掉才 exit 2；`--out` 相对路径按工作区解析。

## chat

- **有什么**：可选直连模式（P2-3，规格 `docs/direct.md`）。`syllab chat [工作区] [--model <名字>]` 只读 `SYLLAB_API_BASE` / `SYLLAB_API_KEY` / `SYLLAB_MODEL`（`SYLLAB_TIMEOUT` 可选，默认 60 秒），缺必填项 → 中文提示「未配置直连模式：缺少 …」+ 设置示例 + 「不配置也能继续用外部 Agent + `syllab handoff`」→ exit 2，其它命令不读这些变量。`<工作区>/handoff.md` 不存在先用 `handoff.build_handoff` 生成写盘，存在则读；启动打印三行（模型 @ 主机、系统提示词字数、`/help` 提示）；REPL 支持 `/help`、`/model [名字]`、`/handoff`、`/exit`（`/quit` 同），EOF / Ctrl+C 退出 0。普通输入走标准库 `urllib` 非流式 POST `{BASE 去尾斜杠}/chat/completions`（`Authorization: Bearer <KEY>`，体 `{"model","messages"}`，system = handoff 全文 + 固定结尾句 + 本会话内存历史），成功打印回答并追加历史，失败给中文原因（非 200 / 超时 / 网络错 / 非 JSON）后继续循环且该轮不入历史；对话不写任何文件，错误里的 key 打码。
- **用户怎么到达**：配好 3 个环境变量后 `uv run syllab chat <工作区>`；换模型在 REPL 里 `/model <名字>`。
- **怎么驱动验证**：不配 `SYLLAB_API_*` 跑 `chat examples/c51-course` → exit 2 且含「未配置」（`just verify` 已含这条断言）；`tests/test_chat.py`（20 例）不联网，覆盖启动三行、`/help`、`/handoff` 绝对路径、`/model` 当前 / 告警 / 解除、有输入后不再解除、请求体、失败提示、`/exit` 与 EOF、`--model` 覆盖、key 打码；`tests/test_model_guard.py`（7 例）钉状态机三事件与四字段。
- **哪里常骗人**：换模型防呆只在直连模式内，外部 Agent 不监控；状态机按 `docs/direct.md` §3，每次 `warning` 切换都会把 `input_since_switch` 复位，所以「有输入后再切回仍告警」的场景是 **先切模型、再发消息、再切回**；未配置 → exit 2 是正常路径；`handoff.md` 缺失时 `chat` 会自己生成，别在 `examples/` 上直接跑；失败不退出 REPL，退出码仍是 0；`--model` 不写环境变量。

## mcp

- **有什么**：stdio MCP 服务（P3-1，规格 `docs/mcp.md`），纯标准库 JSON-RPC 2.0 子集，入口 `syllab mcp [工作区]`（工作区：位置参数 > `SYLLAB_WORKSPACE` > 当前目录；无效 → stderr 中文 + exit 2）。启动向 stderr 打一行 `课谱 MCP 服务（stdio）· 工作区：<绝对路径> · 协议：2024-11-05`，stdout 强制 UTF-8 + LF 且只走 JSON-RPC；stdin 逐行读 UTF-8（首行容忍 BOM，坏 UTF-8 行返回 `-32700` 不退出）、空行跳过，每条响应一行 + flush，EOF / Ctrl+C / 断管退出 0。协议：`initialize`（支持版本 `2024-11-05` / `2025-03-26` / `2025-06-18`，否则回退 `2024-11-05`；`capabilities.tools.listChanged=false`、`capabilities.resources.subscribe=false/listChanged=false`；`serverInfo.name=syllab` + 包版本）、通知不回复、`ping` → `{}`、`tools/list`、`tools/call`、`resources/list`、`resources/read`。工具 4 个（由 `_TOOL_SPECS` 声明式注册表驱动）：`syllab_check` / `syllab_status` / `syllab_lesson`（必填 `lesson` 4 位 ASCII 数字课号）/ `syllab_handoff`（走 `--stdout` 不写盘），结果文本 == 等价 CLI 输出，`isError` 跟 CLI 退出码；缺参 / 多余字段 / 坏课号 / 找不到课号 → `isError:true` 中文说明。资源 4 个固定文件（`AGENTS.md` / `MISSION.md` / `syllabus.md` / `handoff.md`，存在且未越界才列）：uri `syllab://workspace/<相对路径>`，只读全文。错误码：坏 JSON/非标准 `NaN`/`Infinity`/坏 UTF-8 `-32700`（id null）、非对象/缺或错 `jsonrpc`/非法 `id`/缺 method `-32600`、未知方法 `-32601`、未知工具/未知或越界资源/非对象 `params` `-32602`、`resources/read` 内部异常 `-32603`。
- **用户怎么到达**：`uv run syllab mcp <工作区>`，宿主配置里 `command: uv`、`args: ["run","--directory","<课谱仓库>","syllab","mcp","<课程工作区>"]`；`init` 生成的工作区根带 `.mcp.json`（`command: syllab`、`args: ["mcp","."]`）；接入与排障见 `docs/mcp-connect.md`；手动试可用管道喂 JSON 行。
- **怎么驱动验证**：子进程 `syllab mcp examples/c51-course`，stdin 喂 `initialize` + `tools/list` + `tools/call syllab_handoff` 三行 → stdout 三行合法 JSON-RPC（`serverInfo.name=="syllab"`、4 个工具、handoff 文本含 `# 交接包`）、exit 0，`just verify` 已含此断言；`init` 出的 `.mcp.json` 由另一条断言钉住；`tests/test_mcp_server.py`（76 例）覆盖协议错误码、LF 帧与坏 UTF-8/断管、4 个工具成功与 `isError`、与 CLI 输出一致、resources 列表/读取与防逃逸、`serve` / `serve_stdio` 冒烟、CLI 工作区优先级与无效工作区 exit 2。
- **哪里常骗人**：它是长驻 stdio 进程，验证必须给 stdin 喂 JSON 行并关输入（EOF）才会退出 0；启动行在 stderr 不在 stdout；`syllab_handoff` 工具只走 `--stdout` 不写 `handoff.md`，可对 `examples/c51-course` 跑；`resources/list` 只列存在的文件；参数错是 `isError:true` 文本而非 RPC error，未知工具/资源才是 `-32602`；`isError` 跟等价 CLI 退出码（坏工作区 `syllab_check` 是 `true` 不是崩溃）；`.mcp.json` 里 `.` 只在宿主从工作区根启动时生效，否则换绝对路径或 `SYLLAB_WORKSPACE`。

## export

- **有什么**：把工作区导出成静态课程站 `<工作区>/site/`（index.html + lessons/ + review.html）；`review.html` 读 `<工作区>/review.md` 做最小渲染（`#` / `##` / `-` / 段落，HTML 转义），顶部「← 返回首页」，缺文件时显示「还没有 review.md，先运行 syllab review」；首页加「复习清单」链接；不复制 `.notes/` 原文。
- **用户怎么到达**：`syllab export <工作区>`。
- **怎么驱动验证**：在临时 `init` 工作区跑，exit 0，`site/index.html` 存在，`site/lessons/` 至少 3 个 html，`site/review.html` 存在；S3 第 7 步断言两条笔记文字在 review.html 里、index.html 含 `review.html`。
- **哪里常骗人**：写的是工作区 `site/`，不是仓库 `docs/`；`docs/` 的落地页是手维护的；没跑 `review` 时 review.html 只是提示页，不是 bug。

## 演示站（docs/index.html）

- **有什么**：GitHub Pages 落地页：证据仪表盘、命令表、真实截图、60 秒宣传片（`#video`）、二维码。
- **用户怎么到达**：`https://hugh-24041820.github.io/syllab/`，本地 `just serve` → <http://localhost:8000>。
- **怎么驱动验证**：本地起服务用浏览器看渲染，截图存 `verify-report/screenshots/`；链接不加 GitHub 用户名到图片里。
- **哪里常骗人**：`docs/assets/*.png` 是生成物，改 HTML 源文件再重渲染；Pages 从 `docs/` 根目录部署，不要把 `verify-report/` 或草稿放进去。

## 课节模板（src/syllab/templates/course/）

- **有什么**：init 复制到新工作区的模板：3 课示例（含故意留错的 0002）、`lesson.css` / `notes-panel.*` / `quiz.js`、syllabus、MISSION、RESOURCES、glossary、`.mcp.json`（MCP 宿主配置片段）；`notes-panel.js` 保存时 `POST /api/notes`，失败进 `localStorage["syllab.notes.queue"]` 并提示「已暂存本机（未同步）」，队列非空可「导出 JSONL」；抽屉 `<textarea maxlength="2000">` 与笔记正文上限对齐。模板不再预建 `notes/`。
- **用户怎么到达**：`syllab init`，或直接看 `examples/c51-course`（真实样例）。
- **怎么驱动验证**：`init` 到临时目录 → `check` 应得 4 个错误；`export` 后打开 `site/` 看渲染。
- **哪里常骗人**：模板与 `examples/c51-course` 是两套样式（模板用 `quiz.js`，示例用 `lesson.js`），改一个不会自动同步另一个。

## setup / doctor

- **有什么**：`doctor [工作区] [--json]` 体检 8 项（workspace / notes-dir / python / pymupdf / pptx / docx / mineru / antiword），状态 `ok` / `missing` / `warn`，缺什么给一条可复制的修复命令，末尾「共 8 项：X 通过，Y 缺失，Z 可选未装」；不写文件、不联网。`setup [--group core|ocr|legacy-doc]... [--list] [--dry-run] [--yes]` 默认 `core`，`ocr` 必须显式点名 + 确认（GB 级模型），`legacy-doc` 探测 PATH / `SYLLAB_ANTIWORD` / Git for Windows 自带路径，确认后 `setx` 或打印 apt/brew/pacman 命令。
- **用户怎么到达**：装完 `uv sync` 后 `syllab doctor <工作区>` 看缺什么，再按 `fix` 跑 `syllab setup --group …`。
- **怎么驱动验证**：`doctor examples/c51-course` exit 0 且 0 缺失；`setup --list` 三组齐全；`setup --dry-run --group core` 只打印 `pip` 命令；`tests/test_setup_doctor.py` 覆盖 8 项状态、退出码 0/1/2、`--json` 结构、答 N 取消、答 y 执行（mock 命令）、pip 缺失走 uv。
- **哪里常骗人**：只有 `missing` 影响退出码（可选工具缺是 `warn`）；`setup` 不带 `--yes` 会等确认（非交互 EOF 会 Abort），验证用 `--dry-run` / `--list`；`--group ocr` 会下载 GB 级模型；`setup --group core` 已装齐时不执行任何命令，只打印「已就绪」。
