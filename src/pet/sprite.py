from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import QGraphicsPixmapItem

from src.pet.animation import AnimationState, Direction

_BODY_COLORS: dict[str, tuple[str, str]] = {
    "happy": ("#FF8C42", "#CC6633"),
    "neutral": ("#FFB347", "#CC8833"),
    "sad": ("#87CEEB", "#5A9FBF"),
    "angry": ("#FF6B6B", "#CC4444"),
    "sleep": ("#C0A0E0", "#9070B0"),
    "eat": ("#90EE90", "#60B060"),
    "walk": ("#FF8C42", "#CC6633"),
    "idle": ("#FF8C42", "#CC6633"),
}


class Sprite:
    """精灵 — 管理单组多帧纹理."""

    def __init__(self):
        self._frames: list[QPixmap] = []
        self._frame_index: int = 0
        self._width: int = 128
        self._height: int = 128

    def load_single(self, path: Path, target_size: int | None = None) -> None:
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            raise FileNotFoundError(f"无法加载图片: {path}")
        if target_size and (pixmap.width() != target_size or pixmap.height() != target_size):
            pixmap = pixmap.scaled(target_size, target_size,
                                   Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        self._frames = [pixmap]
        self._width = pixmap.width()
        self._height = pixmap.height()

    def load_spritesheet(self, path: Path, rows: int, cols: int) -> None:
        sheet = QPixmap(str(path))
        if sheet.isNull():
            raise FileNotFoundError(f"无法加载精灵图: {path}")

        frame_w = sheet.width() // cols
        frame_h = sheet.height() // rows
        self._frames = []
        for r in range(rows):
            for c in range(cols):
                frame = sheet.copy(c * frame_w, r * frame_h, frame_w, frame_h)
                self._frames.append(frame)

        self._width = frame_w
        self._height = frame_h
        self._frame_index = 0

    def set_default_pixmap(self, width: int = 128, height: int = 128,
                           state: str = "idle", direction: Direction = Direction.DOWN) -> None:
        """生成默认占位精灵图（无外部图片时使用）."""
        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        body_fill, body_stroke = _BODY_COLORS.get(state, ("#FF8C42", "#CC6633"))

        margin = 4
        body = QRectF(margin, margin, width - 2 * margin, height - 2 * margin)

        # 身体
        painter.setBrush(QBrush(QColor(body_fill)))
        painter.setPen(QPen(QColor(body_stroke), 2))
        painter.drawEllipse(body)

        # 根据方向偏移眼睛位置
        eye_offset_x = 0
        eye_offset_y = 0
        if direction == Direction.LEFT:
            eye_offset_x = -width * 0.04
        elif direction == Direction.RIGHT:
            eye_offset_x = width * 0.04
        elif direction == Direction.UP:
            eye_offset_y = -height * 0.04

        # 眼白
        eye_r = width * 0.08
        painter.setBrush(QBrush(QColor("white")))
        painter.setPen(Qt.PenStyle.NoPen)
        le = QRectF(width * 0.3 - eye_r + eye_offset_x,
                     height * 0.35 - eye_r + eye_offset_y,
                     eye_r * 2, eye_r * 2)
        re = QRectF(width * 0.7 - eye_r + eye_offset_x,
                     height * 0.35 - eye_r + eye_offset_y,
                     eye_r * 2, eye_r * 2)
        painter.drawEllipse(le)
        painter.drawEllipse(re)

        # 瞳孔
        pupil_r = eye_r * 0.55
        painter.setBrush(QBrush(QColor("#333333")))
        lp = QRectF(width * 0.3 - pupil_r + eye_offset_x,
                     height * 0.35 - pupil_r + eye_offset_y,
                     pupil_r * 2, pupil_r * 2)
        rp = QRectF(width * 0.7 - pupil_r + eye_offset_x,
                     height * 0.35 - pupil_r + eye_offset_y,
                     pupil_r * 2, pupil_r * 2)
        painter.drawEllipse(lp)
        painter.drawEllipse(rp)

        # 嘴巴 — 根据状态变化
        mouth_path = QPainterPath()
        mx = width * 0.5 + eye_offset_x
        my = height * 0.6 + eye_offset_y
        if state in ("happy", "eat"):
            mouth_path.moveTo(mx - width * 0.12, my)
            mouth_path.quadTo(mx, my + height * 0.14, mx + width * 0.12, my)
        elif state == "sad":
            mouth_path.moveTo(mx - width * 0.12, my + height * 0.12)
            mouth_path.quadTo(mx, my, mx + width * 0.12, my + height * 0.12)
        elif state == "angry":
            mouth_path.moveTo(mx - width * 0.10, my - height * 0.02)
            mouth_path.lineTo(mx + width * 0.10, my + height * 0.06)
        elif state == "sleep":
            # 小圆嘴
            painter.setBrush(QBrush(QColor("#996644")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(mx - width * 0.04, my, width * 0.08, height * 0.06))
            painter.end()
            self._frames = [pixmap]
            self._width = width
            self._height = height
            return
        else:
            mouth_path.moveTo(mx - width * 0.10, my)
            mouth_path.quadTo(mx, my + height * 0.08, mx + width * 0.10, my)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(body_stroke), 2))
        painter.drawPath(mouth_path)

        # 行走状态的腿部动作指示
        if state == "walk":
            leg_color = QColor(body_stroke)
            leg_color.setAlpha(80)
            painter.setPen(QPen(leg_color, 2, Qt.PenStyle.DashLine))
            painter.drawLine(int(mx - width * 0.15), int(height - margin),
                             int(mx - width * 0.10), int(height - margin - 6))
            painter.drawLine(int(mx + width * 0.15), int(height - margin),
                             int(mx + width * 0.10), int(height - margin - 6))

        painter.end()
        self._frames = [pixmap]
        self._width = width
        self._height = height

    @property
    def current_frame(self) -> QPixmap | None:
        if not self._frames:
            return None
        return self._frames[self._frame_index]

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    @property
    def frame_index(self) -> int:
        return self._frame_index

    @frame_index.setter
    def frame_index(self, value: int) -> None:
        if self._frames:
            self._frame_index = value % len(self._frames)

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def size(self) -> tuple[int, int]:
        return (self._width, self._height)


