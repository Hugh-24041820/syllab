# P1 规格：笔记闭环（`serve` / `.notes/*.jsonl` / 离线合并）

> 2026-12-18 定稿（Hermes，P1-1 规格卡）。依据：`docs/项目目标.md` §5 支柱 B、§6 S3；`tasks/05-目标落地/工作分配.md` §5。
> 术语：单一事实源、学习记录仓、本地优先、防呆（见 `docs/项目目标.md` §2）。

## 0. 一句话

课节页的笔记不再只躺 localStorage：默认 `syllab serve` 起本地服务（只绑 127.0.0.1），页面直接写 `<工作区>/.notes/<课号>.jsonl`（与 CLI 同一份，单一事实源）；连不上服务时页面把笔记暂存到 localStorage 队列（`synced:false`），下次连上自动合并；纯 `file://` 可「导出 JSONL」再 `syllab notes import`。`syllab review` 的 `review.md` 引用这些笔记，`syllab export` 的静态站里看得到。

## 1. 范围（P1）

- 新增 `syllab serve`：本地 HTTP 服务（静态托管 `<ws>/lessons/`、`<ws>/assets/` + `/api/notes`）。
- `.notes/*.jsonl` schema v2（一行一条笔记，追加写，含 id / lesson / quote / 时间 / 同步状态）。
- 页面 `notes-panel.js`：保存优先 `fetch POST /api/notes`，失败进 localStorage 队列；载入时自动 flush；队列非空时可「导出 JSONL」。
- `syllab notes`：保留现有汇总（含 `--json` 结构不变）；新增 `syllab notes import <文件.jsonl>` 合并旧队列。
- `syllab review`：`review.md` 追加 `## 笔记` 小节引用笔记；`syllab export` 产出 `site/review.html` + 首页链接。
- **不在 P1**：`setup` / `doctor`（P1-3）、编辑/删除笔记、云同步、账号、多用户、导出隐私打码（分享前人工检查）。

## 2. 目录与 schema v2

### 2.1 目录解析（读与写用同一规则）

1. `<ws>/.notes/` 存在 → 用它；否则 2. `<ws>/notes/` 存在 → 用它；否则 3. 写时创建 `<ws>/.notes/`（读时返回空）。
   - P1-3 起：`syllab init` 模板**不再预建** `notes/`（删 `src/syllab/templates/course/notes/.gitkeep`）——新工作区按 3 写 `.notes/`；旧工作区与 `examples/c51-course` 的 `notes/` 仍按 2 兼容。
2. 文件名 `<课号>.jsonl`（4 位数字，如 `0001.jsonl`）；课号取自笔记的 `lesson` 字段。
3. 编码 UTF-8 无 BOM，**每行一个 JSON 对象**（LF 行尾、行内不换行）；读取忽略空行；写入一律追加（`open(path, "a", …)` 单次写整行 + `\n`，序列化 `json.dumps(obj, ensure_ascii=False, separators=(",", ":"))`）。

### 2.2 字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `v` | int | 是 | schema 版本 = `2` |
| `id` | string | 是 | 笔记唯一 id：UUIDv4 小写（36 字符，如 `7c1b0a9e-4d2f-4e0b-9a3c-1f2e3d4c5b6a`）；旧条目缺 id 时由服务端/导入端补一个（`uuid4()`） |
| `lesson` | string | 是 | 4 位课号，`^\d{4}$` |
| `page` | string | 是 | 课节文件名（如 `0001-课程导览.html`） |
| `anchor` | string | 否 | 所在小节标题，≤80 字；缺省 `""` |
| `quote` | string | 否 | 选中的原文，≤500 字；缺省 `""` |
| `note` | string | 是 | 笔记正文：去掉首尾空白后 1..2000 字 |
| `ts` | string | 是 | 创建时间：ISO 8601 UTC，`YYYY-MM-DDTHH:MM:SS.sssZ`（如 `2026-12-18T13:30:00.000Z`） |
| `source` | string | 是 | 产生端：`page`（浏览器）／`cli`／`import`（旧队列导入的行记 `page`） |
| `synced` | bool | 是 | **同步状态**：已写进 `.notes/*.jsonl` 的行恒为 `true`；页面 localStorage 队列里的条目为 `false`（同 schema + `synced:false`）。合并落盘时改成/记为 `true` |

示例（落盘行，一行一条）：

