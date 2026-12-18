# P1-3 规格：`syllab doctor` 与 `syllab setup`

> 2026-12-18（Hermes，P1-3 规格卡）。依据：`docs/项目目标.md` §2 术语 9（环境预置 + 预检）、§5 支撑、防呆清单；`tasks/05-目标落地/工作分配.md` §5 P1-3。

## 0. 一句话

`syllab doctor` 体检工作区与可选工具，缺什么用中文写清并给一条可复制的修复命令；`syllab setup` 按工具组装（默认只装轻的 `core`，重模型 `ocr` 必须显式点名 + 二次确认，`--dry-run` 只打印命令）。

## 1. 工具组（固定三组）

| 组 | 内容 | 体积/风险 | setup 动作 |
|---|---|---|---|
| `core`（默认） | `pymupdf`、`python-pptx`、`python-docx`（对应 import 文本层 PDF / PPTX / DOCX） | 轻 | 用当前解释器 pip 安装 |
| `ocr` | MinerU（扫描 PDF OCR） | 重（GB 级模型，首次运行下载） | pip 安装；必须显式 `--group ocr` + 确认 |
| `legacy-doc` | antiword（旧 `.doc`） | 小 | 不 pip：找本机已有（PATH / `SYLLAB_ANTIWORD` / Git for Windows 自带路径）→ 设置或提示 `SYLLAB_ANTIWORD`；找不到给平台安装命令 |

检测口径（复用既有实现，别新写一套）：

- `core` 三包：`importlib.metadata.version("pymupdf" | "python-pptx" | "python-docx")`。
- MinerU：`src/syllab/importers/ocr.py` 的 `find_mineru()`；antiword：`importers/doc.py` 的 `find_antiword()`（都会先看 env `SYLLAB_MINERU` / `SYLLAB_ANTIWORD`）。
- antiword 额外探测 Git for Windows 常见位置（只探测、不改 PATH）：`%ProgramFiles%\Git\mingw64\bin\antiword.exe`、`%ProgramFiles%\Git\ucrt64\bin\antiword.exe`、`%ProgramFiles%\Git\usr\bin\antiword.exe`（`ProgramFiles` 缺省用 `C:\Program Files`）。

## 2. `syllab doctor [工作区] [--json]`

- 人读：表 4 列「项目｜状态｜说明｜修复命令」+ 末尾汇总 `共 N 项：X 通过，Y 缺失，Z 可选未装`（中文，`COLUMNS=80` 不折行）。
- 检查项（顺序固定）：

| id | 说明 | 判定 | 状态 | 修复命令（fix） |
|---|---|---|---|---|
| `workspace` | 工作区有效：`MISSION.md`、`syllabus.md`、`lessons/` 都在 | 缺任一 → missing | | `syllab init <课程> --path <目录>`（或进到课程目录） |
| `notes-dir` | 笔记目录：`notes/` 或 `.notes/` 存在 | ok 写实际目录；都没有 → warn「首次保存笔记会自动创建 `.notes/`」 | | — |
| `python` | Python ≥ 3.11（运行中解释器） | 显示版本；不满足 → missing | | 升级到 Python 3.11+ |
| `pymupdf` | 文本层 PDF | 包版本；缺 → missing | | `syllab setup --group core` |
| `pptx` | python-pptx（PPTX） | 同上 | | `syllab setup --group core` |
| `docx` | python-docx（DOCX） | 同上 | | `syllab setup --group core` |
| `mineru` | 扫描 PDF OCR（可选） | 找到 → ok（路径）；缺 → warn | | `syllab setup --group ocr`（说明：GB 级模型，首次运行下载；已有安装可设 `SYLLAB_MINERU`） |
| `antiword` | 旧 `.doc`（可选） | 找到 → ok（版/路径）；只在 Git 路径找到 → warn，fix 给 `setx SYLLAB_ANTIWORD "<path>"`（PowerShell）或 `syllab setup --group legacy-doc`；完全没找到 → warn，fix `syllab setup --group legacy-doc` | | 见左 |

- 状态词只用三个：`ok` / `missing`（错误级）/ `warn`（可选未装，不影响退出码）。
- 退出码：`0` 无 `missing`；`1` 有 `missing`（workspace / python / core 包缺）；`2` 用法错误（工作区不存在等）。
- `--json`：`{"ok": true|false, "workspace": "<目录名>", "checks": [{"id": "pymupdf", "status": "ok|missing|warn", "detail": "1.24.x", "fix": "syllab setup --group core"}, ...]}`
- doctor 不写文件、不联网、不装东西。

