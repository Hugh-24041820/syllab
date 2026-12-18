# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构，版本号用语义化版本。

## [Unreleased]

### Added

- MCP 宿主接入（P3-2）：`init` 模板新增 `src/syllab/templates/course/.mcp.json`（`{"mcpServers":{"syllab":{"command":"syllab","args":["mcp","."]}}}`，纯 JSON、2 空格缩进，宿主从工作区根启动时 `.` 生效），`syllab init` 出的工作区根直接带这份片段；`init` 面板「下一步」加第 4 条（把 `.mcp.json` 片段加进支持 MCP 的宿主，或终端跑 `syllab mcp .`）；`.mcp.json` 加入 `_MANAGED_ROOT_FILES`，`syllab import` 跳过它。
- `docs/mcp-connect.md`：MCP 接入指南（前置安装 / 通用 `mcpServers` 片段与 `SYLLAB_WORKSPACE` 兜底 / Claude Code 与 TRAE 与其它 stdio 宿主怎么放 / 排障：stderr 启动行、stdout 只能有 JSON-RPC 的手跑管道、exit 2 与「0 个工具」/ 安全与只读边界 / S4 宿主结果与终端 CLI 对照验收）。
- `tests/test_init_mcp.py`（3 例）：`init` 后有 `.mcp.json` 且 `json.loads` 的 `mcpServers.syllab.command == "syllab"`、`args == ["mcp", "."]`、无 `{{COURSE}}` 残留；`.mcp.json` 在 `cli._MANAGED_ROOT_FILES` 里；`syllab import <工作区>/.mcp.json` 被当受管根文件跳过（exit 2「没有可导入的文件」、不写 `resources/raw/`、`RESOURCES.md` 不变）。
- `scripts/verify.py`：新增「init 生成 .mcp.json」断言（临时目录 `init` 后断言文件存在且 JSON 的 `mcpServers.syllab.args == ["mcp", "."]`）；断言 25 → 26 条，`COMMANDS` 不变（仍 15 命令）。
- `syllab mcp [工作区]`（P3-1，规格 `docs/mcp.md`）：stdio MCP 服务（纯标准库 JSON-RPC 2.0 子集）。工作区按「位置参数 > `SYLLAB_WORKSPACE` > 当前目录」解析，无效时中文报错到 stderr 并退出 2；启动向 stderr 打一行 `课谱 MCP 服务（stdio）· 工作区：<绝对路径> · 协议：2024-11-05`，stdout 只走 JSON-RPC；stdin 逐行读 UTF-8（首行容忍 BOM）、空行跳过，每条响应一行（`ensure_ascii=False`、紧凑分隔符）+ flush；EOF / Ctrl+C 退出 0。协议子集：`initialize`（`protocolVersion` 在 `2024-11-05` / `2025-03-26` / `2025-06-18` 中回显、否则回退 `2024-11-05`；capabilities `tools.listChanged=false` + `resources.subscribe=false/listChanged=false`；`serverInfo` name=`syllab` + 包版本）、通知不回复、`ping` → `{}`、`tools/list`（4 个工具，`inputSchema` 带 `type`/`properties`/`additionalProperties:false`）、`tools/call`（`syllab_check` / `syllab_status` / `syllab_lesson` / `syllab_handoff`，结果文本 == 等价 CLI 输出，`isError` 跟 CLI 退出码，`syllab_handoff` 走 `--stdout` 不写盘，缺参 / 多余字段 / 坏课号 / 找不到课号 → `isError:true` 中文说明）、`resources/list` 与 `resources/read`（`AGENTS.md` / `MISSION.md` / `syllabus.md` / `handoff.md`，存在才列，uri `syllab://workspace/<相对路径>`，只读全文）；错误码 `-32700` / `-32600` / `-32601` / `-32602`（`未知工具：<name>` / `未知资源：<uri>`）；handler 异常捕获为 `isError:true`，服务不退出；不写任何工作区文件。
- `src/syllab/mcp_server.py`：`handle_message(ws, message)`（核心分发）+ `serve(ws, stdin, stdout)`（循环读行写行）+ `handle_line`（坏 JSON → `-32700`）；`_run_cli_command` 复用 `typer.testing.CliRunner` 跑现有命令捕获 `(exit_code, stdout+stderr)`，不复制业务逻辑、不新增依赖。
- `tests/test_mcp_server.py`（49 例）：`initialize` 回显 3 个支持版本与回退、capabilities 与 `serverInfo.name == "syllab"`、通知不回复、`ping`、`-32601` / `-32700`（id null）/ `-32600`（非对象、缺 method）/ `-32602`（未知工具、未知资源）、`tools/list` 4 个工具与 schema、4 个 `tools/call` 成功（结果与 CLI 输出逐字一致）与 `isError` 路径（坏工作区、缺参、多余字段、坏课号、找不到课号、参数非对象、内部异常）、`resources/list` 只列存在文件、`resources/read` 全文与未知/缺文件 uri、`serve` 的 `StringIO` 冒烟（合法 JSON-RPC 行、EOF 返回 0、BOM、空行、通知与坏 JSON）以及 CLI 入口的工作区优先级、无效工作区 exit 2、启动行只进 stderr、stdout 只有 JSON-RPC。
- `scripts/verify.py`：`COMMANDS` 加 `mcp`（断言名「help 列出 15 个命令」），新增「mcp stdio 三连调用」断言（子进程 `syllab mcp examples/c51-course`，stdin 喂 `initialize` + `tools/list` + `tools/call syllab_handoff`，逐行解析 stdout JSON-RPC：`serverInfo.name == "syllab"`、4 个工具、handoff 文本含 `# 交接包`、进程 exit 0）；断言 24 → 25 条。
- `syllab chat [工作区] [--model <名字>]`（P2-3，规格 `docs/direct.md`）：可选直连模式。只读 `SYLLAB_API_BASE` / `SYLLAB_API_KEY` / `SYLLAB_MODEL`（`SYLLAB_TIMEOUT` 可选，默认 60 秒），缺必填项时打印「未配置直连模式：缺少 …」+ 设置示例 + 「不配置也能继续用外部 Agent + `syllab handoff`」并以 exit 2 退出（其它命令不读这些变量）；`<工作区>/handoff.md` 不存在时先用 `handoff.build_handoff` 生成写盘，存在则直接读；启动三行（模型 @ 主机、系统提示词字数、`/help` 提示），REPL 支持 `/help`、`/model [名字]`、`/handoff`、`/exit`（`/quit` 同），EOF / Ctrl+C 正常退出 0；普通输入走标准库 `urllib` 非流式 POST `{BASE 去尾斜杠}/chat/completions`（`Authorization: Bearer <KEY>`，体 `{"model","messages"}`，system = handoff 全文 + 固定结尾句，带本会话内存历史），成功打印回答并追加历史、失败给中文原因（非 200 / 超时 / 网络错 / 非 JSON）后继续循环且不计入历史；对话不写任何文件，错误信息里的 key 打码。
- `src/syllab/model_guard.py`：换模型防呆状态机 `ModelGuard`（`current` / `previous` / `alert` / `input_since_switch`），`switch_to(new)` 只返回 `none` / `warning` / `cleared`——同模型 `none`；未输入新内容就切回上一个模型 `cleared`（解除告警）；其它 `warning`；`record_input()` 标记有新输入，`state()` 返回四字段快照。纯逻辑无 IO，只在直连模式内使用。
- `tests/test_model_guard.py`（7 例）+ `tests/test_chat.py`（20 例）：三事件、有输入后切回仍告警、`state()` 字段与初始 `alert=False`；chat 的未配置 exit 2 与提示、三行启动、handoff 生成 / 复用为系统提示词、`/help`、`/handoff` 绝对路径、`/model` 当前与告警与解除、有输入后不再解除、请求体（system = handoff + 固定结尾、user 文本、URL `{base}/chat/completions`、`Bearer` 头、非流式）与回答打印、内存历史、失败中文提示不崩且不入历史、`/exit` 与 `/quit` 与 EOF exit 0、`--model` 覆盖、空行跳过、HTTP 401 打码、非 JSON / 500 / 超时提示。全部不真联网（monkeypatch `cli._chat_post` 与假 `urlopen`）。
- `scripts/verify.py`：`COMMANDS` 加 `chat`（断言名「help 列出 14 个命令」），新增「清掉 `SYLLAB_API_*` 后 `chat examples/c51-course` exit 2 且输出含「未配置」」断言；`run()` 支持 `env_overrides`（值为 `None` 时删除该变量）。断言 23 → 24 条。
- `syllab handoff [工作区] [--out <路径>] [--stdout] [--json]`：读 MISSION / syllabus / records / 笔记 / glossary，确定性生成 7 节交接包 `handoff.md`（四问速答 / 使命 / 进度 / 卡点与未解决笔记 / 下一步 / 教学口径与约束 / 术语表；全文 ≤ 4000 字，超限按 §7 → §2 → §4 笔记条数截断）；进度按 `records/^<课号>-.*\.md$` 判已完成、仅 `<课号>.jsonl` 无 record 判在学；卡点最近 3 条与下一步记录最近 2 条（各 120 字）；未解决笔记最多 8 条按 `(lesson, ts)` 倒序（quote 30 / note 60）；缺文件写占位（`（缺 MISSION.md）` / `- 暂无。`）；`--stdout` 不写文件，`--json` 输出 `{path,schema,chars,lessons_total,done,next,notes}`；退出码 0/2（工作区无效 / 笔记 JSON 损坏 / 无法写入）；`handoff.md` 加入 `_MANAGED_ROOT_FILES`，`syllab import` 跳过。
- `src/syllab/handoff.py`：`build_handoff(ws)` / `handoff_summary(ws)`；`plan_lessons` 抽到该模块供 `cli._plan_lessons` 反向调用（无循环 import），笔记用 `notes_store.read_notes`。
- `tests/test_handoff.py`（20 例）：7 节齐全与四问速答 4 行非空、进度 完成/在学/未开始（`.notes` 与 `notes`）、先补前置与全部完成、卡点最近 3 条与 120 字截断、下一步最近 2 条截断、笔记 ≤ 8 条倒序与 quote 空写法 / 30-60 截断、空工作区占位、`--stdout` 不写文件、`--json` 字段与 `--out`、重跑除生成时间外一致、`import` 跳过 `handoff.md`、无效工作区与坏笔记 exit 2、MISSION/边界/术语截断与 20 词上限、全文 4000 字上限与截断顺序。
- `scripts/verify.py` 增补 S2 断言（`handoff --stdout examples/c51-course` exit 0、7 个节标题齐全、四问速答 4 行非空、含 0001 与 0002、不写文件），断言 22 → 23 条，`--help` 命令数 12 → 13。
- `syllab doctor [工作区] [--json]`：8 项体检（workspace / notes-dir / python / pymupdf / pptx / docx / mineru / antiword），状态只用 `ok` / `missing` / `warn`，缺什么给一条可复制的修复命令；`--json` 输出 `{"ok","workspace","checks":[{id,status,detail,fix}]}`；不写文件、不联网；退出码 0 无缺失、1 有缺失、2 用法错误；antiword 只找到 Git for Windows 自带路径时提示 `setx SYLLAB_ANTIWORD`。
- `syllab setup [--group core|ocr|legacy-doc]... [--list] [--dry-run] [--yes]`：默认 `core`（pymupdf / python-pptx / python-docx），`ocr` 装 MinerU 且必须显式点名 + 确认（文案含「GB 级、首次运行下载、可设 SYLLAB_MINERU 跳过」），`legacy-doc` 探测 PATH / `SYLLAB_ANTIWORD` / Git 自带路径 → 确认后 `setx SYLLAB_ANTIWORD` 或打印 apt/brew/pacman 安装命令；pip 优先 `[解释器, -m, pip, install]`，无 pip 有 uv 时退回 `uv pip install --python`，都没有则打印替代命令 exit 1；`--dry-run` 只打印计划，答 N 打印「已取消」exit 0。
- `tests/test_setup_doctor.py`（23 例）：doctor 的 8 项状态与 0/1/2 退出码、`--json` 结构、notes-dir 与 Git antiword 的 warn、不写文件；setup 的 `--list`、默认组、`--dry-run`、未知组 exit 2、答 N 取消、答 y / `--yes` 执行（mock 命令）、pip 缺失走 uv、都缺 exit 1、legacy-doc 已就绪 / setx / 平台提示。
- `scripts/verify.py` 增补 3 条断言（`doctor examples/c51-course` exit 0 且含 `ok`、`setup --list` 列出三组、`setup --dry-run --group core` exit 0 且含 `pip`），断言 19 → 22 条，`--help` 命令数 10 → 12。
- 模板 `notes-panel.js` 的 `<textarea>` 加 `maxlength="2000"`，与笔记正文上限对齐（P1-4 评审 S5）。
- `syllab serve [--workspace <工作区>] [--host 127.0.0.1] [--port 8765]`：本地笔记服务（只绑 loopback，端口占用中文报错 exit 2），静态托管 `<工作区>/lessons/`、`assets/` 并暴露 `/api/health`、`/api/notes`。
- `syllab notes import <文件.jsonl> [--workspace <工作区>] [--json]`：逐行读离线队列，坏行跳过并记 `第 N 行：原因`，合法行整批并入 `.notes/*.jsonl`（补 `v:2` / `id` / `source:"page"` / `synced:true`，缺课号按文件名前缀补），按 id 与内容指纹幂等去重；退出码 0/1/2。
- `syllab review` 末尾追加 `## 笔记`：按 `(lesson, ts)` 排序，`- [0001] “<quote 40 字>” → <note 80 字>`，无笔记写 `- 暂无。`。
- `syllab export` 新增 `site/review.html`（最小 Markdown 渲染 + HTML 转义 + 「← 返回首页」），首页加「复习清单」链接；不复制 `.notes/` 原文。
- 页面 `notes-panel.js`：保存组装 schema v2 笔记并 `POST /api/notes`；失败进 `localStorage["syllab.notes.queue"]` 并提示「已暂存本机（未同步）」；载入自动 flush；队列非空时可「导出 JSONL」（`syllab-notes-<YYYYMMDD-HHmm>.jsonl`）。
- `tests/test_notes_cli.py`：覆盖 `notes import`（合法 / 重复 / 非法行 / 坏 JSON / 补 id / 文件名补课号 / exit 0-1-2 / `--json`）、`notes --json` 兼容、`review` 笔记节（截断、空态、排序、坏文件 exit 2）、`export` 的 `review.html`（内容、链接、转义、缺文件提示）与 `serve` 非 loopback 校验。
- `scripts/verify.py` 增补 S3 断言（`scripts/s3_scenario.py` exit 0 且输出「S3 通过 8/8」），断言 18 → 19 条，`--help` 命令数 9 → 10。
- `syllab import <输入>... [--workspace <工作区>] [--offline] [--json]`：原件进 `resources/raw/`（SHA-256 全局唯一作幂等键：同内容不同文件名跳过并提示已登记来源；同名不同内容存 `<stem>.<sha8><suffix>`，旧行 `待处理` / `需 OCR` 时同名修复），转换产物进 `resources/md/`（默认 `<stem>.md`，同 stem 不同扩展名冲突时 `<stem>.<ext>.md` / `<stem>.<sha8>.md`；首行溯源注释），`RESOURCES.md` 维护 schema 2 的 `## 导入资料` 7 列表（同一 SHA-256 只一行）；重复运行幂等、坏文件不中断、输入含工作区受管路径时跳过（过滤后为空 exit 2）、`--offline` 下扫描 PDF 不跑 OCR 直接 `需 OCR`、退出码 0/1/2、临时文件 + `os.replace` 原子写与 `RESOURCES.md.lock`。
- `init` 模板新增 `resources/raw/.gitkeep`、`resources/md/.gitkeep`，`RESOURCES.md` 标题下加 `> schema: 2`，文末加 `## 导入资料` 7 列表头。
- `tests/test_import.py`：覆盖探测路由、幂等重跑、坏文件不中断、RESOURCES 行完整与用途保留、同名不同内容与同名修复（`待处理` / `需 OCR`）、SHA-256 全局去重（跨文件名与单批）、md 名冲突（`<stem>.<ext>.md` / `<stem>.<sha8>.md` / `--json` 的 `md` 字段）、受管路径跳过与空输入 exit 2、`--offline` 屏蔽 MinerU、`--json`、锁超时与用法错误。
- `scripts/verify.py` 增补 `docs/import.md` §9 的 S1 摄取断言（坏文件不中断、幂等重跑、`--offline`、init 模板）；断言 14 → 18 条，`--help` 命令数 8 → 9。
- 验证技能 `.agents/skills/verify-syllab/`（SKILL.md + `references/feature-map.md`）、`scripts/verify.py`、`just verify` 与 `docs/verify.md`：一条命令产出 `verify-report/`（不入库）。
- TRAE 项目规则 `.trae/rules/project_rules.md` 改为产品开发规则（uv run、测试驱动、验证口径）。
- 项目最终目标 `docs/项目目标.md`（reframe 输出：12 术语、3 邻域、约束、P0–P4、S1–S4 验收）+ `docs/决策记录.md` ADR-011；README Roadmap 改为指向该文件。
- 项目规则补 3 行（多文件改动先列 3–5 步计划；改坏先写能变红的复现命令；对外文案/评审结论引 `verify-report` 或文件行）；`verify-syllab` description 精简为 29 字。

