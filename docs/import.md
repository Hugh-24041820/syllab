# `syllab import` 摄取管线规格（P0-1 规格卡）

> 版本：v0.1 · 2026-12-18 · 起草：Hermes（青空计划黑客松 bot）· 状态：待用户过目，P0-2 / P0-3 按本文件开工。
> 依据：`docs/项目目标.md` §5 支柱 A、§6 S1、§9 本轮默认；`docs/决策记录.md` ADR-011。
> 术语：摄取管线、幂等摄取、来源溯源、确定性优先（见 `docs/项目目标.md` §2）。

## 0. 一句话

`syllab import <文件或目录> --workspace <工作区>`：原件进 `resources/raw/`（只增不改，SHA-256 去重），转换产物进 `resources/md/`（同名 `.md`），`RESOURCES.md` 的「导入资料」表追加一行（资料｜类型｜来源｜转换工具+版本｜状态｜用途｜SHA-256）。重复运行幂等；单文件失败不中断，该行标「待处理」。

## 1. 范围

**做（P0）**

- 适配器层：PDF 文本层、扫描 PDF（OCR）、PPTX、DOCX、旧 `.doc`、MD / HTML / TXT（P0-2，DeepSeek）
- `syllab import` 命令：探测路由、SHA-256 去重、幂等重跑、单文件失败不中断、`RESOURCES.md` 追加、`--offline`、缺工具提示（P0-3，TRAE）
- `init` 模板新增 `resources/raw/`、`resources/md/`（带 `.gitkeep`）与 `RESOURCES.md` 的 schema 标记
- `scripts/verify.py` 增补 S1 断言；README / CHANGELOG / `docs/verify.md` / `.agents/skills/verify-syllab` 同步
- 独立评审：坏文件 / 重复文件 / 中文路径 3 组输入（P0-4，Gemini）

**不做（P0 之外）**

- 不做 `syllab serve` / 笔记落盘（P1）、`handoff`（P2）、`mcp`（P3）
- 不做 Excel / CSV（P1）、音视频转写（不排期）、图片 OCR（次批）
- 不调用 LLM 改写正文，不编造内容；不默认安装重模型
- 不做服务化 / 多机并发

## 2. 目录约定

```
<course>-course/
  resources/
    raw/      原件（只增不改；import 复制进来）
    md/       转换产物（与 raw 同名 stem 的 .md）
  RESOURCES.md
```

- `resources/raw/<原文件名>`：原样复制，字节不变（sha256 与源文件一致）。
  - 同名已存在且 sha256 相同 → 跳过（幂等，不复制）。
  - 同名但 sha256 不同 → 新文件存 `<stem>.<sha8><suffix>`（如 `课件.a1b2c3d4.pdf`），不改旧文件；登记新行。**例外**：旧行为 `待处理` / `需 OCR` 时按 §6「同名修复」原地更新旧行。
- `resources/md/<stem>.md`：UTF-8；同一 source 重跑可覆盖（内容由管线确定性生成）。
  - **md 名冲突**（不同扩展名同 stem，如 `stemcol.md` + `stemcol.txt`）：先到者占 `<stem>.md`，冲突者改写 `<stem>.<ext>.md`（如 `stemcol.txt.md`）；仍冲突则用 `<stem>.<sha8>.md`。`--json` 的 `md` 字段给实际路径。
- 每个 md 第一行写溯源注释（普通 HTML 注释，纯文本可读）：

```html
<!-- syllab:import source="resources/raw/xxx.pptx" sha256="<64位小写>" tool="python-pptx 1.0.2" status="已转换" converted="2026-12-18T19:00:00+08:00" -->
```

