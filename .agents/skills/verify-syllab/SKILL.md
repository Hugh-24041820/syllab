---
name: verify-syllab
description: "改完课谱后先用：跑 just verify，把证据写进 verify-report/。"
---

# 验证课谱（verify-syllab）

课谱是纯本地 CLI + 静态 HTML 的产品，按需起一个只绑 127.0.0.1 的笔记服务；没有账号，默认不联网、不调模型。唯一的联网口是可选的 `syllab chat`：只有自己配了 `SYLLAB_API_*` 才会真发请求，验证时一律不配置（或只看未配置提示）。验证 = 真的把命令跑一遍，留退出码和输出。

```bash
just verify                      # 等价于下面这行，跑完写 verify-report/report.md 与 report.json
uv run python scripts/verify.py
```

只改某一处时，直接跑对应命令（都要 `uv run`，不要用全局 `python`）：

```bash
uv run syllab --help                        # 15 个命令都在
uv run syllab check examples/c51-course     # 好样例：exit 0，0 错误 0 提醒
uv run syllab check examples/broken-course  # 坏样例：exit 1，恰好 4 个错误
uv run syllab plan examples/c51-course      # exit 0，3 课按 0001 → 0002/0003
uv run syllab status examples/c51-course    # exit 0，一屏学习台
uv run syllab lesson 0001 examples/c51-course  # exit 0，只打印提示词，不写文件
uv run syllab handoff --stdout examples/c51-course  # 交接包：7 节、四问速答 4 行非空、含 0001/0002，不写文件
uv run syllab chat examples/c51-course      # 未配置 SYLLAB_API_* 时：exit 2，输出「未配置直连模式：缺少 …」
uv run syllab mcp examples/c51-course < /dev/null  # EOF 退出 0；启动行在 stderr，stdout 只有 JSON-RPC
uv run syllab doctor examples/c51-course    # 体检：exit 0，8 项 ok/warn
uv run syllab setup --list                  # 三组工具：已装 / 缺
uv run syllab setup --dry-run --group core  # 只打印安装计划，不执行
uv run pytest -q                            # 319 例：本机 PATH 无 antiword / 无符号链接权限时 317 passed、2 例跳过；覆盖率 87%
uv run ruff check . && uv run ruff format --check .
```

会写文件的命令（`init` / `review` / `export` / `import` / `serve` / `notes import` / `handoff` / `setup` / `chat`）不要在 `examples/` 上验证——`examples/c51-course/site/`、`resources/`、`RESOURCES.md`、`handoff.md` 与 `.notes/` 改动会进 git。`handoff` 验证用 `--stdout` 或临时副本；`chat` 只在临时工作区跑（缺 `handoff.md` 时它会生成一份），且不配 `SYLLAB_API_*`；`setup` 会真装依赖或写用户环境变量（`setx SYLLAB_ANTIWORD`），验证时用 `--dry-run` 或 `--list`。用临时目录：

```bash
uv run syllab init c51 --path <tmpdir>          # 生成 <tmpdir>/c51-course
uv run syllab check <tmpdir>/c51-course         # 模板故意留错：exit 1，4 个错误
uv run syllab review <tmpdir>/c51-course        # 写出 review.md（含 ## 笔记）
uv run syllab export <tmpdir>/c51-course        # 写出 site/index.html + site/review.html + site/lessons/*.html
uv run syllab import <inbox> --workspace <tmpdir>/c51-course  # 写 resources/raw、resources/md、RESOURCES.md
uv run syllab serve --workspace <tmpdir>/c51-course --port 8765  # 起本地笔记服务，Ctrl+C 停
uv run syllab notes import <queue.jsonl> --workspace <tmpdir>/c51-course  # 合并页面离线队列
uv run syllab handoff <tmpdir>/c51-course   # 写 handoff.md；加 --stdout 只打印不写
```

## Proof bar（什么才算证据）

