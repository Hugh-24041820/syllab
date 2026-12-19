# 快速上手（零基础版）：复制粘贴，5 分钟在浏览器里看到课程站

> 这份教程写给**没碰过命令行 / 没用过 CLI / TUI 工具**的人。不需要会编程，也不需要自己配 Python 环境——跟着复制粘贴就行。
>
> 目标：**在浏览器里看到「课谱生成的课程页面」**（3 节课 + 笔记面板），再顺手把整套流程走一遍：建课 → 导入我们准备好的 5 份测试资料 → 检查 → 在浏览器里打开。

---

## 0. 先看一眼最终效果（不用装任何东西）

- **在线演示站**：<https://hugh-24041820.github.io/syllab/> —— 页面里的截图就是课谱生成的真实课节页。
- **云环境版（免搭建环境，0 安装）**：点这个链接用浏览器里的 VS Code 打开（GitHub Codespaces，需要登录 GitHub 账号，首次建环境约 1–2 分钟）：
  <https://codespaces.new/Hugh-24041820/syllab>
  环境已经装好课谱，进去后在底部「终端（TERMINAL）」里直接粘贴 **§3 的四行命令** 就能跑（详见 §2）。

---

## 1. 先认识 4 个词（30 秒，够用了）

| 词 | 是什么意思 | 你要做什么 |
|---|---|---|
| **终端 / PowerShell** | 一个能打字下命令的窗口 | **Windows**：按键盘 `Win` 键 → 输入 `PowerShell` → 点「Windows PowerShell」打开（蓝底或黑底窗口）。<br>**macOS**：启动台 / 聚焦搜索里搜「终端」打开。 |
| **复制粘贴** | 把命令整块贴进窗口 | 用鼠标选中命令 → `Ctrl+C` 复制（macOS `⌘+C`）→ 在终端窗口里**右键粘贴**（或 `Ctrl+Shift+V` / macOS `⌘+V`）→ 按一次回车。**不用一行一行敲，贴整块就行。** |
| `syllab` | 课谱的命令名 | 装好之后，在任何终端窗口里打 `syllab` 都能用它。 |
| **本地网址 `http://127.0.0.1:8765/`** | 课谱在你电脑上开的一个小网站 | 运行 `syllab serve …` 后，用浏览器打开这个网址看课程页面；想停掉服务，在终端按 `Ctrl+C`。 |

> 小提示：终端里**不要输入中文标点**（命令里的引号、横线、空格都是英文半角）；但文件名里带中文没问题（我们已经写好了）。

---

## 2. 路线 A：不想装任何东西 → GitHub Codespaces（云环境，免搭建）

1. 点这里（先登录 GitHub）：<https://codespaces.new/Hugh-24041820/syllab>，等待 1–2 分钟把云环境建好（会打开一个网页版 VS Code）。
2. 在网页底部打开「终端」（TERMINAL，快捷键 `Ctrl + ~`）。
3. 把下面 4 行**整块复制粘贴**进终端，回车：

```bash
syllab init c51 --path .
syllab import examples/quickstart-raw --workspace c51-course
syllab check c51-course
syllab serve --workspace c51-course
```

4. 最后一行跑起来后，右下角会弹出「端口 8765 已转发」的提示 → 点「**在浏览器中打开**」（Open in Browser）；或者去「端口/PORTS」面板点 8765 那一行的地球图标。就能看到课节页了。
5. 想停掉服务：在终端按 `Ctrl+C`。

> 个人 GitHub 账号一般带每月一定的免费 Codespaces 额度，以 GitHub 页面提示为准。用不了 Codespaces 就走下面的路线 B，效果一样。

---

## 3. 路线 B：在自己的电脑上跑（Windows / macOS 各复制一遍）

### 3.1 Windows（在 Windows PowerShell 里，整块复制粘贴）

