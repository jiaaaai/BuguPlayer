"""游戏客户区里的七轨下落谱。绘制、布局和热键操作都在 Tk 线程。"""

import language
from language import tr
import ctypes
import json
import math
import time
import tkinter as tk
from bisect import bisect_right
from ctypes import wintypes
from pathlib import Path

from library import write_library_json
from overlay import OverlayWindow
from judgment import RhythmJudge
from score import DEGREES
from library import HOME
FONT = "Microsoft YaHei UI"
LAYOUT_PATH = HOME / "overlay-layout.json"
CLEAR = "#010203"
INK = "#101C2B"
PANEL = "#152338"
TEXT = "#F6FAFF"
MUTED = "#B6C7DA"
ACCENT = "#7DE9CA"
COLORS = ("#FF929D", "#FFB879", "#F9DA75", "#7DE9AD", "#6ADDEC", "#93ACFF", "#D6A0FF")
DEEP_COLORS = ("#B32E51", "#A74510", "#896000", "#087348", "#006D85", "#3652BB", "#8039B1")
# 名称、最小值、最大值、步长、默认值、显示单位。横向以客户区宽度为基准，纵向以高度为基准。
SLIDERS = {
    "width": ("轨道宽", 1.5, 12, .1, 8.9, "%"),
    "spacing": ("中心间距", 2, 15, .1, 8.9, "%"),
    "line": ("判定线位置", 18, 94, .5, 81.5, "%"),
    "height": ("下落高度", 10, 90, .5, 54, "%"),
    "speed": ("下落速度", .4, 3, .05, 1, "×"),
    "opacity": ("透明度", 0, 80, 1, 10, "%"),
    "offset": ("提示提前", -500, 500, 5, 0, " ms"),
}


def clamp(value, low, high):
    return min(high, max(low, value))


def defaults(count=7):
    layout = {key: spec[4] for key, spec in SLIDERS.items()}
    layout["lanes"] = [[0., 0.] for _ in range(count)]
    return layout


def load_layout(count=7):
    path = LAYOUT_PATH
    layout = defaults(count)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, (_, low, high, *_) in SLIDERS.items():
            value = data.get(key, layout[key])
            if not low <= float(value) <= high:
                raise ValueError
            layout[key] = float(value)
        lanes = data.get("lanes", layout["lanes"])
        if len(lanes) != count or any(len(pair) != 2 for pair in lanes):
            raise ValueError
        layout["lanes"] = [[float(x), float(y)] for x, y in lanes]
        if any(not -1 <= n <= 1 for pair in layout["lanes"] for n in pair):
            raise ValueError
        return layout
    except FileNotFoundError:
        return layout
    except (OSError, ValueError, TypeError, AttributeError, OverflowError):
        return defaults(count)


GRADE_COLORS = {"Perfect": "#FFE588", "Great": "#6FF4D9", "Good": "#94C9FF", "Miss": "#FF8FA0"}