- 贴真实命令输出与退出码，不手抄、不改数字，不写「应该通过」。`scripts/verify.py` 的 `report.json` 就是证据。
- 改了 `check` 规则：好样例必须仍 0 错、坏样例错误数与涉及的规则（R1/R2/R3/R4/R5）必须与断言一致。
- 改了 `init` 模板：`init` 出的工作区 `check` 必须仍是 4 个错误（0002 待修示例是故意的，别顺手修掉）；工作区根的 `.mcp.json` 必须存在且 `mcpServers.syllab.args == ["mcp", "."]`（`just verify` 已含这条断言），`syllab import <工作区>/.mcp.json` 应被当受管根文件跳过（exit 2「没有可导入的文件」）。
- 改了 `lesson`：跑前后 `examples/c51-course` 文件列表必须不变（它不写文件）。
- 改了演示站（`docs/index.html`）：用 `just serve` 起本地服务，在浏览器里看真实渲染，并截图存到 `verify-report/screenshots/`（不入库）。
- 改了课节模板或样式：检查公式没用 `$...$`、`notes-panel.*` 已引入、有 `.quiz` 块、没有前向引用——`check` 已覆盖这五条。
- 改了 `import`：`just verify` 的 4 条 S1 断言（坏文件不中断 / 幂等重跑 / `--offline` / init 模板）必须过；坏文件要标「待处理」且不中断整批。
- 改了笔记闭环：`uv run python scripts/s3_scenario.py` 必须 exit 0 并打印「S3 通过 8/8」；`just verify` 已含这条断言。手动链路是 `serve` → `POST /api/notes` → `.notes/*.jsonl` → `notes --json` → `review` 的 `## 笔记` → `export` 的 `review.html`。
- 改了 `doctor` / `setup`：`doctor examples/c51-course` 必须 0 缺失、exit 0（可选工具缺只 `warn`）；`setup --list` 必须列出三组；`setup --dry-run --group core` 必须含 `pip` 且不执行；已装齐时真实 `setup --group core --yes` 只能打印「已就绪」，不许动环境。
- 改了 `handoff`：`handoff --stdout examples/c51-course` 必须 exit 0，7 个节标题齐全、四问速答 4 行非空、含 `0001` 与 `0002`，且 `examples/c51-course` 不多出 `handoff.md`；`just verify` 已含这条 S2 断言，`tests/test_handoff.py` 覆盖状态判定、截断、排序与占位。
- 改了 `chat` / `model_guard`：不配 `SYLLAB_API_*` 时 `chat examples/c51-course` 必须 exit 2 且输出含「未配置」，其余 14 个命令不受影响；`tests/test_chat.py`（20 例）全程不联网（monkeypatch `_chat_post` 与假 `urlopen`），覆盖三行启动、`/help` / `/handoff` / `/model` 告警与解除、有输入后不再解除、请求体（system = handoff + 固定结尾）、失败中文提示且不入历史、`/exit` / EOF exit 0、key 打码；`tests/test_model_guard.py`（7 例）钉住 `none` / `warning` / `cleared` 与四字段状态。
- 改了 `mcp` / `mcp_server`：子进程喂 `initialize` + `tools/list` + `tools/call syllab_handoff` 三行，stdout 必须逐行是 JSON-RPC（`serverInfo.name == "syllab"`、4 个工具、handoff 文本含 `# 交接包`、exit 0，`just verify` 已含）；宿主怎么接见 `docs/mcp-connect.md`（`init` 生成的 `.mcp.json` 就是模板）；`tests/test_mcp_server.py`（76 例）覆盖 `initialize` 版本回显/回退、通知不回复、`ping`、`-32700` / `-32600` / `-32601` / `-32602` / `-32603`、Windows LF 帧、坏 UTF-8 与断管防崩、`jsonrpc` 与非对象 `params` 校验、非标准 `NaN`/`Infinity` 拒绝、ASCII 4 位课号、4 个 tools 成功与 `isError`（结果文本与 CLI 输出一致、`syllab_handoff` 不写 `handoff.md`）、`resources/list` 只列存在文件、`resources/read` 全文与未知 uri/符号链接防逃逸、`serve` / `serve_stdio` 多请求冒烟、CLI 工作区优先级与无效工作区 exit 2 且 stdout 无杂文本。