- 输入：一个或多个文件 / 目录；目录递归全部子目录，按路径排序（确定性顺序）。
  - **跳过工作区受管路径**：`resources/`、`lessons/`、`assets/`、`records/`、`reference/`、`notes/`、`.notes/`、`site/`、`.git/` 下的文件，以及根目录的 `MISSION.md`、`syllabus.md`、`RESOURCES.md`、`review.md`、`AGENTS.md`（输入是工作区本身也不误导入）。过滤后没有可导入文件 → 退出码 2，提示「没有可导入的文件」。
  - `resources/raw/` 里已有的 `.md` 不重复导入（已登记来源则跳过）。

## 3. `RESOURCES.md` schema v2

- 首次 `import` 时在标题下补一行 `> schema: 2`（已有则不动）；旧的人工表原样保留，`import` 不改它。
- 新增二级标题 `## 导入资料`，其下为 7 列表格（由 `import` 维护，可手改「用途」列）：

| 资料 | 类型 | 来源 | 转换工具+版本 | 状态 | 用途 | SHA-256 |
|---|---|---|---|---|---|---|

- 列定义：
  - **资料**：原文件名（不含扩展名）
  - **类型**：`PDF` / `扫描PDF` / `PPTX` / `DOCX` / `DOC` / `MD` / `HTML` / `TXT` / `未知`
  - **来源**：`resources/raw/<文件名>`（相对工作区）
  - **转换工具+版本**：如 `pymupdf 1.24.10`、`MinerU 2.1.0`、`pandoc 3.10.1`、`python-pptx 1.0.2`、`antiword 0.37`、`markitdown 0.1.2`、`内置`（md/html/txt）、`—`（未转换）
  - **状态**（只用这三个词）：`已转换` / `待处理` / `需 OCR`
  - **用途**：默认 `待补充`；用户手改后 `import` 不覆盖
  - **SHA-256**：原件 64 位小写；**全局唯一**（幂等键：同一 SHA-256 只登记一行）
- 状态词定义：
  - `已转换`：`resources/md/<…>.md` 已写出（文件名按 §2 冲突规则）、非空、不是二进制
  - `需 OCR`：PDF 判定无文本层（扫描件），但本机没有可用 OCR 工具，或 `--offline` 下不跑 OCR
  - `待处理`：不支持格式、坏文件、转换异常（报告里写原因）

## 4. 探测与路由（确定性优先）

1. 扩展名初判 → 内容嗅探确认（`%PDF-`；ZIP 头 + `ppt/` 或 `word/`；OLE 头 `D0CF11E0`；UTF-8 文本）。
2. 两者冲突时以内容为准，输出一条提醒，走正确适配器。
3. 路由表：

| 判定 | 适配器 | 工具（优先复用本机已有） | 成功状态 | 缺工具 / 失败 |
|---|---|---|---|---|
| PDF 有文本层 | pdf-text | pymupdf（`fitz`）`get_text` 逐页 | 已转换 | — |
| PDF 无文本层 | pdf-ocr | MinerU（复用本机安装） | 已转换 | 无工具 → `需 OCR`；工具报错 → `待处理` |
| PPTX | pptx | python-pptx（正文 + 备注；表格尽量） | 已转换 | — |
| DOCX | docx | markitdown；不可用则 python-docx | 已转换 | `待处理` |
| DOC（OLE） | doc | antiword | 已转换 | 缺工具 → `待处理`（提示安装命令） |
| MD / HTML / TXT | plain | 内置（HTML 去标签转文本；md / txt 归一键） | 已转换 | — |
| 图片 / 旧 `.ppt` / 其它 | — | — | — | `待处理`（次批） |
| 坏文件 / 解析异常 | — | — | — | `待处理`（报告写原因） |

4. 文本层判定（默认，可调）：逐页抽字，平均每页可抽字符 **< 40** 视为无文本层。
5. 缺工具时在输出里给可复制修复命令，**不自动安装**。例：`缺 MinerU：见 docs/import.md §4 / 安装后重跑`。

### 环境变量

工具不在 `PATH` 里时，用环境变量指定可执行文件路径（仍不自动安装）：

