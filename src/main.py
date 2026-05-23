"""AI 桌面宠物 - 程序入口."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.core.app import PetApp


def main() -> int:
    # 高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("AI-Desktop-Pet")
    app.setApplicationDisplayName("AI 桌面宠物")
    app.setQuitOnLastWindowClosed(False)

    pet_app = PetApp(app)
    return pet_app.run()


if __name__ == "__main__":
    sys.exit(main())
