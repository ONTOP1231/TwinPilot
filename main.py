import ctypes
import sys
import keyboard
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
from config import load_settings, resource_path
from ui.html_floating_bar import HtmlFloatingBar


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class HotkeyBridge(QObject):
    triggered = pyqtSignal()


def main() -> None:
    enable_dpi_awareness()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    icon_file = resource_path("assets/twinpilot.png")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))

    settings = load_settings()
    bar = HtmlFloatingBar(settings)
    bar.show()

    bridge = HotkeyBridge()
    bridge.triggered.connect(bar.toggle_visibility)

    try:
        keyboard.add_hotkey(settings.hotkey, lambda: bridge.triggered.emit())
    except Exception:
        pass

    code = app.exec()
    try:
        keyboard.unhook_all()
    except Exception:
        pass
    sys.exit(code)


if __name__ == "__main__":
    main()
