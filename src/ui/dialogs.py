"""自定义对话框."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton,
                                QTextEdit, QVBoxLayout, QWidget)


_STYLE = """
QDialog {
    background-color: #1E1E2E;
    border: 1px solid #454575;
    border-radius: 12px;
}
QLabel {
    color: #CDD6F4;
    background: transparent;
    border: none;
}
QLabel#title {
    font-size: 15px;
    font-weight: bold;
}
QTextEdit {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #454575;
    border-radius: 8px;
    padding: 10px;
    font-size: 14px;
    selection-background-color: #585B70;
}
QTextEdit:focus {
    border: 1px solid #89B4FA;
}
QPushButton {
    border-radius: 8px;
    padding: 8px 20px;
    font-size: 13px;
    font-weight: bold;
    border: none;
}
QPushButton#ok_btn {
    background-color: #89B4FA;
    color: #1E1E2E;
}
QPushButton#ok_btn:hover {
    background-color: #B4D0FB;
}
QPushButton#cancel_btn {
    background-color: #45475A;
    color: #CDD6F4;
}
QPushButton#cancel_btn:hover {
    background-color: #585B70;
}
"""


class ChatInputDialog(QDialog):
    """自定义对话输入对话框 — 暗色主题、支持 Enter 快捷发送."""

    text_submitted = Signal(str)

    def __init__(self, pet_name: str = "小宠", parent: QWidget | None = None):
        super().__init__(parent)
        self._pet_name = pet_name
        self._init_ui()

    def _init_ui(self) -> None:
        self.setWindowTitle(f"和 {self._pet_name} 对话")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet(_STYLE)
        self.setFixedSize(380, 220)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        # 标题
        title = QLabel(f"💬 和 {self._pet_name} 说点什么吧")
        title.setObjectName("title")
        title.setFont(QFont("Microsoft YaHei", 13))
        layout.addWidget(title)

        # 输入框
        self._input = QTextEdit()
        self._input.setPlaceholderText("输入你想说的话... (Enter 发送，Shift+Enter 换行)")
        self._input.setFont(QFont("Microsoft YaHei", 11))
        self._input.setMaximumHeight(80)
        self._input.installEventFilter(self)
        layout.addWidget(self._input)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()

        self._cancel_btn = QPushButton("取消")
        self._cancel_btn.setObjectName("cancel_btn")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self._cancel_btn)

        self._ok_btn = QPushButton("发送")
        self._ok_btn.setObjectName("ok_btn")
        self._ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ok_btn.clicked.connect(self._on_submit)
        btn_layout.addWidget(self._ok_btn)

        layout.addLayout(btn_layout)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._input and event.type() == QKeyEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Return or key == Qt.Key.Key_Enter:
                if not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                    self._on_submit()
                    return True
        return super().eventFilter(obj, event)

    def _on_submit(self) -> None:
        text = self._input.toPlainText().strip()
        if text:
            self.text_submitted.emit(text)
        self.accept()

    def _position_above_parent(self) -> None:
        """将对话框定位在父部件正上方，水平居中."""
        if self.parentWidget() is None:
            return
        parent = self.parentWidget()
        pg = parent.geometry()
        dlg_w = self.width()
        dlg_h = self.height()
        # 水平居中，垂直方向置于 pet 上方 (留 12px 间距)
        x = pg.x() + (pg.width() - dlg_w) // 2
        y = pg.y() - dlg_h - 12
        # 避免超出屏幕上边缘
        screen = parent.screen()
        if screen:
            geo = screen.availableGeometry()
            if y < geo.top():
                y = pg.y() + pg.height() + 12  # 放下方
        self.move(max(geo.left(), min(x, geo.right() - dlg_w)) if screen else x,
                  y)

    @classmethod
    def get_text(cls, pet_name: str = "小宠", parent: QWidget | None = None) -> tuple[str, bool]:
        """弹出对话框并返回 (text, ok).

        使用方式与 QInputDialog.getText 一致::

            text, ok = ChatInputDialog.get_text("小宠", parent=pet_widget)
        """
        dlg = cls(pet_name, parent)
        dlg._position_above_parent()
        result = dlg.exec()
        text = dlg._input.toPlainText().strip()
        return text, result == QDialog.DialogCode.Accepted


__all__ = ["ChatInputDialog"]