class FallingOverlay(OverlayWindow):
    judged = True
    mapper = None

    def __init__(self, parent, keys, spans, clock, stop):
        self.spans = spans
        self.keys = keys
        self.judge = RhythmJudge(spans) if self.judged else None
        self.note_codes = tuple(map(ord, keys))
        self.colors = COLORS
        self.center = (len(self.keys) - 1) / 2
        # 按整段谱中的音符顺序定色，音块出入画面或复用画布对象时不变色。
        self.alternate = bytearray(len(spans))
        for i in range(1, len(spans)):
            if spans[i].degree == spans[i - 1].degree:
                self.alternate[i] = not self.alternate[i - 1]
        self.clock, self.stop = clock, stop
        self.caption = tr("手动演奏")
        self.layout = load_layout(len(self.keys))
        self.lead_in = max(1., self.lookahead + self.layout["offset"] / 1000)
        self.target = self.timer = self.bounds = None
        self.failure = None
        self.hidden = self.editing = self.paused = self.panel_bottom = False
        self.held_keys = set()
        self.drag = None
        self.pool = []
        self.lanes = []
        self.controls = []
        self.status = ""
        self.next_align = 0
        self.last_frame = None
        self.window = tk.Toplevel(parent, background=CLEAR, takefocus=False)
        try:
            self.window.overrideredirect(True)
            self.window.attributes("-transparentcolor", CLEAR, "-topmost", True)
            self.window.geometry("354x40+24+24")
            self.canvas = c = tk.Canvas(self.window, bg=CLEAR, highlightthickness=0, takefocus=False)
            c.pack(fill="both", expand=True)
            c.bind("<Button-1>", self.press)
            c.bind("<B1-Motion>", self.motion)
            c.bind("<ButtonRelease-1>", self.release)
            self.countdown(3)
            self.window.update_idletasks()
            self.configure_window()
        except Exception:
            self.window.destroy()
            raise

    @property
    def lookahead(self):
        return 2.0 / self.layout["speed"]

    def countdown(self, seconds):
        if self.target or self.status == seconds:
            return
        self.status = seconds
        self.canvas.delete("all")
        self.canvas.create_rectangle(0, 0, 354, 40, fill=PANEL, outline="")
        self.canvas.create_text(177, 20, text=f"Switch to the game in {seconds}s   ·   F8 Layout" if language.active=="en" else f"{seconds} 秒后切入下落谱   ·   请切到游戏   ·   F8 调整布局",
                                fill=TEXT, font=(FONT, 10))

    def align_to(self, target):
        self.target = target
        self.status = ""
        self.timer = self.window.after(0, self.tick)

    def sync_bounds(self):
        rect, point = wintypes.RECT(), wintypes.POINT()
        if not (self.api.GetClientRect(self.target, ctypes.byref(rect))
                and self.api.ClientToScreen(self.target, ctypes.byref(point))):
            raise ctypes.WinError(ctypes.get_last_error())
        width, height = rect.right, rect.bottom
        bounds = (point.x, point.y, width, height)
        if bounds == self.bounds or width <= 0 or height <= 0:
            return
        self.bounds = bounds
        self.w, self.h = width, height
        self.window.geometry(f"{width}x{height}")
        self.window.update_idletasks()
        if not self.position(point.x, point.y):
            raise ctypes.WinError(ctypes.get_last_error())
        self.rebuild()

    def ready(self):
        self.status = ""

    def hotkeys(self):
        if self.api.GetForegroundWindow() != self.target:
            return
        down = {vk for vk in (0x76, 0x77, 0x78) if self.api.GetAsyncKeyState(vk) & 0x8000}
        pressed = down - self.held_keys
        self.held_keys = down
        if 0x77 in pressed:
            self.edit("save" if self.editing else "open")
        if 0x76 in pressed and not self.editing:
            self.hidden = not self.hidden
            self.apply_alpha()
        if 0x78 in pressed and not self.editing:
            self.paused = not self.paused
            self.clock.pause_requested = self.paused

    def sample_keys(self):
        # Only sample the seven configured keys while the target is in front.
        if self.judge is None or self.clock.origin is None or not self.target:
            return
        if self.api.GetForegroundWindow() != self.target:
            self.judge.down = None
            return
        down = (self.mapper.lanes_down(self.note_codes) if self.mapper else
                {i for i, vk in enumerate(self.note_codes) if self.api.GetAsyncKeyState(vk) & 0x8000})
        t = self.clock.now() - self.clock.origin + self.layout["offset"] / 1000
        self.judge.update(t, down, paused=self.paused or self.editing or self.clock.pause_requested)

    def apply_alpha(self):
        alpha = 1 - self.layout["opacity"] / 100
        self.window.attributes("-alpha", 0. if self.hidden else alpha)
        self.set_passthrough(not self.editing)

    def tick(self):
        self.timer = None
        if self.stop.is_set():
            return
        try:
            now = time.perf_counter()
            if now >= self.next_align:
                self.sync_bounds()
                self.next_align = now + .25
            if self.bounds:
                self.hotkeys()
                if not self.hidden:
                    self.render()
            idle = self.hidden or self.paused or self.editing
            self.timer = self.window.after(32 if idle else 15, self.tick)
        except (OSError, tk.TclError) as error:
            self.failure = f"下落谱显示失败，演奏已停止。{error}"
            self.stop.set()

    def close(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        if self.window.winfo_exists():
            self.window.destroy()

    def rebuild(self):
        self.apply_alpha()
        # Allow even a short final note its late window, then show the score.
        self.clock.display_tail = 1.65 + max(0, -self.layout["offset"] / 1000)
        c = self.canvas
        c.delete("all")
        self.lanes.clear()
        self.pool.clear()
        self.visible = 0
        self.controls.clear()
        self.last_frame = None
        layout = self.layout
        self.half = half = max(6, layout["width"] * self.w / 200)
        self.cap = cap = clamp(self.h * .039, 23, 44)
        self.font_size = -int(clamp(min(cap * .50, half * .71), 10, 21))
        height = layout["height"] * self.h / 100
        for i, (dx, dy) in enumerate(layout["lanes"]):
            x = clamp(self.w * (.5 + (i - self.center) * layout["spacing"] / 100 + dx), half, self.w - half)
            y = clamp(self.h * (layout["line"] / 100 + dy), cap, self.h - cap - 5)
            top = max(0, y - height)
            left, right = x - half, x + half
            color = self.colors[i]
            if self.editing:
                c.create_rectangle(left, top, right, y, fill="#24354C", outline=color)
            else:
                for edge in (left, right):
                    c.create_line(edge, top, edge, y, fill="#59708A", dash=(3, 9))
            c.create_line(left, y, right, y, fill=INK, width=7, capstyle="round")
            c.create_line(left, y, right, y, fill=color, width=3, capstyle="round")
            key = c.create_rectangle(left, y + 4, right, y + cap + 3, fill=INK, outline=color)
            label = self.keys[i]
            if half >= 1.65 * abs(self.font_size):
                label += "  " + DEGREES[i]
            text = c.create_text(x, y + cap / 2 + 3, text=label, fill=color,
                                 font=(FONT, self.font_size, "bold"))
            self.lanes.append((x, y, top, key, text))

        self.highlight = None
        self.banner = c.create_rectangle(0, 0, 0, 0, fill=PANEL, outline="", tags="hud")
        self.hint = c.create_text(self.w / 2, 24, text="", fill=TEXT, font=(FONT, 10, "bold"), tags="hud")
        self.message = None
        if self.editing:
            self.panel()
        else:
            self.make_feedback()

    def make_feedback(self):
        c = self.canvas
        self.shown_hit = None
        self.burst = []
        for _ in range(6):
            self.burst.append(c.create_line(0, 0, 0, 0, width=3, capstyle="round", state="hidden", tags="hud"))
        self.pulse = c.create_line(0, 0, 0, 0, width=5, capstyle="round", state="hidden", tags="hud")
        # Layer dark outlines behind the type so it reads on both light and
        # dark game backgrounds without covering the lane with a solid panel.
        size = int(clamp(self.h * .028, 17, 28))
        stroke = max(1, round(size / 13))
        self.rise = round(size * .35)

        def title(tag, pixels, color):
            r = stroke
            for dx, dy in ((-r,0),(r,0),(0,-r),(0,r),(0,0)):
                item = c.create_text(dx, dy, fill=color if not (dx or dy) else INK,
                                     font=("Segoe UI", -pixels, "bold"), state="hidden",
                                     tags=("hud", "result", tag))
            return item
        self.grade = title("rating", size, TEXT)
        self.combo = title("streak", round(size * .77), TEXT)
        self.detail = title("timing", max(11, round(size * .55)), TEXT)

    def place_result(self, hit):
        c = self.canvas
        # The whole popup moves as one unit. Reserve its entire animation path.
        c.itemconfigure("result", state="normal")
        c.itemconfigure("rating", text=hit.grade)
        c.itemconfigure(self.grade, fill=GRADE_COLORS[hit.grade])
        c.itemconfigure("streak", text=f"×{self.judge.combo}")
        delta = hit.delta
        if delta is None:
            c.itemconfigure("timing", text="", state="hidden")
            c.itemconfigure("streak", state="hidden")
        else:
            timing = "ON TIME" if abs(delta) < 10 else (
                ("EARLY" if delta < 0 else "LATE") + f"  {abs(delta)} ms")
            c.itemconfigure("timing", text=timing)
            a, b, right, bottom = c.bbox("rating")
            left, top, _, end = c.bbox("streak")
            c.move("streak", right + 3 - left, round((b + bottom - top - end)/2))
            left, top, edge, _ = c.bbox("timing")
            c.move("timing", round((a + c.bbox("streak")[2] - left - edge)/2), bottom - top - 3)
        left, top, right, bottom = c.bbox("result")
        width = right - left
        height = bottom - top + self.rise
        x, y = self.result_position(hit.lane, width, height)
        c.move("result", x - left, y + self.rise - top)
        self.lift = 0

    def result_position(self, lane, width, height):
        x, line = self.lanes[lane][:2]
        below = line + self.cap + 8
        above = line - height - 7
        left = x - self.half - width - 6
        right = x + self.half + 6
        center = x - width / 2
        # Prefer just below this key. For low or staggered layouts avoid
        # neighboring key labels first, then the incoming note paths.
        def position(a, b):
            return (round(clamp(a, 3, self.w-width-3)), round(clamp(b, 3, self.h-height-3)))

        def cost(point):
            a, b = point
            keys = tracks = 0
            for i, (cx, cy, top, *_) in enumerate(self.lanes):
                overlap = min(a+width, cx+self.half) - max(a, cx-self.half)
                if overlap > 0:
                    keys += overlap * max(0, min(b+height, cy+self.cap+4) - max(b, cy-2))
                    area = overlap * max(0, min(b+height, cy-2) - max(b, top))
                    # Keep repeat notes readable when there is no space below.
                    tracks += area * (2 if i == lane else 1)
            distance = abs(a-center) + abs(b-below)
            return keys, tracks + height * .2 * distance

        preferred = position(center, below)
        if preferred[1] >= below - 1 and all(
                cy + self.cap + 4 <= preferred[1] for _, cy, *_ in self.lanes):
            return preferred
        return min((position(a,b) for a in (center, left, right)
                    for b in (below, line-height/2, above)), key=cost)

    def feedback(self, t):
        hit = self.judge.last
        if hit is None:
            return
        c = self.canvas
        age = max(0, t - hit.when)
        if self.shown_hit is not hit:
            self.shown_hit = hit
            self.burst_active = True
            color = GRADE_COLORS[hit.grade]
            self.place_result(hit)
            self.result_visible = True
            c.itemconfigure(self.pulse, state="normal", fill=color)
            for item in self.burst:
                c.itemconfigure(item, state="hidden" if hit.grade=="Miss" else "normal", fill=color)
        if self.result_visible and self.lift < self.rise:
            lift = round(self.rise * (1 - max(0., 1 - age/.16)**3))
            if lift != self.lift:
                c.move("result", 0, self.lift - lift)
                self.lift = lift
        if age > .65 and self.result_visible:
            c.itemconfigure("result", state="hidden")
            self.result_visible = False
        if not self.burst_active:
            return
        if age >= .23:
            for item in [self.pulse, *self.burst]:
                c.itemconfigure(item, state="hidden")
            self.burst_active = False
            return
        x, y = self.lanes[hit.lane][:2]
        p = age/.23
        radius = self.half * (1.2 - .65*p)
        c.coords(self.pulse, x-radius, y, x+radius, y)
        if hit.grade != "Miss":
            size = min(55, max(22, self.half))
            inner = size * (.2 + .9*p)
            outer = inner + size * .32 * (1-p)
            for item, dx, dy in zip(self.burst, (-1,-.7,-.28,.28,.7,1), (.3,.76,1,1,.76,.3)):
                c.coords(item, x+dx*inner, y-dy*inner, x+dx*outer, y-dy*outer)

    def show_hint(self, value):
        if value == self.message:
            return
        self.message = value
        self.canvas.itemconfigure(self.hint, text=value)
        left, top, right, bottom = self.canvas.bbox(self.hint)
        self.canvas.coords(self.banner, left - 15, top - 7, right + 15, bottom + 7)

    def render(self):
        now = self.clock.now()
        if self.clock.origin is None:
            elapsed = -self.lead_in
        else:
            elapsed = now - self.clock.origin
        visual_time = elapsed + self.layout["offset"] / 1000
        state = (visual_time, self.paused, self.status, self.judge.index)
        if state == self.last_frame:
            return
        self.last_frame = state
        if not self.editing:
            if self.paused:
                label = "已暂停   ·   F9 继续"
            elif self.status and isinstance(self.status, str):
                label = self.status
            elif elapsed < 0:
                label = f"准备   {math.ceil(-elapsed)}"
            else:
                label = self.caption
            if not self.paused and visual_time >= self.spans[-1].end and self.judge.index == len(self.spans):
                self.show_hint(self.judge.summary())
            elif language.active=="en":
                label="Paused" if self.paused else f"Ready {math.ceil(-elapsed)}" if elapsed<0 else self.caption
                self.show_hint(label+"   F7 Show / hide   F8 Layout   F9 Pause / resume")
            else:
                self.show_hint(label + "     F7 显隐   F8 布局" + ("" if self.paused else "   F9 暂停"))

        elapsed = visual_time
        start = bisect_right(self.spans, elapsed, key=lambda n: n.end)
        stop = bisect_right(self.spans, elapsed + self.lookahead, key=lambda n: n.start)
        used, highlight = 0, None
        for i in range(start, stop):
            note = self.spans[i]
            lane = note.degree - 1
            x, line, ceiling, _, _ = self.lanes[lane]
            velocity = (line - ceiling) / self.lookahead
            head = min(line, line - (note.start - elapsed) * velocity)
            if head <= ceiling:
                continue
            # 头部抵线时按下，尾端抵线时松开；长条经过判定线后逐渐缩短。
            tail = max(ceiling, min(head - 4, line - (note.end - elapsed) * velocity + 3))
            active = note.start <= elapsed
            if active:
                highlight = (lane, self.alternate[i])
            self.note_item(used, x, head, tail, lane, active, self.alternate[i])
            used += 1
        for index in range(used, self.visible):
            for item in self.pool[index][:-1]:
                self.canvas.itemconfigure(item, state="hidden")
        self.visible = used
        if highlight != self.highlight:
            if self.highlight is not None:
                lane, _ = self.highlight
                _, _, _, key, text = self.lanes[lane]
                self.canvas.itemconfigure(key, fill=INK)
                self.canvas.itemconfigure(text, fill=self.colors[lane])
            if highlight is not None:
                lane, dark = highlight
                _, _, _, key, text = self.lanes[lane]
                self.canvas.itemconfigure(key, fill=DEEP_COLORS[lane] if dark else self.colors[lane])
                self.canvas.itemconfigure(text, fill=TEXT if dark else INK)
            self.highlight = highlight
        if not self.editing:
            self.feedback(elapsed)

    def note_item(self, slot, x, head, tail, lane, active, dark):
        c = self.canvas
        if slot == len(self.pool):
            body = c.create_polygon(0, 0, 0, 0, 0, 0, smooth=True, splinesteps=3, outline=INK, width=2)
            label = c.create_text(0, 0, font=(FONT, self.font_size, "bold"), fill=INK)
            attack = c.create_line(0, 0, 0, 0, width=2, capstyle="round")
            self.pool.append([body, label, attack, None])
            c.tag_raise("hud")
        body, label, attack, previous = self.pool[slot]
        half = self.half * .83
        left, right = x - half, x + half
        r = min(8, half, (head - tail) / 2)
        c.coords(body, left + r, tail, right - r, tail, right, tail, right, tail + r,
                 right, head - r, right, head, right - r, head, left + r, head,
                 left, head, left, head - r, left, tail + r, left, tail)
        # 下沿短横标出起音，给显示不下键名的短音也保留重按提示。
        mark_y = head - min(3, (head - tail) / 2)
        c.coords(attack, x - half * .55, mark_y, x + half * .55, mark_y)
        show_key = head - tail > abs(self.font_size) + 9 and half >= 7
        if show_key:
            c.coords(label, x, head - min((head - tail + 4) / 2, abs(self.font_size) + 3))
        style = (lane, active, show_key, dark)
        if previous != style or slot >= self.visible:
            ink = TEXT if dark else INK
            c.itemconfigure(body, state="normal", fill=DEEP_COLORS[lane] if dark else self.colors[lane],
                            outline=TEXT if active else INK)
            c.itemconfigure(label, text=self.keys[lane], fill=ink, state="normal" if show_key else "hidden")
            c.itemconfigure(attack, fill=ink, state="normal")
            self.pool[slot][-1] = style

    def edit(self, action):
        if action == "open":
            self.hidden = False
            self.editing = True
            self.clock.pause_requested = True
            self.saved_layout = {**self.layout, "lanes": self.layout["lanes"].copy()}
        elif action == "reset":
            self.layout = defaults(len(self.keys))
        elif action == "move":
            self.panel_bottom = not self.panel_bottom
        else:
            if action == "save":
                try:
                    path = LAYOUT_PATH
                    write_library_json(path, self.layout)
                except OSError:
                    self.status = "保存失败，请检查目录权限，或取消修改"
                    self.rebuild()
                    return
            else:
                self.layout = self.saved_layout
            self.editing = False
            self.clock.pause_requested = self.paused
        self.status = ""
        self.drag = None
        self.rebuild()

    def panel(self):
        c = self.canvas
        width = min(860, self.w - 16)
        left = (self.w - width) / 2
        top = self.h - 177 if self.panel_bottom else 10
        self.panel_box = (left, top, left + width, top + 167)

        def box(bounds, fill):
            c.create_rectangle(*bounds, fill=fill, outline="", tags="hud")

        def label(x, y, text, fill=TEXT, anchor="w", size=13):
            c.create_text(x, y, text=tr(text), fill=fill, anchor=anchor, font=(FONT, -size, "bold"), tags="hud")

        def button(x, y, w, name, action):
            bounds = (x, y, x + w, y + 28)
            box(bounds, ACCENT if action == "save" else "#2C405A")
            label(x + w / 2, y + 14, name, INK if action == "save" else TEXT, "center")
            self.controls.append((bounds, action))

        box(self.panel_box, PANEL)
        label(left + 16, top + 22, "轨道布局   /   已暂停", ACCENT, size=15)
        right = left + width - 12
        button(right - 326, top + 8, 78, "上移面板" if self.panel_bottom else "下移面板", "move")
        button(right - 242, top + 8, 78, "恢复默认", "reset")
        button(right - 158, top + 8, 58, "取消", "cancel")
        button(right - 94, top + 8, 94, "保存  F8", "save")
        col = (width - 12) / 4
        for i, (name, (title, low, high, _, _, unit)) in enumerate(SLIDERS.items()):
            x = left + 16 + (i % 4) * col
            y = top + 57 + (i // 4) * 48
            end = x + col - 22
            value = self.layout[name]
            label(x, y, title, MUTED)
            label(end, y, f"{value:g}{unit}", anchor="e")
            y += 18
            thumb = x + (end - x) * (value - low) / (high - low)
            box((x, y - 2, end, y + 2), "#38506B")
            box((x, y - 2, thumb, y + 2), ACCENT)
            c.create_oval(thumb - 5, y - 5, thumb + 5, y + 5, fill=TEXT, outline="", tags="hud")
            self.controls.append(((x, y - 10, end, y + 10), name))
        label(left + 16, top + 149, self.status or "拖动各条音轨对齐按键   ·   提示提前只影响按谱显示   ·   F8 保存并退出",
              MUTED, size=12)

    def press(self, event):
        if not self.editing:
            return
        x, y = event.x, event.y
        for bounds, action in self.controls:
            a, b, d, e = bounds
            if a - 3 <= x <= d + 3 and b <= y <= e:
                if action in SLIDERS:
                    self.drag = (action, a, d)
                    self.motion(event)
                else:
                    self.edit(action)
                return
        left, top, right, bottom = self.panel_box
        if left <= x <= right and top <= y <= bottom:
            return
        for i, (cx, cy, ceiling, _, _) in reversed(list(enumerate(self.lanes))):
            if abs(cx - x) <= self.half and ceiling <= y <= cy + self.cap + 3:
                self.drag = (i, cx - x, cy - y)
                return

    def motion(self, event):
        if not self.editing or self.drag is None:
            return
        item, a, b = self.drag
        if isinstance(item, int):
            x = clamp(event.x + a, self.half, self.w - self.half)
            y = clamp(event.y + b, self.cap, self.h - self.cap - 5)
            self.layout["lanes"][item] = [
                x / self.w - .5 - (item - self.center) * self.layout["spacing"] / 100,
                y / self.h - self.layout["line"] / 100,
            ]
        else:
            _, low, high, step, _, _ = SLIDERS[item]
            value = low + clamp((event.x - a) / (b - a), 0, 1) * (high - low)
            self.layout[item] = round(round(value / step) * step, 3)
        self.rebuild()
        self.render()

    def release(self, _event):
        self.drag = None
