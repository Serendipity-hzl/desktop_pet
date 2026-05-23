"""桌面宠物主窗口 — 透明置顶、可拖拽、精灵动画、自主移动."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QEnterEvent, QFont, QMouseEvent,
                            QPainter, QPaintEvent)
from PySide6.QtWidgets import QWidget

from src.core.event_bus import event_bus, EVENT_PET_CLICKED, EVENT_PET_MOVED
from src.pet.animation import AnimationController, AnimationState, Direction
from src.pet.sprite import SpriteSet
from src.utils.logger import logger

if TYPE_CHECKING:
    from src.pet.behavior import BehaviorEngine
    from src.pet.state import PetState


class PetWidget(QWidget):
    """桌面宠物主窗口.

    特性:
    - 无边框透明背景 / 始终置顶
    - 鼠标拖拽 + 点击检测
    - 四方向精灵动画 (SpriteSet)
    - 自主行走 + 边界检测
    - 情感状态驱动外观
    """

    clicked = Signal()
    moved = Signal(int, int)
    drag_started = Signal()
    drag_ended = Signal()
    petted = Signal()  # 被抚摸 (来自 PettingDetector)
    quit_requested = Signal()  # 请求退出应用

    BORDER_MARGIN = 4
    INTERACTION_RECOVER_MS = 2500  # 交互动画恢复时间

    def __init__(self, name: str = "小宠", parent: QWidget | None = None):
        super().__init__(parent)

        self._name = name
        self._sprite_set = SpriteSet()
        self._anim = AnimationController(frame_count=1, fps=6.0)
        self._direction: Direction = Direction.DOWN

        # 自主行走
        self._walk_target: QPoint | None = None
        self._walk_speed: float = 80.0

        # 拖拽
        self._dragging = False
        self._drag_offset = QPoint(0, 0)
        self._show_outline = True
        self._last_click_time: float = 0.0

        # 交互动画定时器
        self._interaction_timer: QTimer | None = None

        # 关联系统
        self._state: PetState | None = None
        self._behavior: BehaviorEngine | None = None

        self._init_window()
        self._init_sprites()
        self._setup_menu()

    # ===== 初始化 =====

    def _init_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        screen = self.screen()
        sw, sh = 128, 128
        if screen:
            geo = screen.availableGeometry()
            x = geo.right() - sw - 60
            y = geo.bottom() - sh - 80
        else:
            x, y = 1100, 600

        self.setGeometry(x, y, sw + self.BORDER_MARGIN * 2,
                         sh + self.BORDER_MARGIN * 2 + 24)
        self.setMinimumSize(32, 32)

    def _init_sprites(self) -> None:
        self._sprite_set.set_default(128, 128)
        self._anim.direction = self._direction
        self._anim.set_state(AnimationState.IDLE)
        self._sync_size()

    def set_skin(self, skin_dir: str | Path, target_size: int = 128) -> int:
        """从指定目录加载自定义精灵图并替换当前皮肤.

        目录内的文件命名约定: ``<state>_<direction>.png``
        例如: ``idle_down.png``, ``walk_left.png``, ``happy_right.png``

        图片会被缩放到 target_size × target_size。
        返回成功加载的图片数量.
        """
        skin_path = Path(skin_dir)
        loaded = self._sprite_set.load_from_directory(skin_path, target_size=target_size)
        if loaded > 0:
            self._anim.reset()
            sprite = self._active_sprite()
            if sprite:
                self._anim.frame_count = sprite.frame_count
            self._sync_size()
            self.update()
        return loaded

    def _sync_size(self) -> None:
        sprite = self._active_sprite()
        if sprite:
            w = sprite.width + self.BORDER_MARGIN * 2
            h = sprite.height + self.BORDER_MARGIN * 2 + 24
            self.resize(w, h)

    def _active_sprite(self):
        return self._sprite_set.get(self._direction, self._anim.state)

    def _setup_menu(self) -> None:
        from src.interaction.right_menu import PetMenu
        self._menu = PetMenu.from_pet_widget(self, parent=self)

    # ===== 渲染 =====

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        sprite = self._active_sprite()
        if sprite is None:
            return
        frame = sprite.current_frame
        if frame is None:
            return

        mx = self.BORDER_MARGIN
        my = self.BORDER_MARGIN
        painter.drawPixmap(mx, my, frame.width(), frame.height(), frame)

        # 名字标签
        if self._show_outline:
            label_y = my + frame.height() + 2
            painter.setFont(QFont("Microsoft YaHei", 9))
            text_rect = painter.boundingRect(
                mx, label_y, frame.width(), 20,
                Qt.AlignmentFlag.AlignCenter, self._name,
            )
            painter.setBrush(QColor(0, 0, 0, 120))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(text_rect.adjusted(-6, 0, 6, 4), 6, 6)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._name)

            # 状态条 (心情颜色)
            bar_y = label_y + 22
            bar_w = frame.width()
            bar_h = 4
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 80))
            painter.drawRoundedRect(mx, bar_y, bar_w, bar_h, 2, 2)
            if self._state:
                mood_color = {
                    "happy": "#FFD700",
                    "neutral": "#90EE90",
                    "sad": "#87CEEB",
                    "angry": "#FF6B6B",
                }.get(self._state.mood.value, "#90EE90")
                energy_ratio = self._state.energy / 100.0
                painter.setBrush(QColor(mood_color))
                painter.drawRoundedRect(mx, bar_y, int(bar_w * energy_ratio), bar_h, 2, 2)

    # ===== 游戏循环更新 =====

    def update_all(self, dt: float) -> None:
        """每帧由主循环调用 — 推进动画 + 移动 + 行为 + 状态."""
        self._update_animation(dt)
        self._update_movement(dt)
        if self._state:
            self._state.update(dt)
            self._sync_mood_animation()

    def _update_animation(self, dt: float) -> None:
        new_frame = self._anim.update(dt)
        if new_frame is not None:
            sprite = self._active_sprite()
            if sprite:
                sprite.frame_index = new_frame
        if new_frame is not None:
            self.update()

    def _update_movement(self, dt: float) -> None:
        """朝 walk_target 移动，到达后切回 idle."""
        if self._dragging or self._walk_target is None:
            return

        pos = self.pos()
        tx, ty = self._walk_target.x(), self._walk_target.y()
        dx = tx - pos.x()
        dy = ty - pos.y()
        dist = math.hypot(dx, dy)

        if dist < 3:
            self._walk_target = None
            self.set_state(AnimationState.IDLE)
            return

        step = self._walk_speed * dt
        if step >= dist:
            self.move(tx, ty)
            self._walk_target = None
            self.set_state(AnimationState.IDLE)
        else:
            new_x = int(pos.x() + dx / dist * step)
            new_y = int(pos.y() + dy / dist * step)
            self.move(new_x, new_y)
            self.moved.emit(new_x, new_y)
            event_bus.emit(EVENT_PET_MOVED, x=new_x, y=new_y)

    def _sync_mood_animation(self) -> None:
        """根据 PetState.mood 切换动画状态."""
        if self._state is None:
            return
        mood = self._state.mood
        if self._anim.state in (AnimationState.WALK,):
            return  # 行走中不打断
        mapping = {
            "happy": AnimationState.HAPPY,
            "neutral": AnimationState.IDLE,
            "sad": AnimationState.SAD,
            "angry": AnimationState.ANGRY,
        }
        target_state = mapping.get(mood.value, AnimationState.IDLE)
        if self._anim.state != target_state:
            self.set_state(target_state)

    # ===== 方向 & 动画 =====

    def set_direction(self, direction: Direction) -> None:
        if direction != self._direction:
            self._direction = direction
            self._anim.direction = direction
            sprite = self._active_sprite()
            if sprite:
                self._anim.frame_count = sprite.frame_count
            self.update()

    def _auto_direction(self, dx: float, dy: float) -> None:
        """根据位移向量自动计算朝向."""
        if abs(dx) > abs(dy):
            self.set_direction(Direction.RIGHT if dx > 0 else Direction.LEFT)
        else:
            self.set_direction(Direction.DOWN if dy > 0 else Direction.UP)

    def set_state(self, state: AnimationState, frame_count: int | None = None,
                  fps: float | None = None) -> None:
        self._anim.set_state(state, frame_count, fps)
        sprite = self._active_sprite()
        if sprite:
            self._anim.frame_count = sprite.frame_count
        self.update()

    # ===== 自主行走 =====

    def walk_to(self, x: int, y: int) -> None:
        """命令宠物走到指定桌面坐标."""
        pos = self.pos()
        dx = x - pos.x()
        dy = y - pos.y()
        self._auto_direction(dx, dy)
        self._walk_target = QPoint(x, y)
        self.set_state(AnimationState.WALK, fps=8.0)

    def idle(self) -> None:
        """停止行走，回到待机."""
        self._walk_target = None
        if self._state:
            self._sync_mood_animation()
        else:
            self.set_state(AnimationState.IDLE)

    # ===== 鼠标事件 =====

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            if self._behavior:
                self._behavior.on_drag_start()
            self.drag_started.emit()
        elif event.button() == Qt.MouseButton.RightButton:
            self._on_right_click(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            # 边界约束
            new_pos = self._clamp_to_screen(new_pos)
            self.move(new_pos)
            self.moved.emit(new_pos.x(), new_pos.y())
            event_bus.emit(EVENT_PET_MOVED, x=new_pos.x(), y=new_pos.y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._dragging = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                if self._behavior:
                    self._behavior.on_drag_end()
                self.drag_ended.emit()
                # 拖拽距离 < 5px 视为点击
                offset = (event.globalPosition().toPoint()
                          - self.pos() - self._drag_offset)
                if offset.manhattanLength() < 5:
                    self._on_clicked()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        pass  # 双击不再额外触发 click，由 mouseReleaseEvent 统一处理

    def enterEvent(self, event: QEnterEvent) -> None:
        self._show_outline = True
        self.update()

    def leaveEvent(self, event) -> None:
        self._show_outline = False
        self.update()

    # ===== 边界检测 =====

    def _clamp_to_screen(self, pos: QPoint) -> QPoint:
        """将坐标约束在当前屏幕可用区域内."""
        screen = self.screen()
        if screen is None:
            return pos
        geo = screen.availableGeometry()
        w, h = self.width(), self.height()
        x = max(geo.left(), min(pos.x(), geo.right() - w))
        y = max(geo.top(), min(pos.y(), geo.bottom() - h))
        return QPoint(x, y)

    # ===== 交互动画 =====

    def play_interaction(self, state: AnimationState, duration_ms: int | None = None) -> None:
        """播放一段限时交互动画，之后自动恢复 mood 动画."""
        self.set_state(state)
        if self._interaction_timer:
            self._interaction_timer.stop()
        self._interaction_timer = QTimer(self)
        self._interaction_timer.setSingleShot(True)
        self._interaction_timer.timeout.connect(self._on_interaction_end)
        self._interaction_timer.start(duration_ms or self.INTERACTION_RECOVER_MS)

    def _on_interaction_end(self) -> None:
        """交互动画结束，恢复 mood 动画."""
        if self._anim.state != AnimationState.WALK:
            self._sync_mood_animation()

    # ===== 菜单回调 =====

    def _on_clicked(self) -> None:
        now = time.time()
        if now - self._last_click_time < 0.5:
            return
        self._last_click_time = now
        self.clicked.emit()
        event_bus.emit(EVENT_PET_CLICKED, name=self._name)
        if self._state:
            self._state.stroke()
        logger.debug(f"宠物 '{self._name}' 被点击")

    def _on_right_click(self, event: QMouseEvent) -> None:
        self._menu.exec(event.globalPosition().toPoint())

    def feed_pet(self) -> None:
        if self._state:
            self._state.feed()
        self.play_interaction(AnimationState.EAT)
        logger.info("喂食宠物")

    def stroke_pet(self) -> None:
        if self._state:
            self._state.stroke()
        self.play_interaction(AnimationState.HAPPY)
        logger.info("抚摸宠物")

    def play_pet(self) -> None:
        if self._state:
            self._state.play()
        self.play_interaction(AnimationState.HAPPY)
        logger.info("和宠物玩耍")

    def sleep_pet(self) -> None:
        if self._state:
            self._state.rest()
        self.play_interaction(AnimationState.SLEEP)
        logger.info("宠物睡觉")

    def open_settings(self) -> None:
        logger.info("打开设置窗口")

    def quit_app(self) -> None:
        self.quit_requested.emit()

    # ===== 属性 & 绑定 =====

    def bind_state(self, state: PetState) -> None:
        self._state = state
        self._sync_mood_animation()

    def bind_behavior(self, behavior: BehaviorEngine) -> None:
        self._behavior = behavior

    def set_name(self, name: str) -> None:
        self._name = name
        self.update()

    def set_click_through(self, enabled: bool) -> None:
        if enabled:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)

    @property
    def name(self) -> str:
        return self._name

    @property
    def direction(self) -> Direction:
        return self._direction

    @property
    def sprite_set(self) -> SpriteSet:
        return self._sprite_set

    @property
    def animation(self) -> AnimationController:
        return self._anim

    @property
    def is_walking(self) -> bool:
        return self._walk_target is not None

    @property
    def walk_target(self) -> QPoint | None:
        return self._walk_target

    @property
    def walk_speed(self) -> float:
        return self._walk_speed

    @walk_speed.setter
    def walk_speed(self, value: float) -> None:
        self._walk_speed = max(10.0, value)

    @property
    def state(self) -> PetState | None:
        return self._state


__all__ = ["PetWidget"]
