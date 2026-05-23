from __future__ import annotations

from pathlib import Path

from src.utils.helpers import data_path
from src.utils.storage import read_json, write_json

DEFAULT_CONFIG: dict = {
    "pet": {
        "name": "小宠",
        "skin": "default",
        "scale": 1.0,
        "speed": 2,
    },
    "ai": {
        "provider": "openai",
        "api_key": "",
        "base_url": "",
        "model": "gpt-4o-mini",
        "temperature": 0.8,
        "max_tokens": 256,
        "persona": "你是一只可爱的桌面宠物，性格活泼开朗。用简短可爱的语气回复，偶尔加些颜文字。回复控制在1-2句话。",
    },
    "behavior": {
        "auto_walk": True,
        "talk_interval": 300,
        "auto_save": True,
        "click_through": False,
    },
    "system": {
        "auto_start": False,
        "tray_icon": True,
        "hotkeys": {},
    },
}


class ConfigManager:
    """配置管理器 (JSON 文件读写)."""

    def __init__(self, filepath: Path | None = None):
        self._filepath = filepath or data_path("config.json")
        self._data: dict = {}

    def load(self) -> dict:
        stored = read_json(self._filepath)
        self._data = _deep_merge(DEFAULT_CONFIG.copy(), stored)
        # 首次运行时配置文件不存在，自动写入默认配置
        if not self._filepath.exists():
            self.save()
        return self._data

    def save(self) -> None:
        write_json(self._filepath, self._data)

    def get(self, key_path: str, default=None):
        """通过点分隔路径获取配置值，如 'pet.name'."""
        keys = key_path.split(".")
        node = self._data
        for k in keys:
            if isinstance(node, dict) and k in node:
                node = node[k]
            else:
                return default
        return node

    def set(self, key_path: str, value) -> None:
        """通过点分隔路径设置配置值."""
        keys = key_path.split(".")
        node = self._data
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = value

    @property
    def data(self) -> dict:
        return self._data


def _deep_merge(base: dict, override: dict) -> dict:
    """深度合并两个字典，override 覆盖 base."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


config_manager = ConfigManager()


__all__ = ["ConfigManager", "config_manager", "DEFAULT_CONFIG"]
