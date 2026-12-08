import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from cat_overlay import CatOverlay
from sprite_manager import SpriteManager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(BASE_DIR, "frames")

# Offsets so two cats don't spawn exactly on top of each other.
SPAWN_OFFSET = {"orange": -220, "black": 220}


def parse_pets(argv):
    arg = argv[1].lower() if len(argv) > 1 else "both"
    if arg in ("orange", "black"):
        return [arg]
    if arg == "both":
        return ["orange", "black"]
    print(f"Unknown pet '{arg}', expected orange/black/both. Defaulting to both.")
    return ["orange", "black"]


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    pets = parse_pets(sys.argv)
    active = []

    for pet in pets:
        sprite_mgr = SpriteManager(os.path.join(FRAMES_DIR, pet), scale=0.9)
        sprite_mgr.preload_all()
        offset = SPAWN_OFFSET[pet] if len(pets) > 1 else 0
        overlay = CatOverlay(sprite_mgr, start_x_offset=offset)
        overlay.show()
        active.append(overlay)

        def on_closed(overlay=overlay):
            if overlay in active:
                active.remove(overlay)
            if not active:
                app.quit()

        overlay.closed.connect(on_closed)

    icon_path = os.path.join(FRAMES_DIR, pets[0], "idle_0.png")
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
