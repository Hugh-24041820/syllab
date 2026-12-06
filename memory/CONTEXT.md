# 当前状态（memory/CONTEXT.md）

> 覆盖式：状态变就整段重写；≤60 行。最后更新：2026-12-06 11:25（北京时间）。

## 阶段

**v2 冲刺中**。v1 已提交（系统赛道）；工程化环境已就绪。今天 23:59 前完成真实 C51 样例、demo、README、帖子 v2 并重新提交。

## 名称与链接

- 产品：**课谱 · Syllab**；命令 `syllab`；Python 包 `syllab`。
- 本地：`tasks/03-作品开发/课谱/`
- GitHub：<https://github.com/Hugh-24041820/syllab>
- Pages：<https://hugh-24041820.github.io/syllab/>
- 社区帖：<https://forum.trae.cn/t/topic/609348>
- 作品页：<https://hackathon.xkosmos.cn/w/57abf8fc-7938-4185-92aa-1aad37d6c1f2>
- 作品 ID：`57abf8fc-7938-4185-92aa-1aad37d6c1f2`
- 同步协议：`handoff/PROTOCOL.md`；最近验证：`handoff/STATE.md`。

## 已决策

- 赛道：系统赛道（提交前从学习赛道切换；系统页面允许在截止前更换）。
- 形态：CLI 内核 + HTML 产物 + 单屏 TUI + Agent 适配；不做桌面应用、不做纯 Web。
- v0.1：`init` / `check` / `status` / `export` 可运行；`plan` / `lesson` / `notes` / `review` 先占位，不接 LLM API。
- v2：只做真实 C51 样例、4 个占位命令、学习页/landing page、README、demo、帖子重提；不做 Docker/MkDocs/全屏 TUI。

## 已完成

- v0.1 CLI：6 个测试通过；`check` 对坏样例报 4 条错误。
- 新品牌海报、终端效果图、学习页截图、学习台效果图（`docs/assets/`）。
- 初赛帖 v1 已发布并审核通过；赛事系统“提交并提取”成功，生成 v1 作品页。
- GitHub Pages 站点上线，二维码已指向新域名。
- 工程化：`uv.lock`、ruff、pytest-cov、mypy、pre-commit、GitHub Actions CI、`.editorconfig`、`.vscode`、`justfile`。
- 双 Agent 同步：`handoff/PROTOCOL.md` + `agent_gate.py` + `log_run.py`；pre-commit 拦 lint，pre-push 拦测试，CI 跑绿。

## 下一步

1. 任务卡已写进 `handoff/to-trae.md`；TRAE 从任务卡 A（v2-core）和 B（真实 C51 三课）开始。
2. 三课已定：T0 定时中断 + LED 跑马灯 / 六位数码管动态扫描 / 串口方式 1 帧格式；来源页码见任务卡。
3. 页面与 README、45–60 秒 demo；16:30 前改帖，17:30 前重新提交 v2。
4. 视频走 HTML/CSS 时间轴 + Playwright/ffmpeg 低风险路径；Revideo 作为高上限备选。

## 研究结论（2026-12-06 子代理）

- 课节骨架可直接复用 `电子课程设计\07-供电电源学习\lessons\0001-...html`；可视化资产用 `单片机学习\03-教学\assets\seg7.js` / `calc51.js`。
- 讲解模式用 `信号系统\lessons\0002-卷积.html` 的结构：结论先行、图先于式、真实错题 pitfall。
- 海报方向改用“元件丝印”（阻焊绿/金丝印/DIP-40）或“红绿批改”；旧深蓝渐变版式废弃。
- 视频工具：用户说的“rea video”= Revideo（MIT）；今天首选 HTML+Playwright+ffmpeg，Revideo/Remotion 作为备选。

## 卡点

- 距离截止约 12 小时；P0 未完成前不要碰 P1。
- M4 coding 能力未验证：核心逻辑必须测试驱动；能切代码模型就切。
- 真实课程材料要改写、标来源，不整段复制教材。
