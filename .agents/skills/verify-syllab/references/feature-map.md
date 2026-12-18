# 课谱功能地图（feature map）

每个条目回答四个问题：**有什么** / **用户怎么到达** / **怎么驱动验证** / **哪里常骗人**。
改到哪块就看哪块；大范围回归直接 `just verify`。

## init

- **有什么**：在当前目录或 `--path` 下建 `<名字>-course` 工作区：MISSION.md、syllabus.md、RESOURCES.md（`> schema: 2` + `## 导入资料` 7 列表头）、lessons/、records/、reference/、assets/、notes/、resources/raw/、resources/md/（带 `.gitkeep`）。
- **用户怎么到达**：`syllab init c51`（在空目录里）。
- **怎么驱动验证**：`uv run syllab init c51 --path <tmp>`，看 exit 0 与生成文件列表；接着 `check` 应得 4 个错误。
- **哪里常骗人**：目录名固定 `<名字>-course`；`--path` 的父目录不存在会报错；模板里的 0002 是故意留错，别修。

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

- **有什么**：按课号汇总 `.notes/*.jsonl`（不存在时回退 `notes/`），支持 `--json`。
- **用户怎么到达**：`syllab notes examples/c51-course`。
- **怎么驱动验证**：空库 exit 0 输出「还没有笔记」；写入一条 jsonl 后能汇总出来。
- **哪里常骗人**：课节页笔记面板存浏览器 localStorage，不会自动进 `.notes/`，所以 `notes` 空是正常现象。

## review

- **有什么**：把学习记录汇总成 `review.md`（学会了 / 卡点 / 下一步）。
- **用户怎么到达**：`syllab review <工作区>`。
- **怎么驱动验证**：在临时 `init` 工作区跑，exit 0 且生成 `review.md`。
- **哪里常骗人**：会在工作区写文件，别对 `examples/c51-course` 跑。

## status

- **有什么**：单屏学习台：进度、下一课、最近记录、下一步提示。
- **用户怎么到达**：`syllab status <工作区>`。
- **怎么驱动验证**：exit 0，输出含「今日学习台」；无记录时显示 0/3。
- **哪里常骗人**：宽度依赖终端列数（`COLUMNS=100` 稳定）；无记录时显示空态，不是错误。

## export

- **有什么**：把工作区导出成静态课程站 `<工作区>/site/`（index.html + lessons/）。
- **用户怎么到达**：`syllab export <工作区>`。
- **怎么驱动验证**：在临时 `init` 工作区跑，exit 0，`site/index.html` 存在，`site/lessons/` 至少 3 个 html。
- **哪里常骗人**：写的是工作区 `site/`，不是仓库 `docs/`；`docs/` 的落地页是手维护的。

## 演示站（docs/index.html）

- **有什么**：GitHub Pages 落地页：证据仪表盘、命令表、真实截图、60 秒宣传片（`#video`）、二维码。
- **用户怎么到达**：`https://hugh-24041820.github.io/syllab/`，本地 `just serve` → <http://localhost:8000>。
- **怎么驱动验证**：本地起服务用浏览器看渲染，截图存 `verify-report/screenshots/`；链接不加 GitHub 用户名到图片里。
- **哪里常骗人**：`docs/assets/*.png` 是生成物，改 HTML 源文件再重渲染；Pages 从 `docs/` 根目录部署，不要把 `verify-report/` 或草稿放进去。

## 课节模板（src/syllab/templates/course/）

- **有什么**：init 复制到新工作区的模板：3 课示例（含故意留错的 0002）、`lesson.css` / `notes-panel.*` / `quiz.js`、syllabus、MISSION、RESOURCES、glossary。
- **用户怎么到达**：`syllab init`，或直接看 `examples/c51-course`（真实样例）。
- **怎么驱动验证**：`init` 到临时目录 → `check` 应得 4 个错误；`export` 后打开 `site/` 看渲染。
- **哪里常骗人**：模板与 `examples/c51-course` 是两套样式（模板用 `quiz.js`，示例用 `lesson.js`），改一个不会自动同步另一个。
