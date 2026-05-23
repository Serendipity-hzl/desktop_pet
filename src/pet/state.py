"""宠物情感/状态管理系统."""

from __future__ import annotations

import time
from enum import Enum
from pathlib import Path

from src.core.event_bus import event_bus, EVENT_PET_STATE_CHANGED
from src.utils.helpers import data_path
from src.utils.storage import read_json, write_json


class Mood(Enum):
    HAPPY = "happy"
    NEUTRAL = "neutral"
    SAD = "sad"
    ANGRY = "angry"


class PetState:
    """宠物状态 — 管理精力、饥饿、亲密度和心情.

    状态随时间自然衰减，交互可恢复。达到阈值触发心情切换。
    """

    # ---- 常量 ----
    MAX = 100.0
    MIN = 0.0

    # 衰减/增长速率 (/秒)
    ENERGY_DECAY = 0.04
    HUNGER_GROWTH = 0.025
    AFFECTION_DECAY = 0.015

    # 心情阈值
    THRESHOLD_ENERGY_TIRED = 25.0
    THRESHOLD_HUNGER_HUNGRY = 75.0
    THRESHOLD_AFFECTION_LONELY = 30.0
    THRESHOLD_HAPPY_ENERGY = 45.0
    THRESHOLD_HAPPY_AFFECTION = 45.0

    # 交互量
    FEED_AMOUNT = 25.0
    PET_AMOUNT = 10.0
    PLAY_AMOUNT = 15.0
    PLAY_ENERGY_COST = 5.0
    SLEEP_AMOUNT = 35.0

    def __init__(self):
        self.energy: float = 80.0
        self.hunger: float = 20.0
        self.affection: float = 55.0
        self._mood: Mood = Mood.NEUTRAL
        self._dirty: bool = False

    # ---- 每帧更新 ----

    def update(self, dt: float) -> None:
        """每帧调用，推进自然衰减/增长."""
        prev_energy = self.energy
        prev_hunger = self.hunger
        prev_affection = self.affection

        self.energy = max(self.MIN, self.energy - self.ENERGY_DECAY * dt)
        self.hunger = min(self.MAX, self.hunger + self.HUNGER_GROWTH * dt)
        self.affection = max(self.MIN, self.affection - self.AFFECTION_DECAY * dt)

        self._recalculate_mood()

        if (prev_energy != self.energy or prev_hunger != self.hunger
                or prev_affection != self.affection):
            self._dirty = True

    def _recalculate_mood(self) -> None:
        old = self._mood
        if self.hunger > self.THRESHOLD_HUNGER_HUNGRY:
            self._mood = Mood.ANGRY
        elif self.energy < self.THRESHOLD_ENERGY_TIRED:
            self._mood = Mood.SAD
        elif self.affection < self.THRESHOLD_AFFECTION_LONELY:
            self._mood = Mood.SAD
        elif self.energy >= self.THRESHOLD_HAPPY_ENERGY and self.affection >= self.THRESHOLD_HAPPY_AFFECTION:
            self._mood = Mood.HAPPY
        else:
            self._mood = Mood.NEUTRAL

        if old != self._mood:
            self._dirty = True
            event_bus.emit(EVENT_PET_STATE_CHANGED, old=old, new=self._mood)

    # ---- 交互 ----

    def feed(self, amount: float | None = None) -> None:
        self.hunger = max(self.MIN, self.hunger - (amount or self.FEED_AMOUNT))
        self._recalculate_mood()
        self._dirty = True

    def stroke(self, amount: float | None = None) -> None:
        """抚摸."""
        self.affection = min(self.MAX, self.affection + (amount or self.PET_AMOUNT))
        self._recalculate_mood()
        self._dirty = True

    def play(self, amount: float | None = None, cost: float | None = None) -> None:
        self.affection = min(self.MAX, self.affection + (amount or self.PLAY_AMOUNT))
        self.energy = max(self.MIN, self.energy - (cost or self.PLAY_ENERGY_COST))
        self._recalculate_mood()
        self._dirty = True

    def rest(self, amount: float | None = None) -> None:
        """睡觉恢复精力."""
        self.energy = min(self.MAX, self.energy + (amount or self.SLEEP_AMOUNT))
        self._recalculate_mood()
        self._dirty = True

    # ---- 属性 ----

    @property
    def mood(self) -> Mood:
        return self._mood

    @mood.setter
    def mood(self, value: Mood) -> None:
        if value != self._mood:
            old = self._mood
            self._mood = value
            self._dirty = True
            event_bus.emit(EVENT_PET_STATE_CHANGED, old=old, new=value)

    @property
    def dirty(self) -> bool:
        return self._dirty

    def mark_clean(self) -> None:
        self._dirty = False

    def to_dict(self) -> dict:
        return {
            "energy": self.energy,
            "hunger": self.hunger,
            "affection": self.affection,
            "mood": self._mood.value,
        }

    @classmethod
    def from_dict(cls, d: dict) -> PetState:
        state = cls()
        state.energy = float(d.get("energy", 80.0))
        state.hunger = float(d.get("hunger", 20.0))
        state.affection = float(d.get("affection", 55.0))
        state._mood = Mood(d.get("mood", "neutral"))
        return state

    def save(self, filepath: Path | None = None) -> None:
        fp = filepath or data_path("pet_state.json")
        write_json(fp, self.to_dict())
        self._dirty = False

    def load(self, filepath: Path | None = None) -> None:
        fp = filepath or data_path("pet_state.json")
        data = read_json(fp)
        if data:
            self.energy = float(data.get("energy", 80.0))
            self.hunger = float(data.get("hunger", 20.0))
            self.affection = float(data.get("affection", 55.0))
            self._mood = Mood(data.get("mood", "neutral"))
            self._dirty = False


__all__ = ["Mood", "PetState"]
