# 课谱验证手册

> 对应脚本 `scripts/verify.py`（`just verify`），报告写到 `verify-report/`（已在 `.gitignore`）。
> 一句话：**改完就跑，贴真实输出；跑不通就写「未验证」。**

## 怎么跑

```bash
just verify                      # 或 uv run python scripts/verify.py
uv run pytest -q                 # 只跑测试
uv run syllab check examples/c51-course   # 只查好样例
```

## 判断标准（26 条断言）

| 类别 | 断言 |
|---|---|
| 入口 | `syllab --help` exit 0，列出 init/plan/check/status/export/lesson/notes/review/import/serve/setup/doctor/handoff/chat/mcp |
| 测试 | `pytest -q` exit 0，无 failed |
| 静态 | `ruff check .` exit 0 |
| 好样例 | `check examples/c51-course` exit 0，输出「全部通过」「0 个错误」 |
| 坏样例 | `check examples/broken-course` exit 1，输出「4 个错误」，含 R1/R2/R3/R5 |
| 计划 | `plan examples/c51-course` exit 0，列出 0001/0002/0003 |
| 提示词 | `lesson 0001 examples/c51-course` exit 0，且工作区文件列表不变 |
| 学习台 | `status examples/c51-course` exit 0，输出「今日学习台」 |
| 笔记 | `notes examples/c51-course` exit 0 |
| 交接包 | `handoff --stdout examples/c51-course` exit 0，输出 7 个节标题、四问速答 4 行非空、含 0001 与 0002，且不写文件 |
| 直连 | 清掉 `SYLLAB_API_*` 后 `chat examples/c51-course` exit 2，输出含「未配置」与缺的变量名，不进入 REPL |
| 新建 | `init c51 --path <tmp>` exit 0，生成 MISSION.md / syllabus.md / lessons/ |
| 接入 | 新建工作区里有 `.mcp.json`，JSON 的 `mcpServers.syllab.args == ["mcp", "."]` |
| 模板 | 新建工作区 `check` exit 1，4 个错误 |
| 复习 | `review <tmp>` exit 0，写出 review.md |
| 导出 | `export <tmp>` exit 0，`site/index.html` + `site/lessons/*.html` ≥ 3 页 |
| 导入 | 临时工作区 `init` → `import <inbox> --workspace <tmp>/c51-course`（`scanned.pdf` / `slides.pptx` / `legacy.doc` / `broken.pdf`）exit 1；`resources/raw/` 4 件；`RESOURCES.md` 4 行齐全、状态词合法、broken=待处理、已转换项有可读 md |
| 幂等 | 去掉 `broken.pdf` 再跑：行数不增、输出含「跳过」；配好 `SYLLAB_MINERU` / `SYLLAB_ANTIWORD` 后其余全已转换 → exit 0（缺工具时按 `docs/import.md` §7 为 exit 1） |
| 离线 | `import <inbox> --workspace <tmp> --offline` exit 0，产出 `resources/md/plain.md` |
| 模板 | `init` 后含 `resources/raw/.gitkeep`、`resources/md/.gitkeep`，`RESOURCES.md` 含 `> schema: 2` |
| 闭环 | `python scripts/s3_scenario.py` exit 0，输出「S3 通过 8/8」（serve 起服务、`/api/notes` 落盘、`notes --json`、`review` 的 `## 笔记`、`export` 的 `review.html`、重复导入幂等） |
| 体检 | `doctor examples/c51-course` exit 0，输出含 `ok`（8 项：workspace / notes-dir / python / pymupdf / pptx / docx / mineru / antiword） |
| 工具组 | `setup --list` exit 0，列出 core / ocr / legacy-doc |
| 安装计划 | `setup --dry-run --group core` exit 0，输出含 `pip`，不执行安装 |
| MCP | 子进程 `syllab mcp examples/c51-course`，stdin 喂 `initialize` + `tools/list` + `tools/call syllab_handoff` 三行；stdout 逐行解析为 JSON-RPC：`serverInfo.name == "syllab"`、4 个工具、handoff 文本含 `# 交接包`，进程 exit 0 |
| 素材 | `docs/index.html`、`docs/assets/{poster,lesson,status}.png` 存在 |

## 退出码约定

| 命令 | 0 | 1 | 2 |
|---|---|---|---|
| `check` | 没有错误 | 有错误（坏样例就是 1） | 用法错误 |
| `import` | 全部成功或跳过 | 至少一个 `待处理` / `需 OCR` | 用法错误（输入/工作区不存在、过滤后没有可导入文件、锁超时） |
| `notes import` | 全部成功（含重复跳过） | 有非法行被跳过 | 用法错误（文件不存在 / 工作区无效） |
| `doctor` | 没有 `missing`（可选工具缺只 `warn`） | 有 `missing`（工作区 / Python / core 包） | 用法错误（工作区不存在） |
| `setup` | 成功 / 已就绪 / 用户取消 | 有命令执行失败，或安装后仍缺 | 用法错误（未知工具组） |
| `handoff` | 生成成功（`--stdout` 只打印） | — | 用法错误（工作区无效 / 笔记 JSON 损坏 / 无法写入） |
| `chat` | 正常退出（`/exit`、`/quit`、EOF、Ctrl+C） | — | 未配置 `SYLLAB_API_BASE` / `SYLLAB_API_KEY` / `SYLLAB_MODEL`，或工作区无效 |
| `mcp` | 正常退出（stdin EOF、Ctrl+C） | — | 用法错误（工作区无效 / 不存在） |
| 其他 | 成功 | 执行出错 | 用法错误 |

## 什么算证据

- 贴命令 + 退出码 + 输出尾部，或者直接引用 `verify-report/report.md`。不写「应该能过」。
- 改了页面要看渲染：`just serve` → 浏览器打开 <http://localhost:8000>，截图存 `verify-report/screenshots/`。
- 改了生成物？不行——改源文件（HTML）再重渲染，生成物不手改。

## 已知会骗人的地方

见 `.agents/skills/verify-syllab/SKILL.md` 的「常见骗人处」。
