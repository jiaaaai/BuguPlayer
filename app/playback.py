"""可取消的绝对时间调度和 Win32 扫描码输入。"""

import ctypes
import os
import time
from ctypes import wintypes
from dataclasses import dataclass, field

class KeyboardInput(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", wintypes.WPARAM)]


class MouseInput(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("data", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", wintypes.WPARAM)]


class InputValue(ctypes.Union):
    _fields_ = [("keyboard", KeyboardInput), ("mouse", MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("kind", wintypes.DWORD), ("value", InputValue)]


@dataclass(frozen=True)
class ForegroundWindow:
    handle: int
    pid: int
    thread: int
    title: str = field(compare=False)

    def matches(self, keyword):
        return self.pid != os.getpid() and keyword.casefold() in self.title.casefold()


class WindowsInput:
    def __init__(self):
        if os.name != "nt":
            raise OSError("实际演奏需要 Windows。")
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        signatures = [
            ("GetForegroundWindow", wintypes.HWND, []),
            ("GetWindowThreadProcessId", wintypes.DWORD, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]),
            ("GetWindowTextW", ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
            ("GetAsyncKeyState", ctypes.c_short, [ctypes.c_int]),
            ("GetKeyboardLayout", wintypes.HANDLE, [wintypes.DWORD]),
            ("MapVirtualKeyExW", wintypes.UINT, [wintypes.UINT, wintypes.UINT, wintypes.HANDLE]),
            ("SendInput", wintypes.UINT, [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]),
        ]
        for name, result, args in signatures:
            function = getattr(user32, name)
            function.restype = result
            function.argtypes = args
        self.api = user32

    def foreground_window(self):
        hwnd = self.api.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD()
        thread = self.api.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not thread:
            return None
        title = ctypes.create_unicode_buffer(1024)
        self.api.GetWindowTextW(hwnd, title, len(title))
        return ForegroundWindow(hwnd, pid.value, thread, title.value)

    def escape_pressed(self):
        return bool(self.api.GetAsyncKeyState(0x1B) & 0x8000)

    def key_code(self, key, thread):
        code = self.api.MapVirtualKeyExW(ord(key), 4, self.api.GetKeyboardLayout(thread))
        if not code:
            raise OSError(f"无法在游戏窗口的键盘布局中找到 {key} 键。")
        return code

    def send(self, code, *, up):
        flags = 0x0008  # KEYEVENTF_SCANCODE
        if up:
            flags |= 0x0002  # KEYEVENTF_KEYUP
        if code >> 8 == 0xE0:
            flags |= 0x0001  # KEYEVENTF_EXTENDEDKEY
        event = Input(kind=1)
        event.value.keyboard = KeyboardInput(0, code & 0xFF, flags, 0, 0)
        ctypes.set_last_error(0)
        if self.api.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input)) != 1:
            error = ctypes.get_last_error()
            raise OSError(f"Windows 拒绝{'释放' if up else '按下'}键位（错误码 {error}）。"
                          "请检查游戏和工具是否以相同权限运行。")


class PlaybackStopped(Exception):
    pass


class GameFocusLost(PlaybackStopped):
    pass


class PlaybackClock:
    """界面发出暂停请求，演奏线程确认并冻结两端共享的时钟。"""
    def __init__(self):
        self.pause_requested = False
        self.state = (None, 0.0)
        self.origin = None
        self.display_tail = 0.0

    def now(self, timestamp=None):
        frozen, delay = self.state
        if frozen is not None:
            return frozen - delay
        return (time.perf_counter() if timestamp is None else timestamp) - delay

    def freeze(self):
        self.state = (time.perf_counter(), self.state[1])

    def resume(self):
        frozen, delay = self.state
        self.state = (None, delay + (time.perf_counter() - frozen))


class Playback:
    def __init__(self, timeline, duration, stop, messages, keyword, *, mode, clock=None, lead_in=0.0):
        self.timeline = timeline
        self.duration = duration
        self.stop = stop
        self.messages = messages
        self.keyword = keyword
        self.mode = mode
        self.keyboard = None
        self.f9 = False
        self.target = None
        self.held = None
        self.presses = 0
        self.releases = 0
        self.clock = clock or PlaybackClock()
        self.lead_in = lead_in

    def check(self):
        if self.stop.is_set():
            raise PlaybackStopped("已停止。")
        if self.keyboard is not None:
            if self.keyboard.escape_pressed():
                raise PlaybackStopped("已按 Esc 停止。")
            if self.target is not None:
                if self.mode == "auto":
                    down = bool(self.keyboard.api.GetAsyncKeyState(0x78) & 0x8000)
                    if down and not self.f9:
                        self.clock.pause_requested = not self.clock.pause_requested
                    self.f9 = down
                foreground = self.keyboard.foreground_window()
                if foreground != self.target or not foreground.matches(self.keyword):
                    raise GameFocusLost("游戏窗口已失焦，演奏停止。")

    def pause_if_needed(self, deadline=None):
        if not self.clock.pause_requested:
            return False
        self.clock.freeze()
        held = self.held
        if held is not None:
            self.release()
        while self.clock.pause_requested:
            self.check()
            self.stop.wait(.005)
        self.check()
        self.clock.resume()
        if held is not None and self.mode == "auto" and deadline is not None and self.clock.now() < deadline:
            self.press(held)
        return True

    def wait_until(self, deadline, *, pausable=True):
        while True:
            self.check()
            if pausable:
                self.pause_if_needed(deadline=deadline)
            remaining = deadline - self.clock.now()
            if remaining <= 0:
                return
            # 休止期间也定期检查 Esc 和前台窗口。
            self.stop.wait(min(remaining, 0.005 if self.keyboard else 0.020))

    def prepare_input(self):
        self.keyboard = WindowsInput()
        deadline = time.perf_counter() + 3
        self.messages.put(("countdown", deadline))
        self.wait_until(deadline)
        foreground = self.keyboard.foreground_window()
        if foreground is None or not foreground.matches(self.keyword):
            title = foreground.title if foreground and foreground.title else "无标题"
            raise PlaybackStopped(f"演奏取消。前台「{title}」，所需标题关键字「{self.keyword}」。")
        self.target = foreground
        self.messages.put(("target", foreground.handle))

    def key_codes(self):
        return {key: self.keyboard.key_code(key, self.target.thread) for key in {span.key for span in self.timeline}}

    def press(self, code, level=1.0):
        self.keyboard.send(code, up=False)
        self.held = code
        self.presses += 1

    def release(self):
        self.keyboard.send(self.held, up=True)
        self.held = None
        self.releases += 1

    def start_clock(self):
        self.check()
        origin = self.clock.now() + self.lead_in
        self.clock.origin = origin
        self.messages.put(("playing", origin))
        return origin

    def play(self):
        self.prepare_input()
        self.play_clocked(self.key_codes() if self.mode == "auto" else {})

    def play_clocked(self, codes):
        origin = self.start_clock()
        if self.mode == "auto":
            for span in self.timeline:
                self.wait_until(origin + span.start)
                if self.clock.now() >= origin + span.end:
                    continue
                code = codes[span.key]
                self.check()
                self.press(code, span.level)
                self.wait_until(origin + span.end)
                if self.held is not None:
                    self.release()
        self.wait_until(origin + self.duration)

    def run(self):
        status = "演奏结束。"
        outcome = "done"
        try:
            self.play()
            # 提示延后时给末音留足显示时间，不延长实际按键。
            if self.clock.display_tail and self.clock.origin is not None:
                if self.held is not None:
                    self.release()
                self.wait_until(self.clock.origin + self.duration + self.clock.display_tail)
        except GameFocusLost as error:
            outcome, status = "focus_lost", str(error)
        except PlaybackStopped as error:
            outcome, status = "stopped", str(error)
        except Exception as error:
            outcome, status = "error", str(error)
        finally:
            if self.held is not None:
                for attempt in range(3):
                    try:
                        self.release()
                    except OSError as error:
                        if attempt == 2:
                            outcome, status = "error", f"{status} {error} 请手动按一下并松开该键。"
                        else:
                            time.sleep(0.005)
                    else:
                        break
            self.messages.put((outcome, status))
