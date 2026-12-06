# 双 Agent 同步协议（PROTOCOL）

适用范围：TRAE CN + Hermes，同一台机器、同一仓库 `课谱/`。
目标：聊天记录不算同步；任何结论、验证、阻塞都能被另一个 Agent 在 30 秒内读到。

## 1. 开工（每个 Agent 必做）

1. `git pull --ff-only`（如果远程有新提交）。
2. 按顺序读：
   - `AGENTS.md`
   - `memory/AGENT.md`
   - `memory/CONTEXT.md`
   - `memory/NOTES.md`（最近 20 条）
   - `handoff/STATE.md`（最近验证）
   - `handoff/to-<你的名字>.md`（对方留给你的任务）
3. 占锁：
   ```bash
   just start trae "v2-core"
   # 或
   uv run python scripts/agent_gate.py start --agent trae --task "v2-core"
   ```
4. 如果被拒绝：另一个 Agent 正在工作。不要抢文件；等它 `just end`，或确认它已崩溃后删 `handoff/OWNER.json`。

## 2. 开发中（硬约束）

- 重要验证必须用 wrapper 记录：
  ```bash
  just sync trae "v2-core"
  # 或
  uv run python scripts/log_run.py --agent trae --task "v2-core" -- pytest -q
  ```
  它会写 `handoff/ledger.jsonl` + `handoff/STATE.md`，包含退出码、pytest 计数、覆盖率、git commit、dirty 文件数、输出尾部。
- 其他检查也建议记录：
  ```bash
  uv run python scripts/log_run.py --agent trae --task "check" -- uv run syllab check examples/c51-course
  ```
- 一次只改一个命令/一个页面；每完成一个可验证点就 commit。
- 不直接改对方正在改的文件；需要改先在 `handoff/to-<对方>.md` 写请求。
- 不提交 `.env`、密钥、个人信息；不写未验证的测试结果。

## 3. 收工（每个 Agent 必做）

1. 更新 `memory/CONTEXT.md`：阶段 / 已完成 / 下一步 / 卡点。只允许当前持锁 Agent 写，顶部写时间。
2. 在 `handoff/to-<另一个>.md` 追加一段：
   - 做到哪（对应任务卡编号）
   - 改了哪些文件
   - 验证命令 + 结果（贴 `STATE.md` 的时间/commit）
   - 未验证 / 没做的事
   - 下一步建议
   - 需要对方做什么
3. 跑最终验证并记录：`just sync <agent> "final"`。
4. 提交并推送：
   - pre-commit 跑 ruff / 格式 / 大文件 / 私钥检查
   - pre-push 跑 pytest，失败禁止推送
5. 释放锁：`just end <agent>`。
6. 确认 CI 绿：`gh run list --limit 1` 或 GitHub Actions 页面。

## 4. 必须同步的信息（保留）

| 类型 | 放哪 | 例子 |
|---|---|---|
| 决策 | `docs/决策记录.md` / `memory/CONTEXT.md` | “v2 只做 3 课，不做 5 课” |
| 测试 / 验证结果 | `handoff/ledger.jsonl` + `handoff/STATE.md` | `pytest 12 passed, cov 74%` |
| 当前状态 | `memory/CONTEXT.md` | 做到哪、下一步、卡点 |
| 交接任务 | `handoff/to-trae.md` / `to-hermes.md` | 任务卡、验收命令 |
| 文件所有权 | `handoff/OWNER.json`（本地） | 谁在改什么 |
| 素材路径 | `docs/assets/` + README | 海报、截图、视频链接 |
| 未验证项 | `memory/CONTEXT.md` “卡点 / 未验证” | “M4 生成的 UI 未在 390px 测” |
| 链接 | README / `memory/CONTEXT.md` | 仓库、Pages、帖子、作品页 |

## 5. 不必同步（别塞进记忆）

- 聊天原文、逐步思考、工具调用流水。
- 大段命令输出（ledger 只留尾部 4000 字符；完整日志放本地）。
- 密钥、token、手机号、学号、宿舍号。
- 临时 TODO（放任务卡/会话，不进 `memory/`）。

## 6. 硬约束（外部提醒，不靠提示词自觉）

- `.pre-commit-config.yaml`：ruff、格式、大文件、私钥、YAML/JSON/TOML 检查；不通过不能提交。
- pre-push：`pytest -q`；失败禁止推送。
- GitHub Actions：push/PR 跑 ruff + format check + pytest；`main` 必须绿。
- `scripts/agent_gate.py`：同一时间只允许一个 Agent 持锁；TTL 默认 4 小时。
- `scripts/log_run.py`：重要测试落 ledger + STATE；另一个 Agent 开新会话读 STATE 即可。
- `AGENTS.md` / `.trae/rules/project_rules.md` 只做指针；规则正文在本文件，避免三处不一致。

## 7. 常见冲突处理

- 两边都改了同一文件：以持锁 Agent 的版本为准；另一个 Agent 用 `git diff` 逐段合并，不整文件覆盖。
- 测试失败但对方说“应该没问题”：以 `handoff/STATE.md` 的最新退出码为准；重跑一次并记录。
- 锁过期但对方还在跑：先 `just status`；确认进程存在就续锁（同 agent 再 `start` 会续期），不要删锁。
- 提交后 CI 红：先看 `gh run view`，修复后新 commit；不要 force push `main`。

## 8. 一行命令

```bash
just start trae "v2-core"       # 占锁
just sync trae "v2-core"        # 跑 pytest + 记录
just check                      # ruff + pytest
just end trae                   # 释放
```
