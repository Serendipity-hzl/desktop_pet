"""系统托盘图标管理."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QObject
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap, QColor, QBrush, QPen
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from src.utils.helpers import asset_path


def _make_default_icon(size: int = 32) -> QIcon:
    """生成默认托盘图标 (可爱宠物脸)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 身体 — 柔和的橙色圆
    body_color = QColor("#FFB347")
    stroke_color = QColor("#E8953A")
    m = 1
    p.setBrush(QBrush(body_color))
    p.setPen(QPen(stroke_color, 1.2))
    p.drawEllipse(m, m, size - 2 * m, size - 2 * m)

    # 耳朵
    ear_r = size * 0.15
    p.setBrush(QBrush(body_color))
    p.setPen(QPen(stroke_color, 1))
    p.drawEllipse(int(size * 0.12), int(size * 0.08), int(ear_r * 2), int(ear_r * 2))
    p.drawEllipse(int(size * 0.58), int(size * 0.08), int(ear_r * 2), int(ear_r * 2))

    # 内耳
    inner_color = QColor("#FFD4A3")
    p.setBrush(QBrush(inner_color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(int(size * 0.16), int(size * 0.12), int(ear_r * 1.3), int(ear_r * 1.3))
    p.drawEllipse(int(size * 0.62), int(size * 0.12), int(ear_r * 1.3), int(ear_r * 1.3))

    # 眼白
    eye_r = size * 0.09
    p.setBrush(QBrush(QColor("white")))
    p.setPen(QPen(QColor("#555"), 0.5))
    le_x, le_y = size * 0.28, size * 0.34
    re_x, re_y = size * 0.52, size * 0.34
    p.drawEllipse(int(le_x), int(le_y), int(eye_r * 2), int(eye_r * 2))
    p.drawEllipse(int(re_x), int(re_y), int(eye_r * 2), int(eye_r * 2))

    # 瞳孔 — 大眼萌
    pupil_r = eye_r * 0.55
    p.setBrush(QBrush(QColor("#333333")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(int(le_x + eye_r * 0.6), int(le_y + eye_r * 0.5),
                   int(pupil_r * 2), int(pupil_r * 2))
    p.drawEllipse(int(re_x + eye_r * 0.6), int(re_y + eye_r * 0.5),
                   int(pupil_r * 2), int(pupil_r * 2))

    # 高光
    highlight_r = pupil_r * 0.3
    p.setBrush(QBrush(QColor("white")))
    p.drawEllipse(int(le_x + eye_r * 0.8), int(le_y + eye_r * 0.3),
                   int(highlight_r * 2), int(highlight_r * 2))
    p.drawEllipse(int(re_x + eye_r * 0.8), int(re_y + eye_r * 0.3),
                   int(highlight_r * 2), int(highlight_r * 2))

    # 腮红
    blush_color = QColor("#FF9999")
    blush_color.setAlpha(120)
    p.setBrush(QBrush(blush_color))
    p.setPen(Qt.PenStyle.NoPen)
    blush_r = size * 0.07
    p.drawEllipse(int(size * 0.18), int(size * 0.52), int(blush_r * 2), int(blush_r * 2))
    p.drawEllipse(int(size * 0.66), int(size * 0.52), int(blush_r * 2), int(blush_r * 2))

    # 小嘴 — w 形
    mouth_pen = QPen(QColor("#CC7744"), 1)
    p.setPen(mouth_pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    mx = size * 0.5
    my = size * 0.58
    mw = size * 0.06
    pts = [(mx - mw, my - mw * 0.3), (mx - mw * 0.5, my),
           (mx, my - mw * 0.2), (mx + mw * 0.5, my), (mx + mw, my - mw * 0.3)]
    for i in range(len(pts) - 1):
        p.drawLine(int(pts[i][0]), int(pts[i][1]),
                    int(pts[i + 1][0]), int(pts[i + 1][1]))

    p.end()
    return QIcon(pixmap)


class TrayManager(QObject):
    """系统托盘管理器.

    在 Windows 任务栏托盘区显示图标，提供快捷菜单。
    """

    def __init__(self, callbacks: dict[str, Callable[[], None]] | None = None,
                 parent: QObject | None = None):
        super().__init__(parent)
        self._callbacks = callbacks or {}
        self._tray = QSystemTrayIcon(parent=self)
        self._tray.setToolTip("AI 桌面宠物")

        # 图标 — 优先用 assets 里的，否则生成默认
        icon_path = asset_path("icons/pet_tray.png")
        if icon_path.exists():
            self._tray.setIcon(QIcon(str(icon_path)))
        else:
            self._tray.setIcon(_make_default_icon())

        self._build_menu()
        self._tray.show()

    def _build_menu(self) -> None:
        menu = QMenu()

        menu.setStyleSheet("""
            QMenu {
                background-color: #2A2A35;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 3px;
                color: #F0F0F0;
            }
            QMenu::item {
                padding: 5px 20px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #4A4A5A;
            }
            QMenu::separator {
                height: 1px;
                background: #444;
                margin: 3px 10px;
            }
        """)

        self._add_action(menu, "显示/隐藏宠物", "toggle_visible")
        menu.addSeparator()
        self._add_action(menu, "喂食", "feed")
        self._add_action(menu, "玩耍", "play")
        menu.addSeparator()
        self._add_action(menu, "设置", "settings")
        menu.addSeparator()
        self._add_action(menu, "退出", "quit")

        self._tray.setContextMenu(menu)

    def _add_action(self, menu: QMenu, label: str, key: str) -> QAction:
        action = menu.addAction(label)
        cb = self._callbacks.get(key)
        if cb:
            action.triggered.connect(cb)
        return action

    def update_icon_from_pixmap(self, pixmap) -> None:
        """从 QPixmap 更新托盘图标 (缩放至合适尺寸)."""
        icon = QIcon(pixmap.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation))
        self._tray.setIcon(icon)

    def update_icon_default(self) -> None:
        """恢复默认托盘图标."""
        self._tray.setIcon(_make_default_icon())

    def show_message(self, title: str, msg: str, duration_ms: int = 3000) -> None:
        self._tray.showMessage(title, msg, QSystemTrayIcon.MessageIcon.Information,
                               duration_ms)

    @property
    def tray(self) -> QSystemTrayIcon:
        return self._tray


__all__ = ["TrayManager"]
