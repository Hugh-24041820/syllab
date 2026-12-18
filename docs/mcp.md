# P3 规格：MCP 服务 `syllab mcp`（stdio，标准库 JSON-RPC 2.0）

> 2026-12-19（Hermes，P3-1 规格卡）。依据：`docs/项目目标.md` §5 支柱 D（可扩展：MCP 服务 stdio，把 check / status / lesson / handoff 等以 tools 暴露给宿主；resources 暴露 AGENTS.md、syllabus 等只读上下文；独立入口 `syllab mcp`，不改现有 CLI 行为；约束 8 schema 带版本号）、§6 S4（宿主实测：宿主里调 MCP 的 check 与终端 CLI 一致）；`tasks/05-目标落地/工作分配.md` §7。
> 原则：**只用标准库**（不引 `mcp` SDK / 三方依赖）；**stdout 只走 JSON-RPC**（日志/诊断一律 stderr）；**不新建工作区状态文件**；工具结果 = 等价 CLI 命令的文本输出（`isError` 反映退出码非 0）。

## 1. 入口

- `syllab mcp [工作区]`（新增第 15 个顶层命令）
  - 工作区：位置参数 > 环境变量 `SYLLAB_WORKSPACE` > 当前目录；无效/不存在 → 中文报错 stderr + 退出码 2。
  - 启动时向 stderr 打一行：`课谱 MCP 服务（stdio）· 工作区：<绝对路径> · 协议：2024-11-05`；**stdout 不发任何非 JSON 文本**。
  - 传输：stdin 逐行读（UTF-8；首行容忍 BOM），每行一个 JSON-RPC 消息；空行跳过；stdout 每条响应一行（`json.dumps(obj, ensure_ascii=False, separators=(",", ":"))` + `\n`，立即 flush）。
  - stdin EOF → 退出 0；Ctrl+C → 退出 0。
  - 不改任何现有命令行为。

## 2. 协议（JSON-RPC 2.0 / MCP stdio 子集）

`initialize` 请求 → 响应：

```json
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"<客户端请求的版本，若在支持列表则回显，否则 2024-11-05>","capabilities":{"tools":{"listChanged":false},"resources":{"subscribe":false,"listChanged":false}},"serverInfo":{"name":"syllab","version":"<包版本>"}}}
```

- 支持版本列表：`2024-11-05`、`2025-03-26`、`2025-06-18`。
- 通知（无 `id`，如 `notifications/initialized`、`notifications/cancelled`）→ 不回复。
- `ping` → `{"jsonrpc":"2.0","id":N,"result":{}}`。
- 未知方法 → 错误码 `-32601`（`Method not found: <method>`）。
- 坏 JSON 行 → 错误码 `-32700`，`id: null`；非对象 / 缺 `method` → `-32600`。
- 未知工具名（tools/call）→ `-32602`（`未知工具：<name>`）；`resources/read` 未知 uri → `-32602`（`未知资源：<uri>`）。
- 参数校验失败（缺 lesson / 多余字段 / 类型不对）→ 不是 RPC error，而是 `{"content":[{"type":"text","text":"<中文说明>"}],"isError":true}`。
- 任一 handler 内部异常 → 捕获，返回 `isError:true` + 中文文案（服务不退出）。

## 3. Tools（`tools/list` 返回 4 个）

`inputSchema` 都是 `{"type":"object","properties":{…},"additionalProperties":false}`。

| 工具名 | 入参 | 等价 CLI | 结果文本 |
|---|---|---|---|
| `syllab_check` | `{}` | `syllab check <ws>` | 命令 stdout（+ stderr 若非空） |
| `syllab_status` | `{}` | `syllab status <ws>` | 同上 |
| `syllab_lesson` | `{"lesson": "0002"}`（必填，非空字符串） | `syllab lesson 0002 <ws>` | 同上（含该课教学提示词） |
| `syllab_handoff` | `{}` | `syllab handoff <ws> --stdout` | `handoff.md` 全文（不写盘） |

- 工具 `description`：中文一句话，点出何时用（如 `syllab_check`：`检查课程工作区（文件、约束、测验、资源登记），等价 CLI syllab check`）。
- `tools/call` 响应：`{"jsonrpc":"2.0","id":N,"result":{"content":[{"type":"text","text":"…"}],"isError":false|true}}`；**`isError` = 等价 CLI 退出码非 0**。
- 等价 CLI 输出必须在 `tools/call` 里保持一致（S4 验收：同一工作区，工具文本 == 终端 CLI 输出）；`syllab_lesson` 找不到课号时 `isError:true` + 中文说明。
- 实现建议：直接复用现有命令函数/CliRunner 捕获输出（不要复制业务逻辑）；把「运行候选命令→(exit_code, 输出文本)」收成一个内部函数，方便测试与未来扩展。

