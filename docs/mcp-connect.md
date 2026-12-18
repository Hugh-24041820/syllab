# 把课谱接进 MCP 宿主（接入指南）

> 对应 `syllab mcp`（协议与工具规格见 [`docs/mcp.md`](mcp.md)）。本文只讲**怎么接、怎么排障、怎么验收**，不改协议、不加依赖。

## 1. 前置：先让 `syllab` 命令能跑

宿主是通过 `command` 直接拉起子进程的，所以先确认这个命令在你的机器上可用：

```bash
uv tool install .        # 装成全局命令（推荐）
# 或
pip install -e .         # 开发态装进当前环境
syllab --help            # 能列出 15 个命令就绪
```

开发态不想装，就让宿主改用 `uv run` 启仓库里的入口：

```json
{
  "mcpServers": {
    "syllab": {
      "command": "uv",
      "args": ["run", "--directory", "<课谱仓库>", "syllab", "mcp", "<工作区绝对路径>"]
    }
  }
}
```

## 2. 通用配置片段

`command` + `args` 就够了，不需要端口、不需要 SSE：

```json
{
  "mcpServers": {
    "syllab": {
      "command": "syllab",
      "args": ["mcp", "."]
    }
  }
}
```

- `.` 的含义：宿主从**工作区根**启动子进程时 cwd 就是工作区，所以 `.` 生效。
- `syllab init` 生成的工作区根已经带一份 `.mcp.json`（内容就是上面这段），Claude Code 这类会读项目级 `.mcp.json` 的宿主可以直接用。
- 工作区不在 cwd 时，两种替代写法：
  - 直接写绝对路径：`"args": ["mcp", "D:/courses/c51-course"]`；
  - 或用 `SYLLAB_WORKSPACE` 兜底（位置参数 > 环境变量 > 当前目录）：

```json
{
  "mcpServers": {
    "syllab": {
      "command": "syllab",
      "args": ["mcp"],
      "env": { "SYLLAB_WORKSPACE": "D:/courses/c51-course" }
    }
  }
}
```

## 3. 各宿主怎么放

| 宿主 | 做法 |
|---|---|
| Claude Code | 把工作区根的 `.mcp.json` 留着即可（项目级配置）；也可在它的 mcpServers 配置里合并上面那段。入口以当前版本界面为准。 |
| TRAE | 在 MCP 设置里选「添加 / 手动配置」，把同一段 JSON 粘进去保存；以当前版本界面为准，不依赖固定菜单路径。 |
| 其它 stdio 宿主 | 任何支持 stdio 的 MCP 客户端都只认 `command` / `args` / 可选 `env`，照抄即可；不用配 HTTP/SSE。 |

接好后宿主里应出现 4 个工具：`syllab_check`、`syllab_status`、`syllab_lesson`、`syllab_handoff`；资源列表最多 4 个（`syllab://workspace/AGENTS.md`、`MISSION.md`、`syllabus.md`、`handoff.md`，文件存在才列）。

## 4. 排障

**先看启动行。** 服务启动时会往 stderr 打一行（stdout 只有 JSON-RPC）：

```text
课谱 MCP 服务（stdio）· 工作区：<绝对路径> · 协议：2024-11-05
```

看到它说明进程起来了、工作区也解析对了；路径不对就先修配置。

**工具不出来，先手跑管道。** 用管道喂两条请求，正常应得到两行 JSON（第一行 `initialize` 结果，第二行工具列表）：

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | syllab mcp <工作区>
```

Windows PowerShell 下等价写法是把两行 JSON 作为字符串数组管道给 `syllab mcp <工作区>`；关键不是命令怎么写，而是**stdout 只有 JSON、没有别的文本**。

| 现象 | 原因 | 处理 |
|---|---|---|
| 退出码 2 | 工作区无效：路径不存在，或不含 `lessons/`（也不属于只含单个课程子目录的父目录） | 报错在 stderr；改用 `<课程目录>-course` 这一层 |
| 宿主里 0 个工具 | 宿主没读到这份 `.mcp.json`，或不是从工作区根启动 | 检查宿主配置位置；或把 `.` 换成绝对路径 |
| 宿主报 command not found | GUI 启动的宿主 PATH 与终端不同 | `command` 写绝对路径，或退回第 1 节的 `uv run --directory` 写法 |
| 工具能列但调用报错 | 课号不存在、工作区缺 `syllabus.md`，或启动后目录被改动 | `syllab_lesson` 的 `lesson` 必填 4 位 ASCII 数字课号，如 `"0002"` |

**兜底：** `SYLLAB_WORKSPACE` 环境变量可以代替位置参数，适合把同一段配置复用到多个工作区。

## 5. 安全与只读边界

- 4 个工具都是**只读等价**：`syllab_check` / `syllab_status` / `syllab_lesson` 只打印等价 CLI 的输出，`syllab_handoff` 走 `--stdout`、**不写** `handoff.md`。
- resources 只读固定的 4 个文件，不列目录、不写盘。
- 服务是本机 stdio 子进程：不开端口、不主动联网。课谱里唯一会直接调用 LLM API 的仍是可选的 `syllab chat`。
- `isError` 对应等价 CLI 的退出码：`syllab_check` 在有规范错误时是 `true`，那是「检查不通过」，不是服务崩了。如果宿主环境透传了 `FORCE_COLOR=1` 导致工具文本含 ANSI 转义码，可在配置 `env` 中加 `"NO_COLOR": "1"`。

## 6. S4 验收：宿主结果与终端一致

1. 在宿主里发一句：「用 syllab_check 检查这个工作区」。
2. 终端跑 `syllab check <工作区>`，把两边输出逐行对照——应当一致（`isError` 对应退出码非 0）。
3. 再让宿主调 `syllab_handoff`，结果应以 `# 交接包` 开头（与 `syllab handoff <工作区> --stdout` 相同）。

三步都对照过，才算「宿主接入可用」；只看到工具列表不算。
