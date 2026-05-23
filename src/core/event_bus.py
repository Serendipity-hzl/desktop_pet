from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable

Callback = Callable[..., Any]


class EventBus:
    """简单的事件总线 (发布/订阅)."""

    def __init__(self):
        self._subscribers: dict[str, list[Callback]] = defaultdict(list)

    def subscribe(self, event: str, callback: Callback) -> None:
        """订阅事件."""
        if callback not in self._subscribers[event]:
            self._subscribers[event].append(callback)

    def unsubscribe(self, event: str, callback: Callback) -> None:
        """取消订阅."""
        if callback in self._subscribers[event]:
            self._subscribers[event].remove(callback)

    def emit(self, event: str, *args: Any, **kwargs: Any) -> None:
        """触发事件."""
        for callback in self._subscribers[event]:
            callback(*args, **kwargs)

    def clear(self) -> None:
        """清除所有订阅."""
        self._subscribers.clear()


# 全局事件总线实例
event_bus = EventBus()

# 事件名称常量
EVENT_PET_CLICKED = "pet:clicked"
EVENT_PET_STATE_CHANGED = "pet:state_changed"
EVENT_PET_MOVED = "pet:moved"
EVENT_SETTINGS_CHANGED = "settings:changed"
EVENT_AI_MESSAGE_RECEIVED = "ai:message_received"
EVENT_TICK = "system:tick"


__all__ = ["EventBus", "event_bus", "EVENT_PET_CLICKED", "EVENT_PET_STATE_CHANGED",
           "EVENT_PET_MOVED", "EVENT_SETTINGS_CHANGED", "EVENT_AI_MESSAGE_RECEIVED",
           "EVENT_TICK"]
