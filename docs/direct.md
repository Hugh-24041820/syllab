# P2-3 规格：可选直连 LLM 模式（`syllab chat`）+ 换模型防呆

> 2026-12-19（Hermes，P2-3 规格卡）。依据：`docs/项目目标.md` §5 支柱 C（可选的直连 LLM 模式 / 换模型防呆只做在直连模式内）、§2 术语 10（防呆）、§5 支撑（防呆清单）；`tasks/05-目标落地/工作分配.md` §6 P2-3。
> 原则：**默认不启用、不配置就与现状一致**；不把 LLM 当必需依赖；对话只在内存，不落盘。

## 0. 一句话

配好 3 个环境变量（OpenAI 兼容 API）后，`syllab chat` 变成最小教学入口：本地 REPL，系统提示词 = `handoff.md` 全文，一问一答；`/model` 切模型走 `model_guard` 状态机——切模型先告警，未输入新内容就切回原模型则解除告警。不配置时命令只给中文提示，其余命令完全不受影响。

## 1. 配置（只读环境变量，不写文件、不打印 key）

| 变量 | 必填 | 说明 |
|---|---|---|
| `SYLLAB_API_BASE` | 是 | OpenAI 兼容 base url（如 `https://api.deepseek.com/v1`，末尾 `/` 可有可无） |
| `SYLLAB_API_KEY` | 是 | API key（不得写入任何文件、不得整段打印；报错里出现时要打码） |
| `SYLLAB_MODEL` | 是 | 默认模型名（如 `deepseek-chat`） |
| `SYLLAB_TIMEOUT` | 否 | 秒，默认 60 |

- 三样必填缺任一 → `syllab chat` 打印中文提示（缺哪个变量、怎么设、并说明「不配置也能继续用外部 Agent + `syllab handoff`」）→ 退出码 2。**其它命令完全不受影响**（不依赖这些变量）。

## 2. `syllab chat [工作区] [--model <名字>]`

- `--model` 覆盖 `SYLLAB_MODEL`（只影响本次会话）。
- 启动：
  - `<ws>/handoff.md` 不存在 → 调 `handoff.build_handoff(ws)` 生成并写盘，打印「已生成 handoff.md」；存在 → 直接读它（想刷新可先跑 `syllab handoff`）。
  - 打印 3 行（中文）：`课谱 · 直连模式：<model> @ <api_base 主机>`、`系统提示词：handoff.md（<N> 字）`、`输入 /help 看命令（/model <名字> 切模型、/handoff 看交接包路径、/exit 退出）`。
- 循环（`input("> ")`；EOF / Ctrl+C → 正常退出 0）：
  - 空行 → 跳过。
  - `/exit` `/quit` → 退出 0。
  - `/help` → 列 `/help`、`/model [名字]`、`/handoff`、`/exit`。
  - `/handoff` → 打印 `handoff.md` 的绝对路径。
  - `/model`（无参数）→ 打印 `当前模型：<x>；上一个模型：<y 或 —>；告警：<有/无>`。
  - `/model <名字>` → 调 `ModelGuard.switch_to(name)`，按事件打印：
    - `warning` → `⚠ 已切换模型：<old> → <new>。上下文不会迁移；新会话请先读 handoff.md（/handoff 看路径）。`
    - `cleared` → `已切回原模型 <name>，告警解除（期间没有新输入）。`
    - `none` → `当前已是 <name>。`
  - 其它输入 → 作为 user 消息发 API：`messages = [{"role":"system","content": 系统提示词}, ...本会话历史..., {"role":"user","content": text}]`；调用 `guard.record_input()`。
    - 系统提示词 = `handoff.md` 全文 + 固定结尾一句：`你是这门课的家教。先读上面的交接包；回答问题时按交接包里的教学口径与约束来；不编造来源与数据。`
    - 成功：把本轮 user/assistant 追加进内存历史，打印回答。
    - 失败（非 200 / 超时 / 网络错 / 响应不是 JSON）：中文错误提示（含状态码或原因），不崩溃，继续循环；这一轮不计入历史。
- 请求：`POST {BASE 去尾斜杠}/chat/completions`，头 `Authorization: Bearer <KEY>`、`Content-Type: application/json`，体 `{"model": 当前模型, "messages": [...]}`（**非流式**，标准库 `urllib.request`，不引新依赖）。
- 不做：对话不写 `.notes` / `records` / 任何文件；不重试、不流式、不自动选模型；不 `--json`。
- 退出码：`0` 正常退出（/exit、EOF、Ctrl+C）；`2` 未配置 / 工作区无效。

