"""换模型防呆状态机（P2-3，规格 `docs/direct.md` §3）。

纯逻辑、无 IO：只在直连模式 `syllab chat` 内使用。
窗口内切模型 → 告警；未输入新内容就切回 → 解除；有输入后再切回 → 仍告警。
"""

from __future__ import annotations

from typing import Any

NONE = "none"
WARNING = "warning"
CLEARED = "cleared"


class ModelGuard:
    """记录当前 / 上一个模型与告警状态，供 `/model` 打印防呆事件。"""

    def __init__(self, model: str) -> None:
        self.current = model
        self.previous: str | None = None
        self.alert = False
        self.input_since_switch = False

    def switch_to(self, new_model: str) -> str:
        """切换模型，返回事件名：`none`（同模型）/ `warning` / `cleared`（切回且无新输入）。"""
        if new_model == self.current:
            return NONE
        if self.alert and new_model == self.previous and not self.input_since_switch:
            self.current = new_model
            self.previous = None
            self.alert = False
            self.input_since_switch = False
            return CLEARED
        self.previous = self.current
        self.current = new_model
        self.alert = True
        self.input_since_switch = False
        return WARNING

    def record_input(self) -> None:
        """本轮有新输入：之后切回原模型不再解除告警。"""
        self.input_since_switch = True

    def state(self) -> dict[str, Any]:
        return {
            "current": self.current,
            "previous": self.previous,
            "alert": self.alert,
            "input_since_switch": self.input_since_switch,
        }
