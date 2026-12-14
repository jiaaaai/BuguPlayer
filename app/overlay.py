"""在前台游戏上方显示当前键位和接下来的音符。"""

import ctypes
import tkinter as tk
from ctypes import wintypes
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE = -20
GA_ROOT = 2
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010

SECONDARY = "#BCD6C9"


class OverlayWindow:
    def configure_window(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        pointer_size = ctypes.sizeof(ctypes.c_void_p)
        get_style = user32.GetWindowLongPtrW if pointer_size == 8 else user32.GetWindowLongW
        set_style = user32.SetWindowLongPtrW if pointer_size == 8 else user32.SetWindowLongW
        signatures = [
            (user32.GetAncestor, wintypes.HWND, [wintypes.HWND, wintypes.UINT]),
            (get_style, ctypes.c_ssize_t, [wintypes.HWND, ctypes.c_int]),
            (set_style, ctypes.c_ssize_t, [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]),
            (user32.GetClientRect, wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
            (user32.ClientToScreen, wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]),
            (user32.GetAsyncKeyState, ctypes.c_short, [ctypes.c_int]),
            (user32.GetForegroundWindow, wintypes.HWND, []),
            (user32.GetWindowRect, wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
            (user32.SetWindowPos, wintypes.BOOL, [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                                ctypes.c_int, ctypes.c_int, wintypes.UINT]),
        ]
        for function, result, args in signatures:
            function.restype = result
            function.argtypes = args
        self.api = user32
        self.handle = user32.GetAncestor(self.window.winfo_id(), GA_ROOT)
        self.get_style, self.set_style = get_style, set_style
        self.set_passthrough(True)
        if not self.position(24, 24):
            raise ctypes.WinError(ctypes.get_last_error())

    def set_passthrough(self, enabled):
        style = self.get_style(self.handle, GWL_EXSTYLE) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        style = style | WS_EX_TRANSPARENT if enabled else style & ~WS_EX_TRANSPARENT
        ctypes.set_last_error(0)
        previous = self.set_style(self.handle, GWL_EXSTYLE, style)
        if not previous and ctypes.get_last_error():
            raise ctypes.WinError(ctypes.get_last_error())

    def position(self, x, y):
        return self.api.SetWindowPos(self.handle, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)