| 变量 | 用途 | 示例 |
|---|---|---|
| `SYLLAB_MINERU` | 指定 MinerU 可执行文件 | `D:\MinerU\venv2\Scripts\mineru.exe` |
| `SYLLAB_ANTIWORD` | 指定 antiword 可执行文件 | `C:\Program Files\Git\mingw64\bin\antiword.exe` |

PowerShell 示例（本机 MinerU 走默认 hybrid-engine 后端，首次运行要等模型加载）：

```powershell
$env:CUDA_PATH = 'D:\MinerU\cuda-stub'
$env:HF_HUB_DISABLE_SYMLINKS = '1'
$env:MODELSCOPE_CACHE = 'D:\MinerU\models'
$env:SYLLAB_MINERU = 'D:\MinerU\venv2\Scripts\mineru.exe'
$env:SYLLAB_ANTIWORD = 'C:\Program Files\Git\mingw64\bin\antiword.exe'
```

- 缺 `CUDA_PATH` 时 MinerU 会报 `Can not find $env:CUDA_PATH`；按本机安装位置设置。
- 模型缓存路径用 `MODELSCOPE_CACHE` 指定；Windows 上建议同时设 `HF_HUB_DISABLE_SYMLINKS=1`。

## 5. `--offline` 与 LLM 兜底

- `--offline`：完全不调用模型与网络；未知 / 损坏 → `待处理`；**扫描 PDF 无文本层也不调用 MinerU OCR，直接 `需 OCR`**（reason 写明 `--offline` 跳过 OCR）。
- 默认（不带 `--offline`）：只有「未知 / 损坏」项才考虑 LLM 兜底**建议**（类型判断或修复建议），写进报告，**不改正文、不改状态词**；没配 LLM 环境变量时等同 `--offline`。
- 禁止：LLM 改写正文、LLM 输出当原文写入 md。

## 6. 幂等与并发

- 幂等键：**SHA-256 哈希值（全局唯一）**。重复跑：
  - raw 已存在同 hash → 不复制；导入表已有同 hash 行且 `已转换` → 跳过，不改行
  - 同 hash 但**不同文件名** → 同样跳过：不复制、不新增行，输出提示「与已登记来源 `resources/raw/<已有文件名>` 同内容（跳过）」
  - `已转换` 但 md 被删 → 重新转换并更新行（不新增）
  - 上次 `待处理` / `需 OCR` → 重试（原地更新该行，不新增）
  - **同名新内容（SHA-256 变了）**：旧行状态为 `待处理` / `需 OCR` → **同名修复**：旧 raw 改名归档为 `<stem>.<旧sha8>.<ext>`，新 raw 用原名，**原地更新旧行**（SHA-256 / 类型 / 工具 / 状态重写，不新增行）；旧行已 `已转换` → 按新版本：新 raw 存 `<stem>.<sha8><ext>`，登记新行（旧文件、旧行保留）。
- 写 `RESOURCES.md`：临时文件 + `os.replace` 原子替换；锁文件 `RESOURCES.md.lock`（拿不到锁等待 ≤ 5 秒，仍拿不到 → 退出码 2 并提示）。

## 7. 输出与退出码

- 人读输出（中文、`COLUMNS=80` 不换行）：每个文件一行 `<状态> <原文件> → <产物或原因>`；末尾汇总 `共 N 个：X 已转换，Y 待处理，Z 需 OCR（跳过 K 个已处理）`。
- `--json`：`[{source, type, tool, status, md, reason, sha256}]`。
- 退出码：`0` 全部成功或跳过；`1` 至少一个 `待处理` / `需 OCR`（其余照常处理完）；`2` 用法错误（工作区不存在 / 输入不存在 / 参数不对）。
- 命令行：`syllab import <输入>... [--workspace <工作区>] [--offline] [--json]`；`--workspace` 省略时按现有 `_resolve_workspace` 规则解析。

