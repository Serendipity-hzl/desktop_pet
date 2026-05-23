from __future__ import annotations

from pathlib import Path


def asset_path(relative_path: str) -> Path:
    """获取资源文件的绝对路径."""
    base = Path(__file__).resolve().parent.parent.parent
    return base / "assets" / relative_path


def data_path(filename: str) -> Path:
    """获取数据文件的绝对路径."""
    base = Path(__file__).resolve().parent.parent.parent
    return base / "data" / filename


__all__ = ["asset_path", "data_path"]
