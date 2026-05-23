"""键盘快捷键管理."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QObject
from PySide6.QtGui import QKeySequence, QShortcut


class KeyboardHandler(QObject):
    """应用级键盘快捷键管理器.

    使用 QShortcut 注册快捷键（需要应用窗口拥有焦点）。
    如需全局热键 (系统级)，Windows 下可扩展 pywin32 RegisterHotKey。
    """

    def __init__(self, callbacks: dict[str, Callable[[], None]] | None = None,
                 parent: QObject | None = None):
        """
        Args:
            callbacks: 键名 → 回调函数 的映射
                - "feed": 喂食
                - "play": 玩耍
                - "toggle_visible": 切换显示/隐藏
                - "settings": 打开设置
                - "quit": 退出
        """
        super().__init__(parent)
        self._callbacks = callbacks or {}
        self._shortcuts: list[QShortcut] = []
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = {
            "Ctrl+Shift+F": "feed",
            "Ctrl+Shift+P": "play",
            "Ctrl+Shift+V": "toggle_visible",
            "Ctrl+Shift+S": "settings",
            "Ctrl+Shift+Q": "quit",
        }
        for keys, action in defaults.items():
            if action in self._callbacks:
                self.register(keys, action)

    def register(self, key_sequence: str, action: str) -> QShortcut | None:
        """注册一个快捷键.

        Args:
            key_sequence: 如 "Ctrl+Shift+F"
            action: callbacks 中的键名
        """
        callback = self._callbacks.get(action)
        if callback is None:
            return None

        shortcut = QShortcut(QKeySequence(key_sequence), self.parent())
        shortcut.activated.connect(callback)
        shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._shortcuts.append(shortcut)
        return shortcut

    def set_callback(self, action: str, callback: Callable[[], None]) -> None:
        self._callbacks[action] = callback

    def unregister_all(self) -> None:
        for s in self._shortcuts:
            s.setEnabled(False)
        self._shortcuts.clear()


__all__ = ["KeyboardHandler"]
