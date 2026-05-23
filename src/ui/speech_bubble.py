"""对话气泡 — 浮动在宠物上方的聊天气泡窗口."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QMouseEvent,
                            QPainter, QPainterPath, QPaintEvent, QPen)
from PySide6.QtWidgets import QWidget


class SpeechBubble(QWidget):
    """浮动对话气泡.

    特性:
    - 无边框透明 / 始终置顶
    - 圆角矩形背景 + 小三角指向宠物
    - 支持"输入中..."动画
    - 点击关闭 / 超时自动消失
    """

    dismissed = Signal()

    # 样式常量
    BG_COLOR = QColor(40, 40, 50, 230)
    BORDER_COLOR = QColor(100, 100, 130, 180)
    TEXT_COLOR = QColor("#F0F0F0")
    TAIL_HEIGHT = 10
    TAIL_WIDTH = 16
    BORDER_RADIUS = 14
    PADDING = 16
    MAX_WIDTH = 300
    MIN_WIDTH = 100

    TYPING_DOTS_INTERVAL = 400  # ms

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._text: str = ""
        self._typing: bool = False
        self._typing_dots: int = 0
        self._typing_timer: QTimer | None = None
        self._auto_dismiss_timer: QTimer | None = None
        self._target_widget: QWidget | None = None

        self._init_window()

    def _init_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.hide()

    # ---- 显示 ----

    def show_text(self, text: str, anchor: QWidget | None = None,
                  duration_ms: int = 8000) -> None:
        """显示文本气泡.

        Args:
            text: 显示文本
            anchor: 锚定部件（气泡出现在其上方）
            duration_ms: 自动消失时间 (0 = 不自动消失)
        """
        self._text = text
        self._typing = False
        self._stop_typing_animation()
        self._target_widget = anchor

        self._recalc_geometry()
        if anchor:
            self._position_near_anchor(anchor)
        self.show()
        self.raise_()
        self.update()

        # 自动消失
        self._stop_auto_dismiss()
        if duration_ms > 0:
            self._auto_dismiss_timer = QTimer(self)
            self._auto_dismiss_timer.timeout.connect(self._on_dismiss)
            self._auto_dismiss_timer.setSingleShot(True)
            self._auto_dismiss_timer.start(duration_ms)

    def show_typing(self, anchor: QWidget | None = None) -> None:
        """显示 '输入中...' 动画."""
        self._text = ""
        self._typing = True
        self._typing_dots = 0
        self._target_widget = anchor

        self._recalc_geometry()
        if anchor:
            self._position_near_anchor(anchor)

        if self._typing_timer is None:
            self._typing_timer = QTimer(self)
            self._typing_timer.timeout.connect(self._tick_typing)
            self._typing_timer.start(self.TYPING_DOTS_INTERVAL)

        self.show()
        self.raise_()
        self.update()

    def _stop_typing_animation(self) -> None:
        if self._typing_timer:
            self._typing_timer.stop()
            self._typing_timer = None

    def _stop_auto_dismiss(self) -> None:
        if self._auto_dismiss_timer:
            self._auto_dismiss_timer.stop()
            self._auto_dismiss_timer = None

    def _tick_typing(self) -> None:
        self._typing_dots = (self._typing_dots + 1) % 4
        self.update()

    # ---- 位置 ----

    def _bubble_font(self) -> QFont:
        return QFont("Microsoft YaHei", 11)

    def _recalc_geometry(self) -> None:
        """根据文字内容计算气泡大小."""
        font = self._bubble_font()
        fm = QFontMetrics(font)
        text = self._text if self._text else "..."
        lines = self._wrap_text(text, fm)
        line_height = fm.height() + 4
        text_height = max(len(lines), 1) * line_height

        width = min(self.MAX_WIDTH, max(self.MIN_WIDTH,
                     max(fm.horizontalAdvance(line) for line in lines) + self.PADDING * 2))
        height = text_height + self.PADDING * 2 + self.TAIL_HEIGHT + 4

        self.resize(int(width), int(height))

    def _wrap_text(self, text: str, fm: QFontMetrics) -> list[str]:
        """简单文本换行."""
        lines: list[str] = []
        max_w = self.MAX_WIDTH - self.PADDING * 2

        for paragraph in text.split('\n'):
            current = ""
            for ch in paragraph:
                if fm.horizontalAdvance(current + ch) > max_w and current:
                    lines.append(current)
                    current = ch
                else:
                    current += ch
            if current:
                lines.append(current)

        return lines if lines else [""]

    def _position_near_anchor(self, anchor: QWidget) -> None:
        """将气泡放在锚定部件的上方."""
        anchor_geo = anchor.geometry()
        anchor_center = anchor.mapToGlobal(
            QPoint(anchor_geo.width() // 2, 0)
        )
        bx = anchor_center.x() - self.width() // 2
        by = anchor_center.y() - self.height() - 8

        # 屏幕边界约束
        screen = anchor.screen()
        if screen:
            geo = screen.availableGeometry()
            bx = max(geo.left() + 4, min(bx, geo.right() - self.width() - 4))
            by = max(geo.top() + 4, min(by, geo.bottom() - self.height() - 4))

        self.move(bx, by)

    def move_near(self, anchor: QWidget) -> None:
        """重新放置到锚定部件附近."""
        self._position_near_anchor(anchor)

    # ---- 渲染 ----

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        body_h = h - self.TAIL_HEIGHT

        # 主体圆角矩形
        body_rect = QRectF(0, 0, w, body_h)
        path = QPainterPath()
        path.addRoundedRect(body_rect, self.BORDER_RADIUS, self.BORDER_RADIUS)

        # 小三角尾巴（指向下方宠物）
        tail_cx = w // 2
        tail_path = QPainterPath()
        tail_path.moveTo(tail_cx - self.TAIL_WIDTH // 2, body_h)
        tail_path.lineTo(tail_cx, body_h + self.TAIL_HEIGHT)
        tail_path.lineTo(tail_cx + self.TAIL_WIDTH // 2, body_h)
        tail_path.closeSubpath()
        path = path.united(tail_path)

        # 填充主体
        painter.setBrush(QBrush(self.BG_COLOR))
        painter.setPen(QPen(self.BORDER_COLOR, 1.5))
        painter.drawPath(path)

        # 文字
        painter.setPen(self.TEXT_COLOR)
        painter.setFont(self._bubble_font())

        text_rect = QRectF(
            self.PADDING, self.PADDING,
            w - self.PADDING * 2, body_h - self.PADDING * 2,
        )

        if self._typing:
            dots = "." * (self._typing_dots + 1)
            painter.setPen(QColor(180, 180, 200))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, f"思考中{dots}")
        else:
            flags = Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
            painter.drawText(text_rect, int(flags), self._text)

    # ---- 交互 ----

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_dismiss()

    def _on_dismiss(self) -> None:
        self._stop_typing_animation()
        self._stop_auto_dismiss()
        self.hide()
        self.dismissed.emit()

    def dismiss(self) -> None:
        self._on_dismiss()

    def cleanup(self) -> None:
        self._stop_typing_animation()
        self._stop_auto_dismiss()
        self.hide()


__all__ = ["SpeechBubble"]
