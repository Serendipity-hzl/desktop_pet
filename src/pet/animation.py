from __future__ import annotations

from enum import Enum, auto


class Direction(Enum):
    """四方向枚举."""
    DOWN = "down"
    UP = "up"
    LEFT = "left"
    RIGHT = "right"


class AnimationState(Enum):
    """动画状态枚举."""
    IDLE = auto()
    WALK = auto()
    HAPPY = auto()
    SAD = auto()
    ANGRY = auto()
    SLEEP = auto()
    EAT = auto()


class AnimationController:
    """动画状态机 — 管理帧切换."""

    def __init__(self, frame_count: int = 1, fps: float = 8.0):
        self._frame_count = frame_count
        self._fps = fps
        self._frame_index: int = 0
        self._accumulator: float = 0.0
        self._state: AnimationState = AnimationState.IDLE
        self._direction: Direction = Direction.DOWN
        self._playing: bool = True
        self._loop: bool = True

    def update(self, dt: float) -> int | None:
        """推进动画，返回新帧索引（若帧变化）."""
        if not self._playing or self._frame_count <= 1:
            return None

        self._accumulator += dt
        frame_duration = 1.0 / self._fps

        if self._accumulator >= frame_duration:
            self._accumulator -= frame_duration
            next_idx = self._frame_index + 1
            if next_idx >= self._frame_count:
                if self._loop:
                    self._frame_index = 0
                # else: stay on last frame
            else:
                self._frame_index = next_idx
            return self._frame_index

        return None

    def play(self) -> None:
        self._playing = True

    def pause(self) -> None:
        self._playing = False

    def reset(self) -> None:
        self._frame_index = 0
        self._accumulator = 0.0

    def set_state(self, state: AnimationState, frame_count: int | None = None,
                  fps: float | None = None) -> None:
        if state != self._state or frame_count is not None or fps is not None:
            self._state = state
            self.reset()
        if frame_count is not None:
            self._frame_count = frame_count
        if fps is not None:
            self._fps = fps

    @property
    def state(self) -> AnimationState:
        return self._state

    @property
    def direction(self) -> Direction:
        return self._direction

    @direction.setter
    def direction(self, value: Direction) -> None:
        self._direction = value

    @property
    def frame_index(self) -> int:
        return self._frame_index

    @frame_index.setter
    def frame_index(self, value: int) -> None:
        if self._frame_count > 0:
            self._frame_index = value % self._frame_count

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @frame_count.setter
    def frame_count(self, value: int) -> None:
        self._frame_count = max(1, value)
        self._frame_index = self._frame_index % self._frame_count

    @property
    def fps(self) -> float:
        return self._fps

    @fps.setter
    def fps(self, value: float) -> None:
        self._fps = max(0.1, value)

    @property
    def playing(self) -> bool:
        return self._playing

    @property
    def loop(self) -> bool:
        return self._loop

    @loop.setter
    def loop(self, value: bool) -> None:
        self._loop = value


__all__ = ["Direction", "AnimationState", "AnimationController"]
