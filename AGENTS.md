# 课谱 Syllab · 代理入口

本目录是「课谱」产品的唯一开发工作区。任何会话开始，先按顺序读完这三份，再动手：

1. `memory/AGENT.md` — 长期规则（目录、写作、Git、验收）
2. `memory/CONTEXT.md` — 当前状态（阶段、已完成、下一步、卡点）
3. `memory/NOTES.md` — 经验与坑（读最近 20 条）

## 产品一句话

课谱把「用 AI 学一门课」变成可初始化、可检查、可复习、可带走的学习工程：CLI 管状态，AI 管内容，HTML 管呈现。

## 两个 Agent 的分工

| Agent | 负责 | 不负责 |
|---|---|---|
| TRAE CN | 写代码、跑测试、改 UI、生成页面、提交 | 赛事规则、事实核验、对外文案定稿 |
| Hermes | 产品 spec、规范、素材、代码审查、赛事提交 | 不抢 TRAE 正在改的文件 |

- 交接写 `handoff/to-trae.md` / `handoff/to-hermes.md`，每条带日期、目标、验收标准。
- 同一时间只允许一个 Agent 写 `memory/CONTEXT.md`；写完在文件顶部标时间。
- 聊天记录不算记忆，结论必须落到 `memory/` 或 `docs/`。

## 同步协议（硬约束）

两个 Agent 共用同一份工作区，聊天记录不算同步。完整协议见 `handoff/PROTOCOL.md`；本文件只做入口。

1. 开工：读 `handoff/STATE.md` → `handoff/to-<你的名字>.md`；跑 `just start <agent> "<task>"` 占锁。
2. 每次重要验证：跑 `just sync <agent> "<task>"`（或 `uv run python scripts/log_run.py --agent <agent> --task "<task>" -- pytest -q`），结果自动进 `handoff/ledger.jsonl` 和 `handoff/STATE.md`。
3. 收工：更新 `memory/CONTEXT.md`（只允许持锁 Agent 写）+ 在 `handoff/to-<另一个>.md` 追加交接；`just end <agent>`；提交并推送。
4. 硬约束：pre-commit 拦 lint / 格式 / 大文件 / 私钥；pre-push 拦测试失败；CI 在 push/PR 上跑 ruff + pytest；`main` 必须绿。
5. 不要把“我记得”当同步；结论必须落到 `memory/`、`handoff/` 或 `docs/`。

## 硬约束

- 不提交 `.env`、密钥、个人信息；作品页不出现手机号/学号/宿舍号。
- 不编造命令输出、测试结果、用户数据；跑不通就写「未验证」。
- 提交前至少跑：`uv run syllab --help`、`just sync <agent> "<task>"`（有测试时）；至少留一条真实命令输出。
- Git：`main` 稳定；功能分支 `trae/<name>`；提交信息 `feat|fix|docs|test|chore: ...`。
- 课程样例用真实材料，脱敏后入库；没有来源的数字不写。