```json
{"v":2,"id":"7c1b0a9e-4d2f-4e0b-9a3c-1f2e3d4c5b6a","lesson":"0001","page":"0001-课程导览.html","anchor":"定时器的四种模式","quote":"TMOD 的高 4 位控制定时器 1","note":"这 4 位和低 4 位的排布为什么是反的？","ts":"2026-12-18T13:30:00.000Z","source":"page","synced":true}
```

### 2.3 校验（服务端与 `notes import` 共用）

- `lesson` 必须 `^\d{4}$`；`note` trim 后非空且 ≤2000 字；`quote` ≤500 字；`anchor` ≤80 字；`ts` 必须能被解析为 ISO 8601（否则按缺省规则补）。
- 不合格的条目**不落盘**：`serve` 整请求 400（见 §3）；`notes import` 跳过该行并在 errors 里记原因（见 §5）。

## 3. `syllab serve`

- 签名：`syllab serve [--workspace <工作区>] [--host 127.0.0.1] [--port 8765]`
  - `--workspace` 省略按现有 `_resolve_workspace`；`--host` 默认 `127.0.0.1`，只接受 loopback（`127.0.0.1`、`localhost`、`::1`），其它值 → 退出码 2 + 中文提示「只允许本机地址」。
  - `--port` 默认 8765；端口被占用 → 中文错误 + exit 2（提示换 `--port`）。
  - 启动打印 3 行（中文，`COLUMNS=80` 不折行）：`课谱 · 笔记服务已启动：http://127.0.0.1:8765/`、`课节页：http://127.0.0.1:8765/lessons/<第一个课节文件名>`、`按 Ctrl+C 停止`。Ctrl+C → exit 0。
- 实现：只用标准库（`http.server.ThreadingHTTPServer` + 手写 handler），**不加依赖**；写盘加进程内 `threading.Lock` 串行。
- 静态托管：
  - `GET /` → `302` 到 `/lessons/<第一个课节文件名>`（按 `_lesson_files` 排序；没有课节 → 200 中文纯文本「还没有课节」）。
  - `GET /lessons/<name>`、`GET /assets/<name>` → 映射 `<ws>/lessons/<name>`、`<ws>/assets/<name>`；只允许这两个目录，`..`/绝对路径等越界 → 404；MIME：`.html`→`text/html; charset=utf-8`、`.css`→`text/css`、`.js`→`text/javascript`、`.json`→`application/json`、`.png/.jpg/.svg/.ico/.woff2` 按扩展名。
  - 其它路径 → 404。
- API（JSON，UTF-8；`/api/*` 响应带 `Access-Control-Allow-Origin: *`、`Access-Control-Allow-Headers: Content-Type`、`Access-Control-Allow-Methods: GET, POST, OPTIONS`；`OPTIONS /api/*` → 204）：
  - `GET /api/health` → 200 `{"ok":true,"schema":2,"workspace":"<ws 目录名>","notes":<已落盘条数>}`
  - `POST /api/notes` — 请求体 `{"notes":[<note>...]}`（也接受单个 note 对象）：
    - 成功 → 200 `{"saved":N,"skipped":M,"results":[{"id":"…","action":"saved"|"skipped","reason":"duplicate-id"|"duplicate-content"}]}`
    - 任一条不合法（§2.3）→ 400 `{"ok":false,"error":"<中文原因>"}`，**一条都不写**；请求体不是合法 JSON / 超过 1 MB → 400 / 413。
  - `GET /api/notes`（可选 `?lesson=0001`）→ 200 `{"notes":[<已落盘条目，按 (lesson, ts, id) 排序>],"total":N}`。
  - 其它方法 → 405。
- 安全：只写 `<ws>/<笔记目录>/<lesson>.jsonl`，`lesson` 经 `^\d{4}$` 校验（防路径穿越）；不写日志文件、不联网、不调 LLM。

## 4. 页面 `notes-panel.js`（P1-2 改造）

- 队列键沿用 `localStorage["syllab.notes.queue"]`（数组，最多 200 条）。
- **保存**（点「保存」）：组装 `{v:2, id, ts:new Date().toISOString(), lesson, page, anchor, quote?, note, source:"page", synced:false}`；`id` 用 `crypto.randomUUID()`（不可用则 `n_`+16 位随机 hex）；然后 `fetch("/api/notes", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({notes:[note]})})`。
  - 200（`saved == 1`）→ 不进队列（面板行为与现状一致）；非 200 / `fetch` 抛错 → push 进队列（保持 `synced:false`），面板提示一行「已暂存本机（未同步）」。