**第 1 块 · 装好课谱和测试资料（只需做一次，约 2–3 分钟）**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
Invoke-WebRequest "https://github.com/Hugh-24041820/syllab/archive/refs/heads/main.zip" -OutFile syllab.zip
Expand-Archive syllab.zip -DestinationPath .
cd syllab-main
uv tool install . --with pymupdf --with python-pptx --with python-docx
```

- 第 1 行装的是 `uv`（一个工具管理器，它会顺带管好 Python，所以**不用你自己装 Python**）。
- 第 2 行让刚装好的命令在这个窗口里立刻生效（不然会提示「无法将 uv 识别为…」）。
- 第 3–4 行下载仓库压缩包并解压（里面自带我们准备好的 5 份测试资料 `examples/quickstart-raw/`）。
- 最后一行把课谱装成全局命令（会装读 PDF / PPTX / DOCX 的依赖）。看到 `Installed 1 executable: syllab` 就成功了。

**第 2 块 · 全流程：建课 → 导入资料 → 检查 → 在浏览器里看（每次演示都贴这块）**

```powershell
syllab init c51 --path .
syllab import examples/quickstart-raw --workspace c51-course
syllab check c51-course
syllab serve --workspace c51-course
```

最后一行会打印：

```text
课谱 · 笔记服务已启动：http://127.0.0.1:8765/
课节页：http://127.0.0.1:8765/lessons/0001-课程导览.html
按 Ctrl+C 停止
```

**用浏览器打开 <http://127.0.0.1:8765/>** —— 这就是课谱生成的一门课。看完在终端按 `Ctrl+C` 停止服务。

### 3.2 macOS / Linux（打开「终端」，整块复制粘贴）

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
curl -L "https://github.com/Hugh-24041820/syllab/archive/refs/heads/main.zip" -o syllab.zip && unzip -q syllab.zip
cd syllab-main
uv tool install . --with pymupdf --with python-pptx --with python-docx
syllab init c51 --path .
syllab import examples/quickstart-raw --workspace c51-course
syllab check c51-course
syllab serve --workspace c51-course
```

跑完同样用浏览器打开 <http://127.0.0.1:8765/>；在终端按 `Ctrl+C` 停止。
（macOS 自带 `unzip`；Linux 如果没有 `unzip`，把那行换成 `git clone https://github.com/Hugh-24041820/syllab && cd syllab` 再继续。）

---

## 4. 每一步你应该看到什么（对照着看，别慌）