## 常见骗人处（Gotchas）

- `uv run syllab` 与 `python -m syllab` 走同一入口；直接用全局 `python3` 会找不到 `syllab`。
- Windows 下终端编码是 GBK，断言输出里的中文要用 `PYTHONIOENCODING=utf-8`（`verify.py` 已设）。
- `check` 的退出码：0 通过、1 有错误（坏样例是 1，不是失败）、2 用法错误（非法参数 / 非法课号）。
- `lesson` 的第一个参数是课号（4 位数字），工作区是第二个位置参数；顺序反了会报「课号必须是 4 位数字」。
- `notes` 读 `.notes/*.jsonl`（不存在回退 `notes/`）；起 `syllab serve` 时课节页保存会直接落盘，`file://` 打开或服务没起时进浏览器 localStorage 队列，要手动「导出 JSONL」再 `syllab notes import <文件>` 合并；空笔记是正常输出不是 bug。
- `export` 写 `<工作区>/site/`，不是仓库的 `docs/`；仓库的 `docs/` 是手维护的落地页。
- 生成物（`docs/assets/*.png`、`docs/assets/video/*`）不要手改；改 HTML 源再重渲染。
- `import` 退出码 1 不是崩溃：有 `待处理` / `需 OCR` 就是 1。本机无 MinerU → 扫描 PDF 标「需 OCR」；无 antiword → 旧 `.doc` 标「待处理」，所以去掉坏文件重跑仍可能是 1，按 `docs/import.md` §7 属正常；按 `docs/import.md` §4 配好 `SYLLAB_MINERU` / `SYLLAB_ANTIWORD` 后其余可转换，重跑为 exit 0。
- `doctor` 只有 `missing` 影响退出码（0 无缺失 / 1 有缺失 / 2 工作区不存在）；`mineru` / `antiword` 缺只 `warn`，不要当成失败。`setup` 不带 `--yes` 会等确认（交互输入 EOF 会 Abort），脚本里用 `--dry-run` 或 `--yes`；`--group ocr` 会下载 GB 级模型，验证时别真装。
- `handoff` 默认写 `<工作区>/handoff.md`（受管根文件，`syllab import` 跳过），验证 `examples/` 必须用 `--stdout`；除「生成时间」一行外输出确定性；缺文件写占位不是错误，笔记 JSON 损坏才 exit 2。
- `chat` 是唯一会真联网的命令：没配 `SYLLAB_API_*` 时 exit 2（这是正常路径，不是失败）；`<工作区>/handoff.md` 不存在时它会生成一份（等于偷偷跑了 `handoff`），所以别直接在 `examples/` 上跑；失败只打印中文原因、不退出 REPL，`/exit`、`/quit`、EOF、Ctrl+C 都是 exit 0；`--model` 只影响本次会话；对话不落盘，`syllab notes` / `review` 里看不到聊天内容。
- `mcp` 是长驻 stdio 进程：验证时用管道喂 JSON 行（EOF 自动退出 0），启动行只进 stderr、stdout 只有 JSON-RPC；`syllab_handoff` 走 `--stdout` 不写 `handoff.md`，可对 `examples/c51-course` 跑；`resources/list` 只列存在的固定 4 个文件；`isError` 跟等价 CLI 退出码（`check` 坏样例是 `true` 不是崩溃），参数错（缺 `lesson` / 多余字段 / 坏课号）是 `isError:true` 中文文本而不是 RPC error。

## 功能地图

行为清单见 [`references/feature-map.md`](references/feature-map.md)：每个命令 / 页面回答同样四个问题——有什么、用户怎么到达、怎么驱动验证、哪里常骗人。