- **载入**（DOMContentLoaded）：队列非空 → `POST /api/notes {notes: 队列全部}` → 200 后按 `results` 的 id 把 `saved`/`skipped` 的条目从队列删掉；失败保持队列不动（静默）。
- **导出**：队列非空时抽屉底部显示「有 N 条暂存未同步」+ 按钮「导出 JSONL」→ `Blob` 下载 `syllab-notes-<YYYYMMDD-HHmm>.jsonl`（每行一条队列 JSON），提示 `syllab notes import <文件>`。
- 不开服务、`file://` 直接打开时行为与现状一致（能记、不丢）；不新增前端依赖；不改「选中句子 → 记下这句 → 面板」交互外观（CSS 只加队列提示行样式）。

## 5. `syllab notes` 与 `syllab notes import`

- `syllab notes [--json]`：**现有行为与 `--json` 结构不变**（`{course,total,lessons:[{number,count}]}`）。
- 新增 `syllab notes import <文件.jsonl> [--workspace <工作区>] [--json]`（Typer 子命令；若嵌套实现成本高，可退为顶层 `syllab notes-import <文件>`，README 写明即可）：
  - 读 `<文件.jsonl>`：每行一条 JSON；空行忽略；整行 JSON 解析失败 → 该行 skipped 并记 error。文件不存在/不可读 → exit 2。
  - 每条规范化：缺 `v`→2；缺 `id`→`uuid4()`；缺 `source`→`page`；`synced`→`true`；`ts` 缺/不可解析→当前 UTC 时间；`lesson` 缺 → 用文件名前缀 `^(\d{4})`，再没有 → 该条 skipped。
  - 合并规则按 §6；合法条目追加到 `<笔记目录>/<lesson>.jsonl`。
  - 输出：`已导入 N 条，跳过 M 条（重复 D 条）`；`--json`：`{"saved":N,"skipped":M,"duplicate":D,"errors":["第 2 行：…"]}`。
  - 退出码：0 全成功（含重复跳过）；1 有非法行被跳过；2 用法错误（文件不存在 / 工作区无效）。
  - 幂等：重复导入同一文件 → `saved 0`，行数不变。

## 6. 合并规则（`POST /api/notes` 与 `notes import` 共用）

幂等键 = `id`。对每条待写笔记：

1. 规范化（§5 的补默认值 + trim `note`/`quote`/`anchor`）；`synced` 置 `true`。
2. 载入现有 `.notes/*.jsonl` 建两个集合：`ids`；内容指纹 `(lesson, ts, note, quote, anchor)`。
3. `id ∈ ids` → 跳过（`duplicate-id`）；指纹命中 → 跳过（`duplicate-content`）。
4. 否则追加到 `<笔记目录>/<lesson>.jsonl`（`saved`），并即时把新 id / 指纹加入内存索引（同批内也不重复）。
5. 冲突（同 `id` 不同内容）：保留已存在行，新条目跳过（P1 不支持编辑/删除）。

边界：`serve` 运行中同时跑 `notes import` 属少见并发（不做跨进程锁，两进程各自追加整行不会互相截断）；同一进程内由 `threading.Lock` 串行。

## 7. `review.md` 与 `syllab export`

- `syllab review`：原有三节（学会了 / 卡点 / 下一步，来自 `records/`）不变；**末尾追加** `## 笔记`：
  - 有笔记时按 `(lesson, ts)` 排序，每条一行：`- [0001] “<quote 前 40 字>” → <note 前 80 字>`（`quote` 为空则略去引号段，只写 `→ <note>`）。
  - 无笔记时写 `- 暂无。`
- `syllab export`：在现有 `index.html` 基础上**新增** `site/review.html`（读 `<ws>/review.md`；不存在则显示「还没有 review.md，先运行 syllab review」）：最小 HTML 转义渲染（`# ` 标题、`## ` 小标题、`- ` 列表项、其余按段落），顶部有「← 返回首页」；`index.html` 增加「复习清单」链接。
- `export` 不复制 `.notes/` 原始 jsonl（隐私：笔记可能在 `.notes` 里带私人内容；要分享时用 review.html）。

## 8. S3 验收（`scripts/s3_scenario.py` 已写好，P1-2 完成后必须全绿，并进 `verify.py`）