### Changed

- `src/syllab/mcp_server.py` 声明式重构（P3-3）：用 `_ToolSpec` 注册表统一收敛 4 个工具的定义、校验与 CLI 参数映射，`tools/list` 返回深拷贝防外部就地修改；`resources/list` 与 `resources/read` 复用 `_resolve_resource_path` 做工作区边界校验（防符号链接逃逸）；`resources/read` 内部异常改返回标准 JSON-RPC `-32603`；移除 `serve()` 冗余首行 BOM 逻辑；README / 验证技能 / 功能地图同步测试数 292 → 319、覆盖率 85% → 87%，`tests/test_mcp_server.py` 49 → 76 例。
- README / 验证手册 / 验证技能 / 功能地图同步断言数 25 → 26、测试数 289 → 292；README「MCP 接入（stdio）」小节补 `init` 生成的 `.mcp.json` 与 `docs/mcp-connect.md` 链接，「快速开始」的 `init` 说明补工作区根带 `.mcp.json`。
- README / 落地页 / 验证手册 / 验证技能 / 功能地图 / 项目规则同步命令数 14 → 15、断言数 24 → 25、测试数 240 → 289；README 新增「MCP 接入（stdio）」小节（4 工具表 + 4 资源 + 宿主 `mcpServers` 配置片段）与限制段「MCP 只做 stdio」；`docs/index.html` 把 `mcp` 从「还没做」移到已验证。
- README / 落地页 / 验证手册 / 验证技能 / 功能地图同步命令数 13 → 14、断言数 23 → 24、测试数 205 → 232；README 新增「直连模式（可选）」小节与环境变量表，限制段「不接 LLM API」改写为「默认 + 可选 `chat`」；`docs/index.html` 把直连模式与换模型防呆从「还没做」移到已验证。
- README / 落地页 / 验证技能 / 功能地图同步命令数 12 → 13、断言数 22 → 23、测试数 185 → 205；`docs/index.html` 把 `handoff` 从「还没做」移到「已验证」（可选直连模式与换模型防呆、`mcp` 仍未做）。
- `syllab init` 模板不再预建 `notes/`（删 `templates/course/notes/.gitkeep`，按 `docs/notes.md` §2.1）：新工作区首次保存笔记写 `.notes/`；旧工作区与 `examples/c51-course` 的 `notes/` 仍按兼容规则读取。
- README / 落地页 / 验证技能 / 功能地图同步命令数 10 → 12、断言数 19 → 22、测试数 157 → 185。
- `syllab notes` 新增 `import` 分派与 `--workspace` 选项，同时保留 `syllab notes <工作区> --json` 旧写法（`--json` 放在位置参数后仍生效）。
- 落地页与 README 命令计数 9 → 10；README「笔记不落盘到 CLI」的限制改写为现状（起 `serve` 直接落盘，`file://` 走队列 + `notes import`）。
- `scanned.pdf` fixture 改为位图化的中英两行文字，MinerU OCR 可识别出正文；`docs/import.md` §4 补充 `SYLLAB_MINERU` / `SYLLAB_ANTIWORD` 等环境变量示例；`RESOURCES.md` 导入表分隔行与模板统一为 `|---|---|...|`。
- 落地页命令计数对齐为 9 个命令；`pytest` 的 antiword 用例在配置 `SYLLAB_ANTIWORD` 后可运行（中文输出在 Windows antiword 下会变 `?`，断言只校验英文行）。

