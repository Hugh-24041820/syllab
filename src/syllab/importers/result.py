"""适配器统一结果对象与状态词。"""

from __future__ import annotations

from dataclasses import dataclass

CONVERTED = "已转换"
PENDING = "待处理"
NEED_OCR = "需 OCR"
STATUSES = (CONVERTED, PENDING, NEED_OCR)


@dataclass
class Result:
    """一次转换的结果。

    - `status`：只取 `已转换` / `待处理` / `需 OCR`
    - `tool`：转换工具 + 版本（如 `pymupdf 1.24.10`）；未转换时为 `—`
    - `md_text`：成功时产出的 Markdown 文本
    - `reason`：失败 / 待处理原因（可空；扩展名冲突提醒也写在这里）
    """

    status: str
    tool: str = "—"
    md_text: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"非法状态词：{self.status!r}（只接受 {STATUSES}）")
