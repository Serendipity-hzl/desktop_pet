from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from src.core.event_bus import event_bus, EVENT_TICK

DEFAULT_FPS = 30


class GameLoop(QObject):
    """基于 QTimer 的游戏主循环."""

    tick = Signal(float)  # delta_time (秒)

    def __init__(self, fps: int = DEFAULT_FPS, parent: QObject | None = None):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._fps = fps
        self._interval_ms = int(1000.0 / fps)

    def start(self) -> None:
        self._timer.start(self._interval_ms)

    def stop(self) -> None:
        self._timer.stop()

    @property
    def fps(self) -> int:
        return self._fps

    @fps.setter
    def fps(self, value: int) -> None:
        self._fps = max(1, value)
        self._interval_ms = int(1000.0 / self._fps)
        if self._timer.isActive():
            self._timer.setInterval(self._interval_ms)

    def _on_tick(self) -> None:
        dt = self._interval_ms / 1000.0
        self.tick.emit(dt)
        event_bus.emit(EVENT_TICK, dt=dt)


__all__ = ["GameLoop"]