### Fixed

- `syllab mcp` 协议与 Windows 传输边界修复（P3-3）：`stdout` 显式 `reconfigure(encoding="utf-8", newline="\n")` 固定 LF 帧（避免 Windows 默认 CRLF）；`stderr` 提前切 UTF-8；新增 `handle_raw_line` / `serve_stdio` 从二进制 stdin 逐行解码，坏 UTF-8 字节返回 `-32700` 而不再崩退出 1；`_write_response` 捕获 `BrokenPipeError` 与 `OSError(EPIPE/EINVAL)` 避免断管 Traceback；JSON-RPC 严格校验 `jsonrpc == "2.0"`、非法 `id`（布尔/对象/数组/非有限数）返回 `-32600`、非对象 `params` 返回 `-32602`、拒绝非标准 `NaN`/`Infinity`（`-32700` + `allow_nan=False`）；`mcp_server` 与 `cli.lesson` 课号正则由 `\d{4}` 收紧为 ASCII `[0-9]{4}`；`src/syllab/__init__.py` `__version__` 从 `0.1.0` 同步到 `0.2.0`；修正 `docs/mcp-connect.md` 错字「三步步」与排障/安全措辞、`README.md` 的 `syllab lesson 0002 <工作区>` 参数顺序、受管根文件补 `.mcp.json` 与目录说明。
- 页面笔记面板连不上本地服务时不再无提示：保存失败会把笔记推进队列并显示「已暂存本机（未同步）」，抽屉底部给出队列条数与「导出 JSONL」入口，下次载入自动 flush。
- `--offline` 真正屏蔽 MinerU：`importers.convert(path, *, offline=False)` 与 `pdf.convert` 透传 `offline`，无文本层的扫描 PDF 直接 `需 OCR`（reason 写明 `--offline` 跳过 OCR），不查找也不执行 MinerU。
- `syllab import` 跳过工作区受管路径（`resources/`、`lessons/`、`assets/`、`records/`、`reference/`、`notes/`、`.notes/`、`site/`、`.git/` 与根目录 `MISSION.md`、`syllabus.md`、`RESOURCES.md`、`review.md`、`AGENTS.md`），过滤后为空时打印「没有可导入的文件」并 exit 2，输入工作区本身不再把工程文件导进 `resources/raw/`。
- md 名冲突按 `docs/import.md` §2 解决：先到者占 `<stem>.md`，冲突者写 `<stem>.<ext>.md`，仍冲突用 `<stem>.<sha8>.md`；`--json` 的 `md` 字段给实际相对路径，同一 source 重跑沿用原名。
- SHA-256 改为全局幂等键：同 hash 不同文件名跳过（不复制 raw、不新增行，提示已登记来源），`RESOURCES.md` 导入表一个 hash 只一行；`已转换` 但 md 被删仍在原行重转。
- 同名新内容（SHA-256 变了）且旧行（来源为该原文件名）状态为 `待处理` / `需 OCR` 时走同名修复：旧 raw 归档 `<stem>.<旧sha8>.<ext>`，新 raw 用原名，原地更新旧行（SHA-256 / 类型 / 工具 / 状态，保留「用途」），不新增行；旧行 `已转换` 仍按新版本（新 raw `<stem>.<sha8>.<ext>` + 新行）。