## 3. `syllab setup [--group <core|ocr|legacy-doc>]... [--list] [--dry-run] [--yes]`

- `--list`：列出三组（组名｜包含｜状态 已装/缺｜体积提示），exit 0。
- `--group` 可重复；没给 `--group` 也没有 `--list` → 默认 `core`；未知组名 → 中文报错 + exit 2。
- 每组先出「计划」：要执行的命令（argv 数组）或说明；`--dry-run` 只打印计划（中文 + 可复制命令），不执行，exit 0。
- 交互确认：非 `--yes` → 先显示将执行的命令，再 `typer.confirm("执行以上命令？")`；答 N → 打印「已取消」exit 0（什么都不做）。
- 执行规则：
  - pip 安装：优先 `[sys.executable, "-m", "pip", "install", *pkgs]`；pip 不可用（如 uv venv 无 pip）→ 若 `shutil.which("uv")` 有则 `[uv, "pip", "install", "--python", sys.executable, *pkgs]`；都没有 → 打印可复制的替代命令并 exit 1。
  - `ocr` 组确认文案必须含：「MinerU 体积大（GB 级）、首次运行会下载模型、耗时较长；已有安装可设 SYLLAB_MINERU 跳过安装」。
  - `legacy-doc`：已装 → 打印「已就绪（版本）」，exit 0；未装但找到 Git 自带 → Windows 执行 `setx SYLLAB_ANTIWORD "<path>"`（确认后；`setx` 失败则打印该命令让用户手动执行）并提示「新开终端生效」；找不到 → 打印平台安装命令（Ubuntu `sudo apt-get install -y antiword`；macOS `brew install antiword`；MSYS2 `pacman -S antiword`），exit 0（未失败）。
- 输出汇总：`完成：<组> 已装 | 已就绪 | 已取消`；退出码：`0` 成功或已就绪或用户取消；`1` 有命令执行失败 / 安装后仍缺；`2` 用法错误。

## 4. 防呆与边界

- 不静默装/改任何东西：不带 `--yes` 一律先确认；`--dry-run` 只打印。
- 不自动装 MinerU：只有显式 `--group ocr` + 确认才执行。
- 不联网查版本、不写工作区文件、不改 PATH（唯一写用户环境变量的是 `setx SYLLAB_ANTIWORD`，Windows，确认后）。
- 中文报错 + 退出码；输出适配 `COLUMNS=80`。

## 5. 验收（缺工具 / 装好两种状态）

1. 缺 core 包：单测 monkeypatch 包缺失 → `doctor` 对应行 `missing`、fix 为 `syllab setup --group core`、exit 1；`--json` 里 `ok:false`。
2. 装好（本仓 `.venv`）：`uv run syllab doctor examples/c51-course` → core 三行 ok；mineru / antiword 视本机（有 → ok；无 → warn）；exit 0。
3. `syllab setup --list` → 三组齐全；`--dry-run --group core` → 只打印命令（含 `pip` 或 `uv pip`）、不执行；`--group nope` → exit 2；`--yes` 不弹确认。
4. 已装齐时真实 `uv run syllab setup --group core --yes` → 0 或显示已就绪（不把环境弄坏）。
5. `scripts/verify.py`：`COMMANDS` 加 `setup`、`doctor`（断言名「help 列出 12 个命令」）；增补断言：`doctor examples/c51-course` exit 0 且输出含 `ok`；`setup --list` exit 0 且列出三组；`setup --dry-run --group core` exit 0 且输出含 `pip`。
6. 单测 `tests/test_setup_doctor.py`（typer `CliRunner`）：状态判定（monkeypatch 缺包 / `find_mineru` 返回 None / Git 路径存在）、exit code 0/1/2、`--json` 结构、`--list`、`--dry-run`、未知组、确认答 N 取消、确认答 y 执行（monkeypatch subprocess 不真装）。

## 6. 本轮默认（未单独确认，可改）

- 三组名 `core` / `ocr` / `legacy-doc`；默认组 `core`。
- doctor 退出码只看错误级（workspace / python / core 包）；可选缺只 `warn`。
- `--json` 只给 doctor。
- `legacy-doc` 不改 PATH，只在确认后 `setx SYLLAB_ANTIWORD`（Windows）或打印命令。
- 命令数 10 → 12（`setup`、`doctor` 为顶层命令）。
