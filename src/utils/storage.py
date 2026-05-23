from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def read_json(filepath: Path) -> dict[str, Any]:
    """读取 JSON 文件，文件不存在则返回空字典."""
    if not filepath.exists():
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(filepath: Path, data: dict[str, Any]) -> None:
    """写入 JSON 文件，自动创建父目录."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


__all__ = ["read_json", "write_json"]
