"""Temporary one-to-one key translation for manual instrument sessions."""
import ctypes
from ctypes import wintypes

from score import validate_keys


class KeyEvent(ctypes.Structure):
    _fields_ = [("vk", wintypes.DWORD), ("scan", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", wintypes.WPARAM)]


class InstrumentKeys:
    """Owned by the overlay thread. Same-key lanes stay native."""
    def __init__(self, keyboard, target, keys, instrument):
        self.keyboard = keyboard
        self.api = keyboard.api
        self.window = target.handle
        self.routes = {ord(key): (i, keyboard.key_code(out, target.thread))
                       for i, (key, out) in enumerate(zip(validate_keys(keys), validate_keys(instrument)))
                       if key != out}
        self.held = set()
        self.skipped = set()
        self.handle = None
        self.enabled = False
        self.failure = None

    def install(self):
        if not self.routes:
            return
        result = ctypes.c_ssize_t
        callback = ctypes.WINFUNCTYPE(result, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        self.callback = callback(self.on_key)
        for name, restype, args in [
            ("SetWindowsHookExW", wintypes.HANDLE, [ctypes.c_int, callback, wintypes.HMODULE, wintypes.DWORD]),
            ("CallNextHookEx", result, [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]),
            ("UnhookWindowsHookEx", wintypes.BOOL, [wintypes.HANDLE]),
        ]:
            fn = getattr(self.api, name)
            fn.restype, fn.argtypes = restype, args
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel.GetModuleHandleW.restype = wintypes.HMODULE
        self.skipped = {vk for vk in self.routes if self.api.GetAsyncKeyState(vk) & 0x8000}
        self.handle = self.api.SetWindowsHookExW(13, self.callback, kernel.GetModuleHandleW(None), 0)
        if not self.handle:
            raise OSError("无法启用乐器按键映射")
        self.enabled = True

    def on_key(self, code, message, data):
        if code == 0 and not self.failure and self.api.GetForegroundWindow() == self.window:
            event = ctypes.cast(data, ctypes.POINTER(KeyEvent)).contents
            # Ignore simulated input, including our own output for swapped keys.
            if not event.flags & 0x10 and event.vk in self.routes:
                try:
                    if self.route(event.vk, bool(event.flags & 0x80)):
                        return 1
                except OSError as exc:
                    self.failure = exc
        return self.api.CallNextHookEx(self.handle, code, message, data)

    def route(self, vk, up):
        if vk not in self.routes or self.api.GetForegroundWindow() != self.window:
            return False
        _, scan = self.routes[vk]
        if up:
            self.skipped.discard(vk)
            if vk not in self.held:
                return False
            self.keyboard.send(scan, up=True)
            self.held.remove(vk)
            return True
        if vk in self.held:
            return True
        if vk in self.skipped:
            return False
        if not self.enabled or any(self.api.GetAsyncKeyState(mod) & 0x8000
                                   for mod in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            self.skipped.add(vk)
            return False
        self.keyboard.send(scan, up=False)
        self.held.add(vk)
        return True

    def set_active(self, active):
        if self.failure:
            raise self.failure
        self.enabled = active
        if not active and self.held:
            self.skipped.update(self.held)
            self.release()

    def lanes_down(self, note_codes):
        # Suppressed physical keys do not appear in GetAsyncKeyState. Using
        # the original lane also prevents a swap from scoring the output key.
        return {i for i, vk in enumerate(note_codes)
                if (vk in self.held if vk in self.routes else self.api.GetAsyncKeyState(vk) & 0x8000)}

    def release(self):
        for _ in range(3):
            for vk in tuple(self.held):
                try:
                    self.keyboard.send(self.routes[vk][1], up=True)
                except OSError as exc:
                    error = exc
                else:
                    self.held.remove(vk)
            if not self.held:
                return
        raise error

    def close(self):
        self.enabled = False
        try:
            if self.handle:
                self.api.UnhookWindowsHookEx(self.handle)
                self.handle = None
        finally:
            self.release()

