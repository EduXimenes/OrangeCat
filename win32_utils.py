"""Small ctypes helpers to make the overlay window behave like a true
desktop-pet overlay on Windows:

- WS_EX_TRANSPARENT: toggled on/off at runtime so mouse clicks pass through
  every transparent pixel straight to whatever app is underneath, and only
  "land" on the cat when the cursor is over an actually-opaque pixel.
- WS_EX_TOOLWINDOW: hides the window from the taskbar and Alt+Tab.
- WS_EX_NOACTIVATE: clicking the cat never steals keyboard focus from
  whatever app the user is working in.
"""
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

user32.GetWindowLongPtrW.restype = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else wintypes.LONG
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else wintypes.LONG
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else wintypes.LONG]


def _get_exstyle(hwnd: int) -> int:
    return user32.GetWindowLongPtrW(wintypes.HWND(hwnd), GWL_EXSTYLE)


def _set_exstyle(hwnd: int, style: int):
    user32.SetWindowLongPtrW(wintypes.HWND(hwnd), GWL_EXSTYLE, style)


def init_overlay_style(hwnd: int):
    """Call once after the window is created: hide from taskbar/alt-tab and
    prevent it from ever taking keyboard focus."""
    style = _get_exstyle(hwnd)
    style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    _set_exstyle(hwnd, style)


def set_click_through(hwnd: int, enabled: bool):
    style = _get_exstyle(hwnd)
    if enabled:
        style |= WS_EX_TRANSPARENT
    else:
        style &= ~WS_EX_TRANSPARENT
    _set_exstyle(hwnd, style)


def get_cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y
