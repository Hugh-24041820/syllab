# TRAE 会话 A（trae-core）交接

## 任务卡 A：v2-core

### plan

- 命令：`uv run pytest -q tests/test_plan.py`
- 退出码：0
- 关键输出：`4 passed`；覆盖表格输出、JSON、缺少 syllabus.md、空大纲。

### notes

- 命令：`uv run pytest -q tests/test_notes.py`
- 退出码：0
- 关键输出：`4 passed`；覆盖按课号分组、JSON 统计、空笔记目录、损坏 JSON 提示。
- 兼容：优先读取 `.notes/`，不存在时读取现有 `notes/`，避免破坏 `status` 的既有数据源。

### review

- 命令：`uv run pytest -q tests/test_review.py`
- 退出码：0
- 关键输出：`4 passed`；覆盖三类汇总、空记录生成、忽略标题与无效行、错误工作区提示。

### lesson

- 命令：`uv run pytest -q tests/test_lesson.py`
- 退出码：0
- 关键输出：`4 passed`；覆盖完整提示词、未知课号、缺少术语表、非法课号；确认不写文件。

## 收工：已完成

### 做到哪

- 任务卡 A（v2-core）四个命令均已从占位改为可用。
- `plan` / `notes` 支持 `--json`；`review` 空记录也可生成；`lesson` 只打印提示词，不写文件。
- 未改动 `check` 的五条规则，未新增依赖，未执行 Git 或 `just start/sync/end`。

### 改动文件

- `src/syllab/cli.py`
- `tests/test_plan.py`
- `tests/test_notes.py`
- `tests/test_review.py`
- `tests/test_lesson.py`
- `handoff/from-core.md`

### 验收记录

| 命令 | 退出码 | 关键输出 |
|---|---:|---|
| `uv run syllab plan examples/c51-course` | 0 | 输出 3 课表格，前置分别为 —、0001、0002 |
| `uv run syllab notes examples/c51-course` | 0 | 输出“还没有笔记” |
| `uv run syllab review examples/c51-course` | 0 | 生成 review.md，包含学会了/卡点/下一步 |
| `uv run syllab lesson 0002 examples/c51-course` | 0 | 输出标题、前置 0001、术语、quiz 与验收标准 |
| `uv run pytest -q` | 0 | `22 passed`，总覆盖率 `72%` |
| `uv run ruff check ...` | 0 | `All checks passed!` |
| `uv run ruff format --check ...` | 0 | `5 files already formatted` |
| `git diff --check` | 0 | 无空白错误 |

- 样例验收生成的 `examples/c51-course/review.md` 已删除，避免越权修改 `examples/**`。
- 工作区中其他会话对 `examples/**` 和模板的改动不属于本会话，未触碰。

### 未验证 / 没做

- 未执行 Git add/commit/push，未切分支，未运行 `just start/sync/end`。
- 未运行其他命令的全量手工验收（如 `check` / `export`）；其现有自动化测试随全量 pytest 通过。
- 未新增真实 `.notes/*.jsonl` 样例；笔记统计由测试夹具覆盖。

### 需要 Hermes / 集成会话做什么

- 合并各会话改动后重新跑全量 pytest、`check` 与 `export`，统一提交。
- 若课程页笔记服务实际写入 `notes/`，本命令已兼容；若写入 `.notes/`，则按任务卡优先读取。

## 2026-12-06 15:05 · Hermes 集成补丁

- 发现 `plan` / `lesson` 只解析列表式 `syllabus.md`，而 B 写的是 Markdown 表格；已在 `_plan_lessons` 里同时兼容表格写法。
- 新增 `tests/test_plan_reads_markdown_table`；`uv run syllab plan examples/c51-course` 现在输出 3 课，`lesson 0002` 正常。
- 这是 A/B 会话交界处的格式问题，不是 A 的实现错误；后续 `syllabus.md` 两种写法都可用。
