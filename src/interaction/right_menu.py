"""右键快捷菜单 — 可配置的宠物右键菜单."""

from __future__ import annotations

from typing import Callable, TYPE_CHECKING

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QWidget

if TYPE_CHECKING:
    from src.pet.pet_widget import PetWidget


class PetMenu(QMenu):
    """宠物右键快捷菜单.

    提供统一的交互入口：喂食、抚摸、玩耍、睡觉、设置、退出。
    可通过回调自定义每个菜单项的行为。
    """

    def __init__(self, pet_name: str = "宠物",
                 callbacks: dict[str, Callable[[], None]] | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._pet_name = pet_name
        self._callbacks = callbacks or {}
        self._build()

    def _build(self) -> None:
        self.setStyleSheet("""
            QMenu {
                background-color: #2A2A35;
                border: 1px solid #555;
                border-radius: 8px;
                padding: 4px;
                color: #F0F0F0;
            }
            QMenu::item {
                padding: 6px 24px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #4A4A5A;
            }
            QMenu::separator {
                height: 1px;
                background: #444;
                margin: 4px 12px;
            }
        """)

        self._add_action("  喂食", "feed")
        self._add_action("  抚摸", "stroke")
        self._add_action("  玩耍", "play")
        self._add_action("  睡觉", "sleep")
        self.addSeparator()
        self._add_action("  设置", "settings")
        self.addSeparator()
        self._add_action("  退出", "quit")

    def _add_action(self, label: str, key: str) -> QAction:
        action = self.addAction(label)
        callback = self._callbacks.get(key)
        if callback:
            action.triggered.connect(callback)
        return action

    @classmethod
    def from_pet_widget(cls, pet: PetWidget, parent: QWidget | None = None) -> PetMenu:
        """从 PetWidget 创建菜单，自动绑定回调."""
        callbacks = {
            "feed": pet.feed_pet,
            "stroke": pet.stroke_pet,
            "play": pet.play_pet,
            "sleep": pet.sleep_pet,
            "settings": pet.open_settings,
            "quit": pet.quit_app,
        }
        return cls(pet_name=pet.name, callbacks=callbacks, parent=parent)


__all__ = ["PetMenu"]
