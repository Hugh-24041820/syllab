"""换模型防呆状态机测试（P2-3，规格 docs/direct.md §3）。"""

from __future__ import annotations

from syllab.model_guard import ModelGuard


def test_initial_state_has_no_alert() -> None:
    guard = ModelGuard("deepseek-chat")
    assert guard.current == "deepseek-chat"
    assert guard.previous is None
    assert guard.alert is False
    assert guard.input_since_switch is False
    assert guard.state() == {
        "current": "deepseek-chat",
        "previous": None,
        "alert": False,
        "input_since_switch": False,
    }


def test_switch_to_same_model_returns_none() -> None:
    guard = ModelGuard("a")
    assert guard.switch_to("a") == "none"
    assert guard.state() == {
        "current": "a",
        "previous": None,
        "alert": False,
        "input_since_switch": False,
    }


def test_switch_to_other_model_warns() -> None:
    guard = ModelGuard("a")
    assert guard.switch_to("b") == "warning"
    assert guard.state() == {
        "current": "b",
        "previous": "a",
        "alert": True,
        "input_since_switch": False,
    }


def test_switch_back_without_input_clears_alert() -> None:
    guard = ModelGuard("a")
    guard.switch_to("b")
    assert guard.switch_to("a") == "cleared"
    assert guard.state() == {
        "current": "a",
        "previous": None,
        "alert": False,
        "input_since_switch": False,
    }


def test_switch_back_after_input_still_warns() -> None:
    guard = ModelGuard("a")
    guard.switch_to("b")
    guard.record_input()
    assert guard.switch_to("a") == "warning"
    assert guard.state() == {
        "current": "a",
        "previous": "b",
        "alert": True,
        "input_since_switch": False,
    }


def test_switch_another_model_after_input_keeps_alert() -> None:
    guard = ModelGuard("a")
    guard.switch_to("b")
    guard.record_input()
    assert guard.switch_to("c") == "warning"
    assert guard.state()["alert"] is True
    assert guard.state()["current"] == "c"
    assert guard.state()["previous"] == "b"


def test_state_returns_a_copy() -> None:
    guard = ModelGuard("a")
    snapshot = guard.state()
    snapshot["current"] = "changed"
    assert guard.current == "a"