## 3. 换模型防呆状态机 `src/syllab/model_guard.py`

纯逻辑类（无 IO，可单测）：

- 状态：`current: str`、`previous: str | None = None`、`alert: bool = False`、`input_since_switch: bool = False`。
- `switch_to(new_model: str) -> str`，返回事件名（**只用这三个词**）：
  1. `new_model == current` → `none`。
  2. `alert and new_model == previous and not input_since_switch` → `current = new_model; previous = None; alert = False; input_since_switch = False` → `cleared`（未输入新内容就切回 → 解除）。
  3. 其它 → `previous = current; current = new_model; alert = True; input_since_switch = False` → `warning`。
- `record_input() -> None`：`input_since_switch = True`（一旦有新输入，切回不再解除；继续切别的模型仍 `warning`）。
- `state() -> dict`：`{"current": …, "previous": …, "alert": bool, "input_since_switch": bool}`。
- 语义：窗口内切模型 → 告警；未输入新内容就切回 → 解除；有输入后再切回 → 仍告警（`warning`）；防呆只作用于直连模式（外部 Agent 不监控模型切换）。
- 典型流程（对应 §4 用例）：`A → /model B` 得 `warning`；① 未发新输入就 `/model A` → `cleared`；② `/model B` 后**发过任意一条输入**再 `/model A` → 仍 `warning`（有输入后切回不解除；规则 3 会把 `input_since_switch` 重置为 False，但这次切换本身按 `warning` 处理）。

## 4. 验收与测试

- `tests/test_model_guard.py`：`none` / `warning` / `cleared` 三事件；有输入后切回不再 `cleared`（返回 `warning`）；`state()` 字段；初始 `alert=False`。
- `tests/test_chat.py`（typer `CliRunner` + monkeypatch 请求函数，**不真联网**）：
  - 未配置（清掉 env）→ exit 2、输出含缺的变量名与「handoff」；
  - 配置后：`/help`、`/handoff`、`/model`（当前/上一/告警）打印；`/model other` → 告警行；紧接着 `/model <原>` → 「告警解除」行；再 `/model other` → 发一条输入 → `/model <原>` → 仍告警（有输入后切回不解除）；
  - 普通输入 → 请求体含 system（handoff 内容）与 user 文本、打印回答；API 失败 → 中文提示且进程不崩；
  - `/exit`（与 EOF）→ exit 0；`--model` 覆盖 `SYLLAB_MODEL`。
- `scripts/verify.py`：`COMMANDS` 加 `chat`（断言名「help 列出 14 个命令」）；加断言：清掉 `SYLLAB_API_*` 后跑 `chat examples/c51-course` → exit 2 且输出含「未配置」。
- 文档同步：README（命令表加 `chat`；新增「直连模式（可选）」小节 + 环境变量表；13→14 命令；测试计数）、CHANGELOG [Unreleased] Added、`docs/verify.md` 断言表、`SKILL.md`、`feature-map.md`、`docs/index.html` 13→14（如涉及）。
- 手动演示记录：`tasks/05-目标落地/P2-3-演示记录.md`——无 key 路径（未配置提示、`/help`、`/model` 告警/解除）实跑输出；有 key 真跑一次截图/输出（可选，由用户做）。

## 5. 边界

- 不改 `docs/direct.md`、`docs/handoff.md`、`docs/notes.md`、`docs/setup.md`、`docs/import.md`（规格）；不改 `handoff.py`、`notes_store.py`、`server.py` 公开接口。
- 不写对话到磁盘；不打印完整 API key；不把 API 依赖加进 `[project].dependencies`（纯标准库 `urllib`）。
- 既有断言只改名 help 命令数那条 + 加新断言。

## 6. 本轮默认（未单独确认，可改）

- 命令名 `syllab chat`；环境变量名 `SYLLAB_API_BASE` / `SYLLAB_API_KEY` / `SYLLAB_MODEL` / `SYLLAB_TIMEOUT`。
- OpenAI 兼容 `/chat/completions`，非流式，`urllib.request`。
- 对话只存内存（不落盘）；`--model` 仅本次会话。
- 防呆事件名 `none` / `warning` / `cleared`。
