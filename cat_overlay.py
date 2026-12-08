import random
import time

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
)
from PySide6.QtWidgets import QWidget

import win32_utils
from behavior import Cat

MEWS = ["mrow?", "mew!", "purr~", "prrrp", ":3", "nya!"]

GRAB_MOVE_THRESHOLD = 6  # px of movement before a press becomes a drag


class CatOverlay(QWidget):
    closed = Signal()

    def __init__(self, sprite_mgr, start_x_offset=0):
        super().__init__()
        self.sprite_mgr = sprite_mgr

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_AlwaysStackOnTop, True)

        screen_geo = self._primary_available_geometry()
        start_x = screen_geo.left() + screen_geo.width() // 2 + start_x_offset
        start_y = screen_geo.bottom()
        self.cat = Cat(start_x, start_y)

        self._hwnd = None
        self._click_through = None  # tri-state so first tick always applies
        self._dragging = False
        self._press_global = None
        self._drag_offset = (0, 0)
        self._mew_text = ""

        self._wh = self.sprite_mgr.size(self.cat.anim)
        self.setFixedSize(*self._wh)
        self._reposition()

        self._last_t = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(16)

    # -- window/platform setup ------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if self._hwnd is None:
            self._hwnd = int(self.winId())
            win32_utils.init_overlay_style(self._hwnd)

    def _primary_available_geometry(self):
        return QGuiApplication.primaryScreen().availableGeometry()

    def _bounds_for(self, x, y):
        screen = QGuiApplication.screenAt(QPoint(int(x), int(y)))
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        return geo.left() + 10, geo.right() - 10, geo.bottom()

    # -- per-frame update ------------------------------------------------
    def _on_tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self._last_t)
        self._last_t = now

        cursor = QCursor.pos()
        cx, cy = cursor.x(), cursor.y()

        if not self._dragging:
            bounds = self._bounds_for(self.cat.x, self.cat.y)
        else:
            bounds = self._bounds_for(cx, cy)

        self.cat.update(dt, cx, cy, bounds, self.sprite_mgr)

        self._reposition()
        self._update_click_through(cursor)
        self.update()

    def _reposition(self):
        # Every animation shares one fixed canvas size (see extract_sprites.py),
        # so the widget is only ever sized once, in __init__ -- resizing a
        # layered always-on-top window every tick is what caused the ghosting
        # artifact seen while the cat was moving.
        w, h = self._wh
        left = int(self.cat.x - w / 2)
        top = int(self.cat.y - h)
        self.move(left, top)

    def _current_pixmap(self):
        flipped = not self.cat.facing_right
        return self.sprite_mgr.get(self.cat.anim, self.cat.frame_index, flipped)

    def _current_region(self):
        flipped = not self.cat.facing_right
        return self.sprite_mgr.get_region(self.cat.anim, self.cat.frame_index, flipped)

    def _update_click_through(self, global_cursor):
        local = global_cursor - self.pos()
        inside_widget = self.rect().contains(local)
        over_cat = inside_widget and self._current_region().contains(local)
        want_click_through = not over_cat
        if want_click_through != self._click_through:
            self._click_through = want_click_through
            if self._hwnd is not None:
                win32_utils.set_click_through(self._hwnd, want_click_through)

    # -- painting ------------------------------------------------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(0, 0, self._current_pixmap())
        if self.cat.mew:
            self._draw_mew_bubble(painter)

    def _draw_mew_bubble(self, painter: QPainter):
        font = QFont("Segoe UI", 9)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text = self._mew_text or MEWS[0]
        tw = fm.horizontalAdvance(text) + 16
        th = fm.height() + 10
        bx = max(0, min(self.width() - tw, self.width() // 2 - tw // 2))
        by = 2  # painting is clipped to the widget, so keep the bubble inside it
        rect = QRect(bx, by, tw, th)

        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        painter.setPen(QColor(90, 70, 60, 230))
        painter.setBrush(QColor(255, 250, 245, 235))
        painter.drawPath(path)
        painter.setPen(QColor(60, 45, 40, 255))
        painter.drawText(rect, Qt.AlignCenter, text)

    # -- mouse interaction ------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.close()
            return
        if event.button() != Qt.LeftButton:
            return
        self._press_global = event.globalPosition().toPoint()
        self._dragging = False
        gx, gy = self._press_global.x(), self._press_global.y()
        self._drag_offset = (gx - self.cat.x, gy - self.cat.y)

    def mouseMoveEvent(self, event):
        if self._press_global is None:
            return
        gpos = event.globalPosition().toPoint()
        if not self._dragging:
            moved = (gpos - self._press_global).manhattanLength()
            if moved < GRAB_MOVE_THRESHOLD:
                return
            self._dragging = True
            self.cat.start_drag(gpos.x(), gpos.y())
        ox, oy = self._drag_offset
        self.cat.drag_to(gpos.x() - ox, gpos.y() - oy)
        self._reposition()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self._dragging:
            self.cat.end_drag()
        else:
            self._mew_text = random.choice(MEWS)
            self.cat.on_click()
        self._dragging = False
        self._press_global = None

    # -- lifecycle ------------------------------------------------
    def closeEvent(self, event):
        self.timer.stop()
        self.closed.emit()
        super().closeEvent(event)