场景脚本：`uv run python scripts/s3_scenario.py`（临时工作区，不污染仓库；CLI 调用沿用现有位置参数：`syllab notes <ws> --json`、`syllab review <ws>`、`syllab export <ws> --out site`）。步骤与断言：

1. `syllab init c51 --path <tmp>` → `<tmp>/c51-course`。
2. 起 `syllab serve --workspace <ws> --port <空闲端口>` → 等 `/api/health` 200 `ok:true, schema:2`；`GET /` 302 到 `/lessons/0001-*.html`，该页 200；`GET /assets/notes-panel.js` 200。
3. 模拟课节页 `POST /api/notes` 记 2 条（就是页面会发的负载：`v:2`、id、`synced:false`、`source:"page"`）→ 200 `saved:2`；`<ws>/.notes/0001.jsonl` 2 行，均 `v==2`、`synced is True`、`id` 非空；`GET /api/notes?lesson=0001` → `total:2`。
4. 停 serve → `syllab notes --json` → `total:2`、`lessons:[{"number":"0001","count":2}]`。
5. `syllab review` → `review.md` 含 `## 笔记`，且两条的 `quote`/`note` 文字都在。
6. `syllab export --out site` → `site/review.html` 存在且含那 2 条笔记文字；`site/index.html` 含 `review.html` 链接。
7. 幂等/合并：再起 serve，把同样 2 条再 `POST /api/notes` → 200 `saved:0, skipped:2`（`duplicate-id`），jsonl 仍 2 行；`syllab notes import` 一个含 1 条**旧式队列**（无 id/synced:false、只有 ts/lesson/page/anchor/quote/note）的 jsonl → `saved:1`，jsonl 变 3 行且新行 `v==2`、有 `id`、`synced:true`；再导一次同一文件 → `saved:0, duplicate:1`，仍 3 行。
8. 断言失败给出中文原因并以 exit 1 结束；全过打印 `S3 通过 8/8`。

## 9. 分工（P1-2）

- **DeepSeek（`ds/p1-2a-notes-core`，从 main 开）**：`src/syllab/notes_store.py`（目录解析、读/校验/规范化/索引/合并追加/列出——纯函数 + 文件操作，不碰 `cli.py`）；`src/syllab/server.py`（`serve(ws, host, port)` + handler：静态托管 + `/api/notes` + `/api/health` + CORS，调用 `notes_store`）；`tests/test_notes_store.py`、`tests/test_serve.py`（用 `urllib`/`http.client` 对随机端口发请求；不起 CLI）。不改 `cli.py`、`review`、`export`、页面 JS、README。
- **TRAE（`trae/p1-2b-serve-integration`，在 P1-2a 合并后的 main 上开）**：`cli.py` 加 `serve` 命令与 `notes import` 子命令（或 `notes-import`）；`review` 追加 `## 笔记`、`export` 生成 `review.html` + 首页链接；改 `notes-panel.js`（fetch → 队列 → flush → 导出 JSONL，§4）；README / CHANGELOG / `docs/verify.md` / `SKILL.md` / `feature-map` 同步（命令数 9→10、计数更新）；`scripts/verify.py` 增补 S3 断言（可调用/内联 `scripts/s3_scenario.py` 步骤）；`init` 模板如需 `.notes/` 由代码创建（不依赖模板打包 dotfile）。
- **Gemini 4 Hydrogen（`--effort xhigh`）**：P1-4 独立评审（按 S3 挑漏 + 边界：端口占用、非 loopback、路径穿越、超大笔记、坏 JSON 行、并发写、file:// 队列、`--json` 字段），记录写 `tasks/05-目标落地/P1-4-评审.md`，≤20 行小修放 `gemini/p1-4-review`。

## 10. 本轮默认（未单独确认，可改）

- 端口 8765；只绑 `127.0.0.1`；无鉴权（本机单人用）。
- 笔记目录解析：`.notes` 存在用 `.notes`，否则 `notes` 存在用 `notes`，否则建 `.notes`。
- `notes import` 子命令名首选 `syllab notes import <文件>`。
- 队列条目也是同一 schema（`synced:false`），落盘行恒 `synced:true`。
- 不做编辑/删除笔记；同 id 冲突保留旧行。
- `review.md` 的笔记条目截断：quote 40 字、note 80 字（超出以 `…` 结尾）。