## [0.2.0] - 2026-12-06

### Added

- 真实 C51 样例 `examples/c51-course`：3 课（定时器中断与 LED 跑马灯 / 六位数码管动态扫描 / 串口方式 1 与帧格式），共用 `lesson.css`、`lesson.js`、笔记面板、术语表，每课 3 道练习；附 3 张 1920×1080 课节截图。
- `check` 演示坏样例 `examples/broken-course`：1 课、恰好 4 个错误（R1 公式残留 / R2 笔记面板 / R3 练习 / R5 前向引用）。
- 4 个命令从占位改为可用：`plan`（按依赖顺序列课节，支持 `--json`）、`notes`（按课号汇总 `.notes/*.jsonl`，不存在时回退 `notes/`，支持 `--json`）、`review`（生成「学会了 / 卡点 / 下一步」复习清单）、`lesson`（只打印生成提示词与验收标准，不写文件）。
- 课节模板 v2：`src/syllab/templates/course` 采用 eyebrow → h1 → 学完能做什么 → 结论 → 图 → 公式盒 → 练习 → 现象/根因/修法 → 来源；新增 `assets/lesson.css`、`assets/quiz.js`；加 `@page` 与 `break-inside: avoid` 打印样式、390px 响应式。
- 落地页 v2：`docs/index.html` 改为证据仪表盘 + 元件丝印；两套 1200×1600 海报源文件 `docs/assets/poster-silkscreen.html`、`docs/assets/poster-redgreen.html`。
- `docs/演示脚本.md`：45–60 秒保底版与 90 秒完整版分镜。
- 工程化：`uv` 环境与锁文件、`ruff`、`pytest-cov`、`pre-commit`、GitHub Actions CI。
- 开发工具：`.editorconfig`、VS Code 推荐扩展与设置、`justfile`。

### Changed

- `plan` / `lesson` 同时解析列表式与 Markdown 表格写法的 `syllabus.md`。
- 模板课节 `notes-panel.js` 增加 `lesson` 字段、`aria-expanded` 与 Esc 关闭；`notes-panel.css` 修复 `[hidden]` 失效并对齐 v2 色板。

### Fixed

- 示例课节：练习反馈串题（选择器作用域）、0002 计数器初始化范围过窄、0003 波特率滑块在 115200 边界返回空值（上限改为当前配置可实现的 28800 bit/s）。

## [0.1.0] - 2026-12-05

### Added

- `syllab init` / `check` / `status` / `export` 四个可运行命令。
- `syllab check` 五条确定性规则：LaTeX 公式残留、笔记面板未挂载、quiz 数量不足、课号不连续、前向引用。
- 3 课课程样例（含一份故意写坏的样例，用于 before/after 演示）。
- GitHub Pages 演示站：<https://hugh-24041820.github.io/syllab/>
- 青空计划初赛 v1 作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