## 4. Resources（`resources/list` / `resources/read`）

- `resources/list` → 只列**存在**的固定文件（缺的跳过），uri 形如 `syllab://workspace/<相对路径>`：
  `AGENTS.md`、`MISSION.md`、`syllabus.md`、`handoff.md`（若已生成；不自动生成）。每项 `{"uri","name","description","mimeType":"text/markdown"}`。
- `resources/read` 入参 `{"uri": "syllab://workspace/syllabus.md"}` → `{"contents":[{"uri","mimeType":"text/markdown","text":"<文件全文>"}]}`；文件不在固定清单或不存在 → `-32602`。
- 只读，不写文件。

## 5. 结构 / 模块

- 新模块 `src/syllab/mcp_server.py`（纯函数 + 类均可）：`handle_message(ws: Path, message: dict) -> dict | None`（核心分发，便于单测）+ `serve(ws: Path, stdin, stdout) -> int`（循环读行写行）。
- `cli.py`：`mcp` 顶层命令（§1 工作区解析与启动打印，然后调 `serve`）；`verify.py` 的 `COMMANDS` 加 `"mcp"`（断言名「help 列出 15 个命令」）。
- 不新增依赖；不动 `handoff.py` / `notes_store.py` / `server.py` / `model_guard.py` 公开接口；不写任何新文件到工作区。

## 6. 测试与验收（P3-1，DeepSeek）

- `tests/test_mcp_server.py`（直接喂 `handle_message` + 一次子进程/管道式 `serve` 冒烟）：
  - `initialize` 回显/回退 protocolVersion、capabilities、serverInfo.name == "syllab"；
  - 通知不回复；`ping`；未知方法 → -32601；坏 JSON → -32700（id null）；非对象 → -32600；未知工具 → -32602；
  - `tools/list` 4 个工具、schema 有 `type`/`properties`/`additionalProperties`；
  - `tools/call`：4 个工具各一次 → `isError:false` 且文本含关键内容（check 的判定行 / status 的进度 / lesson 的课号标题 / handoff 的 `# 交接包`）；`syllab_check` 在造坏工作区时 `isError:true`；`syllab_lesson` 缺参/坏课号 → `isError:true` 中文说明；`syllab_lesson` 结果与 `cli` 同命令输出一致（摘一段比较）；
  - `resources/list` 只列存在文件；`resources/read` 返回全文；未知 uri → -32602；
  - `serve`：通过 `io.StringIO` 喂 `initialize` + `tools/list` 两行 → 读 stdout 两行都是合法 JSON-RPC、无杂文本；EOF 返回 0。
- `scripts/verify.py`：`COMMANDS` 加 `"mcp"`（`help 列出 15 个命令`）；新增断言：子进程 `syllab mcp examples/c51-course`，stdin 喂 `initialize` + `tools/list` + `tools/call syllab_handoff` 三行，stdout 逐行解析为 JSON-RPC，`initialize.result.serverInfo.name=="syllab"`、`tools/list` 含 4 个工具、`syllab_handoff` 文本含 `# 交接包`；进程正常退出 0。断言 24 → 25 条。
- 文档同步：README（命令表加 `mcp`；新增「MCP 接入（stdio）」小节：tools/resources 列 + 一个宿主配置片段；14→15 命令；测试计数）、CHANGELOG [Unreleased] Added、`docs/verify.md` 断言表（24→25）、`SKILL.md`、`feature-map.md`、`docs/index.html` 14→15（如涉及）；`.trae/rules/project_rules.md` 命令数同步（若写死）。
- 验收实跑（贴输出）：pytest（计数）、ruff check/format、mypy、`scripts/verify.py`（25/25）、`scripts/s3_scenario.py`（8/8）、以及一段手动管道演示：
  `printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{...}}\n{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n' | uv run python -m syllab mcp examples/c51-course`（贴 stdout 两行）。

## 7. 边界

- 不改 `docs/mcp.md`（本规格）与其它规格；不改现有 14 个命令行为；不引第三方依赖；不写 stdout 杂文本；不写工作区文件；不提交过程文件。

## 8. 本轮默认（未单独确认，可改）

- 命令名 `syllab mcp`；工具名 `syllab_check / syllab_status / syllab_lesson / syllab_handoff`；资源 uri `syllab://workspace/<相对路径>`（4 个固定文件，存在才列）。
- 工作区来源顺序：位置参数 > `SYLLAB_WORKSPACE` > cwd。
- `isError` 跟等价 CLI 退出码；未知工具/未知资源用 RPC error -32602；参数错用 `isError:true` 文本。
- 只做 stdio；不做 SSE/HTTP、不做 prompts、不做 sampling。