## 8. fixtures 清单（P0-2 建，`tests/fixtures/import/`）

| 文件 | 用途 | 期望 |
|---|---|---|
| `text-layer.pdf` | 文本层 PDF（1–2 页，自造 / 公有领域） | 已转换，md 含文本，工具 `pymupdf x.y` |
| `scanned.pdf` | 纯扫描 PDF（只有图片，无文本层，小体积） | `需 OCR`（无 MinerU 时）/ 已转换（有 MinerU） |
| `slides.pptx` | 2 页幻灯片 + 备注 | 已转换（正文 + 备注） |
| `notes.docx` | 短 docx（标题 + 段落 + 表格） | 已转换 |
| `legacy.doc` | 旧 `.doc`（OLE，小） | 已转换（antiword） |
| `broken.pdf` | 截断 / 损坏的 PDF | `待处理`，不中断整批 |
| `plain.md` / `page.html` / `note.txt` | 纯文本类 | 已转换 |
| `image.png` | 图片（次批） | `待处理` |

- 全部 fixture 合计 < 2 MB；不含教材原文（自造 / 公有领域 / 授权）。
- 测试：`tests/test_import_adapters.py`（逐适配器断言）、`tests/test_import.py`（路由、幂等、失败不中断、RESOURCES 追加格式、`--offline`）。

## 9. S1 验收（`scripts/verify.py` 增补断言）

1. 临时工作区 `init` → 把含 `scanned.pdf`、`slides.pptx`、`legacy.doc`、`broken.pdf` 的目录喂给 `syllab import <目录> --workspace <ws>`：
   - exit 1（有坏文件）；其余照常转换
   - `resources/raw/` 有 4 个原件；`resources/md/` 有对应可读 md
   - `RESOURCES.md`「导入资料」表 4 行齐全（列不空、工具+版本有值、状态词合法；broken = 待处理）
2. 去掉坏文件再跑一次 → exit 0，行数不增（幂等），输出含「跳过」
3. `--offline` 可运行且不调模型；无 LLM 环境变量时默认同 `--offline`
4. `init` 模板含 `resources/raw/`、`resources/md/`、`RESOURCES.md` 的 `> schema: 2`
5. `syllab --help` 列出 9 个命令（新增 `import`）

## 10. 分工与接口

| 卡 | 内容 | owner | 依赖 |
|---|---|---|---|
| P0-1 | 本规格 | Hermes | — |
| P0-2 | 适配器层 + fixtures + `tests/test_import_*.py` | DeepSeek | 本规格 |
| P0-3 | `syllab import` 命令 + `verify.py` S1 + README / CHANGELOG / verify.md | TRAE | P0-2 接口 |
| P0-4 | 独立评审（坏文件 / 重复 / 中文路径 3 组） | Gemini | P0-3 |

- 接口约定：P0-2 在 `src/syllab/importers/` 落「每格式一个模块」，暴露统一结果对象（`status` / `tool` / `md_text` / `reason`）；最终签名可微调，P0-2 完成后把实际接口补进本文件附录。

## 11. 本轮默认（未单独确认，可改）

- 导入表 7 列（含 SHA-256）与 `> schema: 2` 标记
- 有 `待处理` / `需 OCR` 时退出码 1（与 `check` 一致）
- 目录递归、按路径排序
- 文本层阈值 40 字符 / 页
- LLM 兜底默认关（配置后才启用且只出建议）
- OCR 用 MinerU；本机没有就标 `需 OCR`，不自动装
- 同内容不同文件名：全局按 SHA-256 去重（跳过并提示已有来源）
- md 名冲突：`<stem>.<ext>.md` / `<stem>.<sha8>.md`
- 输入含工作区受管路径时跳过；过滤后为空 → exit 2
- 同名新内容：旧行 `待处理` / `需 OCR` → 原地更新（同名修复）；旧行 `已转换` → 新 raw + 新行
