"""鼠标交互处理 — 悬停效果 + 抚摸手势检测."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QPoint, Signal

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget


class PettingDetector(QObject):
    """抚摸手势检测器.

    检测鼠标在宠物上的快速滑动 (宠物抚摸)：
    - 在短时间内鼠标移动超过阈值距离即触发
    - 用于提供无点击的抚摸交互
    """

    petted = Signal()  # 检测到抚摸手势

    def __init__(self, widget: QWidget, threshold: float = 120.0,
                 window: float = 0.8, parent: QObject | None = None):
        """
        Args:
            widget: 被监听的目标部件
            threshold: 触发抚摸的最小累计像素距离
            window: 时间窗口 (秒)
        """
        super().__init__(parent)
        self._widget = widget
        self._threshold = threshold
        self._window = window

        self._last_pos: QPoint | None = None
        self._distance: float = 0.0
        self._start_time: float = 0.0
        self._enabled: bool = True

        widget.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:
        if obj is not self._widget or not self._enabled:
            return False

        if event.type() == QEvent.Type.Enter:
            self._start_time = time.time()
            self._distance = 0.0
            self._last_pos = event.globalPosition().toPoint()
        elif event.type() == QEvent.Type.MouseButtonPress:
            self._distance = 0.0
            self._start_time = time.time()
        elif event.type() == QEvent.Type.MouseMove:
            now = time.time()
            if now - self._start_time > self._window:
                self._start_time = now
                self._distance = 0.0
                self._last_pos = event.globalPosition().toPoint()
            else:
                pos = event.globalPosition().toPoint()
                if self._last_pos:
                    self._distance += (pos - self._last_pos).manhattanLength()
                self._last_pos = pos
                if self._distance >= self._threshold:
                    self._distance = 0.0
                    self._start_time = now
                    self.petted.emit()
        elif event.type() == QEvent.Type.Leave:
            self._last_pos = None
            self._distance = 0.0

        return False  # 不拦截事件

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self._last_pos = None
            self._distance = 0.0


__all__ = ["PettingDetector"]