class SpriteSet:
    """多方向精灵集合 — 按 Direction + AnimationState 组织 Sprite."""

    def __init__(self):
        self._entries: dict[tuple[Direction, AnimationState], Sprite] = {}

    def add(self, direction: Direction, state: AnimationState, sprite: Sprite) -> None:
        self._entries[(direction, state)] = sprite

    def get(self, direction: Direction, state: AnimationState) -> Sprite | None:
        return self._entries.get((direction, state))

    def set_default(self, width: int = 128, height: int = 128) -> None:
        """为所有方向×状态组合生成占位精灵."""
        for direction in Direction:
            for state in AnimationState:
                s = Sprite()
                s.set_default_pixmap(width, height, state=state.name.lower(), direction=direction)
                self.add(direction, state, s)

    def load_from_directory(self, path: Path, target_size: int = 128) -> int:
        """从目录加载自定义精灵图片并缩放到指定尺寸.

        命名约定: ``<state>_<direction>.png``
        例如: ``idle_down.png``, ``walk_left.png``, ``happy_right.png``

        state 名: idle, walk, happy, sad, angry, sleep, eat
        direction 名: down, up, left, right

        返回成功加载的图片数.
        """
        loaded = 0
        for direction in Direction:
            for state in AnimationState:
                filename = f"{state.name.lower()}_{direction.value}.png"
                filepath = path / filename
                if filepath.exists():
                    sprite = Sprite()
                    try:
                        sprite.load_single(filepath, target_size=target_size)
                        self.add(direction, state, sprite)
                        loaded += 1
                    except FileNotFoundError:
                        pass
        return loaded


class SpriteItem(QGraphicsPixmapItem):
    """可在 QGraphicsScene 中使用的精灵图元."""

    def __init__(self, sprite: Sprite, parent=None):
        super().__init__(parent)
        self._sprite = sprite
        self._update_pixmap()

    def _update_pixmap(self) -> None:
        frame = self._sprite.current_frame
        if frame:
            self.setPixmap(frame)

    @property
    def sprite(self) -> Sprite:
        return self._sprite


__all__ = ["Sprite", "SpriteSet", "SpriteItem"]
