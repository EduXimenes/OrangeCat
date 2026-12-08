import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from cat_overlay import CatOverlay
from sprite_manager import SpriteManager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(BASE_DIR, "frames")


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    sprite_mgr = SpriteManager(FRAMES_DIR, scale=0.9)
    sprite_mgr.preload_all()

    overlay = CatOverlay(sprite_mgr)
    overlay.show()

    icon_path = os.path.join(FRAMES_DIR, "idle_0.png")
    tray = QSystemTrayIcon(QIcon(icon_path), parent=app)
    tray.setToolTip("Desktop Cat")
    menu = QMenu()
    quit_action = menu.addAction("Quit Desktop Cat")
    quit_action.triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