| 步骤 / 命令 | 正常会看到 | 说明 |
|---|---|---|
| `syllab init c51 --path .` | 一个「课谱 · init」表格：「课程工作区已建立：…\c51-course」+ 下一步 1–4 条 | 生成了 `c51-course` 文件夹（16 个文件：`MISSION.md`、`syllabus.md`、`lessons\`、`records\`、`assets\`、`.mcp.json` 等） |
| `syllab import examples/quickstart-raw --workspace c51-course` | 4 行「已转换 …」 + 1 行「待处理 05-残缺下载.pdf → PDF 解析失败」 + 「共 5 个：4 已转换，1 待处理，0 需 OCR（跳过 0 个已处理）」 | **05 残缺下载.pdf 是我们故意放的坏文件**（89 字节），用来演示「坏文件不中断整批，只标待处理」——这是预期结果。转换出的 Markdown 在 `c51-course\resources\md\`，登记表是 `c51-course\RESOURCES.md` |
| `syllab check c51-course` | 一张错误表 + 「共 3 课：4 个错误，0 个提醒。」 | **也是预期**：模板里的示例课 `0002-示例-待修.html` 故意留了 4 个错误（R1 公式残留 / R2 笔记面板 / R3 练习 / R5 前向引用），演示「规范会报错」；不是装坏了 |
| `syllab serve --workspace c51-course` | 「课谱 · 笔记服务已启动：http://127.0.0.1:8765/」 | 浏览器打开 <http://127.0.0.1:8765/>：左侧是 3 节课；在正文里**选中一句话**会弹出「记下这句」→ 写个问题点保存 → 右下角笔记面板能看到；笔记存在 `c51-course\.notes\0001.jsonl`。按 `Ctrl+C` 停服务 |
| `syllab check examples/c51-course` | 「全部通过：没有发现规范问题。」「共 3 课：0 个错误，0 个提醒。」 | 仓库里**已经修好**的真实样例（对比看看：坏样例 vs 修好版） |

---

## 5. 想看到更多：修好的样例 / 导出静态站 / 学习台

```powershell
syllab check examples/c51-course      # 修好的真实样例：0 个错误 0 个提醒
syllab export examples/c51-course     # 导出静态课程站到 examples/c51-course/site/
syllab status c51-course              # 学习台：进度、下一课、记录、笔记
syllab handoff c51-course             # 生成 7 节交接包 handoff.md（给另一个 AI 接着教用）
syllab doctor c51-course              # 体检 8 项，缺什么给修复命令
```

- 导出完，打开 `examples\c51-course\site\index.html`（在资源管理器里双击即可；macOS 直接 `open examples/c51-course/site/index.html`）——**断网也能看**，不引任何 CDN。
- 把自己刚建的那门课也导出：`syllab export c51-course` → 打开 `c51-course\site\index.html`（里面还有 `review.html` 复习页）。
- **想把 0002 修好（让 `check` 变全绿）**：模板课节按 `AGENTS.md` 里写好的规则修（把 `AGENTS.md` 喂给你的 AI 助手让它改，或 `syllab lesson 0002 c51-course` 拿提示词；也可以直接照 `examples/c51-course/lessons/0002-六位数码管动态扫描.html` 的写法对照）。本教程只演示到「检查报错 → 在浏览器里看课」。

---

## 6. 我们准备好的环境与测试资料（免搭建）

- **测试资料**：仓库里的 `examples/quickstart-raw/`（5 个自造文件，无版权 / 隐私问题）：

| 文件 | 是什么 | 导入后 |
|---|---|---|
| `01-定时器中断-课堂讲义.pdf` | 2 页文本层 PDF（自造讲义） | `resources/md/01-定时器中断-课堂讲义.md` |
| `02-数码管动态扫描-课件.pptx` | 2 页 PPT（自造，带备注） | `resources/md/02-数码管动态扫描-课件.md` |
| `03-串口方式1-旧课件.docx` | 带表格的 Word（自造） | `resources/md/03-串口方式1-旧课件.md` |
| `04-课堂速记.md` | 一份 Markdown 速记 | `resources/md/04-课堂速记.md` |
| `05-残缺下载.pdf` | **故意截断的 89 字节坏 PDF** | 标「待处理」，不中断其余 4 个 |

- **免搭建环境**：`uv` 那条命令会自动下载并管理 Python 3.11+（不用自己装 Python / 配 PATH / 装依赖）；或者直接用路线 A 的 GitHub Codespaces 云环境。
- **换自己的资料**：`syllab import 你的文件夹或文件 --workspace c51-course`（支持 PDF / PPTX / DOCX / 旧 .doc / MD / HTML / TXT；扫描版 PDF 需额外 OCR 工具，`syllab doctor c51-course` 会告诉你缺什么）。

---

## 7. 常见问题（新手向）

| 你遇到的 | 怎么回事 / 怎么办 |
|---|---|
| `无法将“uv”项识别为…` 或 `无法将“syllab”项识别为…` | 装完还没在当前窗口生效。先粘这一行：`$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"`（macOS/Linux：`export PATH="$HOME/.local/bin:$PATH"`）；或者**关掉终端重新打开**再试。 |
| 粘贴了一整块命令，没反应 / 只贴了一半 | 粘完最后按一下**回车**；PowerShell 会按顺序一行行执行。如果 PowerShell 弹「是否继续运行」，输入 `Y` 回车。 |
| 提示端口 8765 被占用 / 打不开网页 | 换端口：`syllab serve --workspace c51-course --port 8766`，浏览器改开 `http://127.0.0.1:8766/`。 |
| 页面划词没有「记下这句」/ 笔记保存不了 | 确认浏览器地址是 `http://127.0.0.1:8765/...`（不是双击打开的 `file://` 文件），并且终端里的 `serve` 还在运行。 |
| `syllab check` 显示 4 个错误，我以为装坏了 | 不是！模板故意留的坏样例，见 §4。想看全绿跑 `syllab check examples/c51-course`。 |
| `import` 后面显示「待处理」/ 退出码是 1 | 正常：坏文件（05）被标待处理，整批不会中断。 |
| 想从头再来 | 关掉 `serve`（`Ctrl+C`），删掉 `c51-course` 文件夹，重新从 `syllab init c51 --path .` 开始。 |
| GitHub 下载很慢 / 打不开 | 用路线 A 的 Codespaces（浏览器里不用下载）；或换个网络/代理再试。 |
| 命令太长看不懂 | 不用懂每一条；把它们当成「按顺序贴的 4 块拼图」就行。想看每个命令的完整说明，看仓库 [README](../README.md) 的「命令」一节。 |

---

## 8. 接下来（可选）

- **让 AI 帮你修课 / 出下一课**：读工作区里的 `AGENTS.md`，把 `syllab lesson 0002 c51-course` 打出来的提示词交给 AI。
- **把课谱接到 Trae 等支持 MCP 的 AI 宿主**：见 [docs/mcp-connect.md](mcp-connect.md)（4 个只读工具：`syllab_check` / `syllab_status` / `syllab_lesson` / `syllab_handoff`）。
- **换一门课**：改 `c51-course\MISSION.md` 与 `syllabus.md`（想学什么、学完证明什么、课节顺序），再让 AI 写课。
- 其它文档：[`docs/import.md`](import.md)（资料摄取）、[`docs/notes.md`](notes.md)（笔记闭环）、[`docs/handoff.md`](handoff.md)（交接包）、[`docs/setup.md`](setup.md)（可选工具组）。
