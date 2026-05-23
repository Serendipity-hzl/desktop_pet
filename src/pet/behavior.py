"""宠物自主行为引擎 — 行走 + 主动搭话."""

from __future__ import annotations

import random
from enum import Enum, auto
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, Signal

from src.utils.logger import logger

if TYPE_CHECKING:
    from src.pet.pet_widget import PetWidget


class BehaviorAction(Enum):
    IDLE = auto()
    WALK = auto()
    TALK = auto()


class BehaviorEngine(QObject):
    """自主行为引擎 — 决策系统.

    管理三种行为：
    - IDLE: 待机 (播放 mood 动画)
    - WALK: 随机行走
    - TALK: 主动搭话 (触发对话气泡)

    信号:
        want_to_talk: 宠物想主动搭话时发射，由外部 (PetApp) 连接 ChatEngine
    """

    want_to_talk = Signal(str)  # message: 搭话内容

    # 行走参数
    MIN_IDLE_SEC = 2.0
    MAX_IDLE_SEC = 8.0
    MIN_WALK_SEC = 1.5
    MAX_WALK_SEC = 5.0
    WALK_SPEED = 80
    EDGE_MARGIN = 60

    # 搭话参数
    TALK_MIN_INTERVAL = 60.0      # 最小间隔 1 分钟
    TALK_MAX_INTERVAL = 300.0     # 最大间隔 5 分钟
    TALK_CHANCE_PER_TICK = 0.001  # 每帧概率 (~3%/秒 @30fps)

    def __init__(self, pet: PetWidget, parent: QObject | None = None):
        super().__init__(parent)
        self._pet = pet
        self._action = BehaviorAction.IDLE
        self._elapsed = 0.0
        self._action_duration = self._random_idle_duration()
        self._target: tuple[int, int] | None = None
        self._paused = False

        # 搭话计时
        self._talk_timer: float = 0.0
        self._talk_next: float = random.uniform(
            self.TALK_MIN_INTERVAL, self.TALK_MAX_INTERVAL
        )
        self._talk_enabled: bool = True

    # ===== 每帧更新 =====

    def update(self, dt: float) -> None:
        if self._paused:
            return

        self._elapsed += dt

        # 行走状态机
        if self._action == BehaviorAction.IDLE:
            if self._elapsed >= self._action_duration:
                self._start_walk()
        elif self._action == BehaviorAction.WALK:
            if self._elapsed >= self._action_duration or self._reached_target():
                self._start_idle()

        # 主动搭话计时器
        if self._talk_enabled and self._action != BehaviorAction.TALK:
            self._talk_timer += dt
            if self._talk_timer >= self._talk_next:
                self._maybe_talk()

    # ===== 行走 =====

    def _start_walk(self) -> None:
        screen = self._pet.screen()
        if screen is None:
            return

        geo = screen.availableGeometry()
        w, h = self._pet.width(), self._pet.height()

        tx = random.randint(
            geo.left() + self.EDGE_MARGIN,
            max(geo.left() + self.EDGE_MARGIN + 1,
                geo.right() - w - self.EDGE_MARGIN),
        )
        ty = random.randint(
            geo.top() + self.EDGE_MARGIN,
            max(geo.top() + self.EDGE_MARGIN + 1,
                geo.bottom() - h - self.EDGE_MARGIN),
        )

        self._action = BehaviorAction.WALK
        self._elapsed = 0.0
        self._action_duration = self._random_walk_duration()
        self._target = (tx, ty)
        self._pet.walk_to(tx, ty)
        logger.debug(f"自主行走 → ({tx}, {ty})")

    def _start_idle(self) -> None:
        self._action = BehaviorAction.IDLE
        self._elapsed = 0.0
        self._action_duration = self._random_idle_duration()
        self._target = None
        self._pet.idle()

    def _reached_target(self) -> bool:
        if self._target is None:
            return True
        pos = self._pet.pos()
        tx, ty = self._target
        return abs(pos.x() - tx) < 6 and abs(pos.y() - ty) < 6

    def _random_idle_duration(self) -> float:
        return random.uniform(self.MIN_IDLE_SEC, self.MAX_IDLE_SEC)

    def _random_walk_duration(self) -> float:
        return random.uniform(self.MIN_WALK_SEC, self.MAX_WALK_SEC)

    # ===== 主动搭话 =====

    def _maybe_talk(self) -> None:
        """根据心情决定是否主动搭话."""
        self._talk_timer = 0.0
        self._talk_next = random.uniform(
            self.TALK_MIN_INTERVAL, self.TALK_MAX_INTERVAL
        )

        state = self._pet.state
        mood = state.mood.value if state else "neutral"

        # 不同心情有不同的搭话概率
        chance = {
            "happy": 0.6,
            "neutral": 0.3,
            "sad": 0.5,
            "angry": 0.4,
        }.get(mood, 0.3)

        if random.random() < chance:
            self._action = BehaviorAction.TALK
            triggers = {
                "happy": ["好开心呀~ (๑>ᴗ<๑)", "主人真好！", "今天心情不错呢 ✨",
                         "嘻嘻，想和主人玩~"],
                "neutral": ["嗯？有什么事吗？", "好安静呢...", "主人呢？"],
                "sad": ["有点无聊... (´;ω;`)", "主人陪陪我好不好...",
                       "感觉有点累了...", "好想被摸摸头..."],
                "angry": ["哼！ (╯^□^)╯", "肚子好饿...", "不理主人了！",
                         "快给我吃的！"],
            }
            messages = triggers.get(mood, ["...嗯？"])
            msg = random.choice(messages)
            self.want_to_talk.emit(msg)
            logger.debug(f"主动搭话 (mood={mood}): '{msg}'")

            # 短暂显示后回到 idle
            QTimer.singleShot(2000, self._resume_from_talk)

    def _resume_from_talk(self) -> None:
        if self._action == BehaviorAction.TALK:
            self._action = BehaviorAction.IDLE
            self._elapsed = 0.0
            self._action_duration = self._random_idle_duration()

    # ===== 拖拽 =====

    def on_drag_start(self) -> None:
        self._paused = True
        self._pet.idle()

    def on_drag_end(self) -> None:
        self._paused = False
        self._elapsed = 0.0
        self._action_duration = random.uniform(3.0, 8.0)
        self._action = BehaviorAction.IDLE
        self._target = None

    # ===== 属性 =====

    @property
    def action(self) -> BehaviorAction:
        return self._action

    @property
    def target(self) -> tuple[int, int] | None:
        return self._target

    @property
    def talk_enabled(self) -> bool:
        return self._talk_enabled

    @talk_enabled.setter
    def talk_enabled(self, value: bool) -> None:
        self._talk_enabled = value
        if value:
            self._talk_timer = 0.0

    @property
    def talk_interval(self) -> tuple[float, float]:
        return (self.TALK_MIN_INTERVAL, self.TALK_MAX_INTERVAL)

    @talk_interval.setter
    def talk_interval(self, value: tuple[float, float]) -> None:
        self.TALK_MIN_INTERVAL, self.TALK_MAX_INTERVAL = value


__all__ = ["BehaviorAction", "BehaviorEngine"]
