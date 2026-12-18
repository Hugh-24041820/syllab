# TRAE 项目规则

## 开工前

- 先读 `docs/决策记录.md`、`docs/verify.md` 与 `.agents/skills/verify-syllab/SKILL.md`。
- 改动前先看 `tests/` 里对应的测试；Python 核心逻辑必须先写失败的测试再实现。

## 开发

- 统一用 `uv run`，不要用全局 `python` / `python3`。
- 主力 `src/syllab/`；课程模板 `src/syllab/templates/course/`；演示站 `docs/`。
- 不接 LLM API（默认；`lesson` 只打印提示词，`check` 不调用模型；可选直连模式 `syllab chat` 需自配 `SYLLAB_API_*`）；不新增任务外依赖。
- 一次只改一个命令 / 一个页面；每完成一个可验证点就 commit；小 diff。
- 改动跨多个文件：先在对话里列 3–5 步计划（改哪些文件、怎么验收）再动手。
- 提交信息 `feat|fix|docs|test|chore: ...`；`main` 必须绿（ruff + pytest）。

## 验证

- 改坏了：先写出能稳定复现/变红的命令（测试或脚本），再猜根因。
- 改完跑 `just verify`（`uv run python scripts/verify.py`），证据写入 `verify-report/`（不入库）。
- 判断标准见 `docs/verify.md`：`check` 好样例 0 错、坏样例恰好 4 错；测试全绿；`--help` 列出 14 个命令。
- 不编造命令输出或测试结果；跑不通就写「未验证」。
- 对外文案只写已发布的事实与数字；评审结论要引用 `just verify` 报告或具体文件行。

## 不许

- 不提交 `.env` / 密钥 / 个人信息；页面与图片不出现手机号 / 学号 / 宿舍号。
- 不直接改 `docs/assets/*.png` 与 `docs/assets/video/*` 等生成物；改源文件（HTML）再重渲染。
- 整段复制教材 / 课件；写姓名 / 学号；用 `$...$` LaTeX 源码（公式用原生 `<var>/<sub>/<sup>` + 公式盒）。
