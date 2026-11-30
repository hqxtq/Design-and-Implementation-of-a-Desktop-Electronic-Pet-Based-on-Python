"""程序入口：创建 QApplication、加载图标、启动桌宠。"""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from app.assets import app_icon
from app.constants import APP_NAME
from app.pet import Pet


def main() -> int:
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    icon = app_icon()
    if icon is not None:
        app.setWindowIcon(icon)

    # Windows：给进程一个独立的 AppUserModelID，否则任务栏会把桌宠
    # 归到 python.exe 下面，显示的是 Python 图标而不是我们自己的。
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DeskPet.Pet.1")
    except Exception:
        pass

    pet = Pet()
    pet.show()

    auto = os.environ.get("DESHPET_AUTOCLOSE")
    if auto:
        QTimer.singleShot(int(float(auto) * 1000), pet._quit)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
