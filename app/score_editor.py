"""七键琴谱编辑状态及 TXT 导出。"""

import math
import re
import tempfile
from bisect import bisect_left
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from library import move_with_unique_name, read_song_details, set_song_details
from score import DEFAULT_KEYS, Note, Score, ScoreError, edit_score, load_text, make_timeline


EPSILON = 1e-7
MAX_HISTORY = 100


def rhythm(score):
    tempo = score.bpm or 120
    match = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", score.meter)
    count, denominator = map(int, match.groups()) if match else (4, 4)
    beat = 240 / tempo / denominator
    return beat, beat * count


class ScoreDraft:
    def __init__(self, score):
        spans, _ = make_timeline(score, DEFAULT_KEYS, 1, separate_repeats=False)
        notes = tuple(Note(item.start, item.end, item.degree, item.source) for item in spans)
        self.score = replace(score, notes=notes, bpm=score.bpm or 120,
                             meter=score.meter or "4/4", tempo=score.tempo if score.bpm else "120 BPM")
        self.original = self.score
        self.undo_stack = []
        self.redo_stack = []

    @property
    def dirty(self):
        return self.score != self.original

    def commit(self, changed):
        if changed == self.score:
            return False
        self.undo_stack.append(self.score)
        if len(self.undo_stack) > MAX_HISTORY:
            del self.undo_stack[0]
        self.redo_stack.clear()
        self.score = changed
        return True

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.score)
            self.score = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.score)
            self.score = self.redo_stack.pop()

    def metadata(self, values):
        self.commit(edit_score(self.score, values))

    def collides(self, note, skip=None):
        return any(index != skip and item.start < note.end - EPSILON and item.end > note.start + EPSILON
                   for index, item in enumerate(self.score.notes))

    def placement_delay(self, note, index, *, shift_after=False):
        if not 1 <= note.degree <= 7 or not (0 <= note.start < note.end < math.inf):
            raise ScoreError("音符时值或位置无效。")
        notes = self.score.notes
        if shift_after and index is not None and index + 1 < len(notes):
            original = notes[index]
            delay = note.end - original.end
            if note.start >= original.start and delay > EPSILON:
                return delay
        if self.collides(note, index):
            raise ScoreError("这里已有音符，请留出足够的空位。")
        return 0.0

    def put(self, note, index=None, *, shift_after=False):
        delay = self.placement_delay(note, index, shift_after=shift_after)
        if delay:
            notes = self.score.notes
            duration = self.score.duration + delay
            following = tuple(replace(item, start=item.start + delay, end=item.end + delay)
                              for item in notes[index + 1:])
            if not math.isfinite(duration) or any(item.end <= item.start for item in following):
                raise ScoreError("移动距离过大，无法保留后续音符的时值。")
            self.commit(replace(self.score, notes=(*notes[:index], note, *following), duration=duration))
            return index
        notes = list(self.score.notes)
        if index is None:
            notes.append(note)
        else:
            notes[index] = note
        notes.sort(key=lambda item: item.start)
        self.commit(replace(self.score, notes=tuple(notes), duration=max(self.score.duration, note.end)))
        return notes.index(note)

    def delete(self, index):
        notes = self.score.notes
        self.commit(replace(self.score, notes=notes[:index] + notes[index + 1:]))

    def extend(self):
        end = self.score.duration
        bars = tuple(measure_starts(self.score, 0, end))
        label = bars[-1][1] + 1 if bars else 1
        new_end = end + rhythm(self.score)[1]
        self.commit(replace(self.score, duration=new_end, bars=(*bars, (end, label)), bar_end=new_end))

    def trim(self):
        if self.score.notes:
            end = self.score.notes[-1].end
            self.commit(replace(self.score, duration=end, bars=tuple(bar for bar in self.score.bars if bar[0] < end),
                                bar_end=min(self.score.bar_end, end) if self.score.bar_end is not None else None))


def new_score():
    return Score("新曲谱", (), 2.0, "1=C", "4/4", "120 BPM", bpm=120)


def measure_starts(score, left, right):
    """读取原有小节位置，并按当前拍号向后延伸。"""
    existing = score.bars
    index = bisect_left(existing, left - EPSILON, key=lambda item: item[0])
    while index < len(existing) and existing[index][0] < right - EPSILON:
        yield existing[index]
        index += 1
    step = rhythm(score)[1]
    if existing:
        last, label = existing[-1]
        origin = score.bar_end if score.bar_end is not None else last + step
        label += 1
    else:
        origin, label = 0, 1
    if step <= 0 or right - origin > step * 100_000 and right - left > step * 100_000:
        raise ScoreError("拍号或 BPM 会产生过密的小节线。")
    skip = max(0, math.ceil((left - origin - EPSILON) / step))
    start = origin + skip * step
    while start < right - EPSILON:
        yield start, label + skip
        skip += 1
        start = origin + skip * step


def retained_annotations(original):
    for line in original.splitlines():
        stripped = line.strip()
        if stripped.startswith(("#", "//")):
            yield line
            continue
        if stripped.startswith("@") and not re.match(r"@(title|bpm|key|meter)\s", stripped, re.IGNORECASE):
            yield line
            continue
        marker = re.search(r"\s+(#|//)" if re.match(r"@(title|key)\s", stripped, re.IGNORECASE)
                           else r"#|//", stripped)
        if marker:
            yield stripped[marker.start():].lstrip()


def serialize_score(score, original=""):
    if score.duration <= 0 or not score.bpm:
        raise ScoreError("曲谱需要有效的 BPM 和时长。")
    if re.search(r"\s+(#|//)", score.title):
        raise ScoreError("TXT 曲名不能包含带前置空格的注释符号（# 或 //）。")
    bpm = format(Decimal(str(score.bpm)), "f")
    lines = [f"@title {score.title}", f"@bpm {bpm}", f"@meter {score.meter}"]
    if score.key:
        lines.append(f"@key {score.key}")
    lines.extend(("", *retained_annotations(original), ""))
    units = Decimal(bpm) / 30

    def ticks(seconds):
        return round(Decimal(str(seconds)) * units * 10**12)

    end = ticks(score.duration)
    boundaries = [(ticks(start), label) for start, label in measure_starts(score, 0, score.duration)]
    boundaries = [(start, label) for start, label in boundaries if start < end]
    if not boundaries or boundaries[0][0] != 0:
        boundaries.insert(0, (0, 1))
    boundaries.append((end, 0))
    bars = [[] for _ in boundaries[:-1]]
    position = 0
    index = 0

    def write_until(destination, pitch):
        nonlocal position, index
        while position < destination:
            boundary = boundaries[index + 1][0]
            stop = min(destination, boundary)
            if stop > position:
                length = format(Decimal(stop - position).scaleb(-12), "f").rstrip("0").rstrip(".")
                bars[index].append(f"{pitch}:{length}")
                if pitch != "0":
                    pitch = "-"
            position = stop
            if position == boundary:
                index += 1

    for note in score.notes:
        start = max(position, ticks(note.start))
        finish = ticks(note.end)
        if finish <= start:
            raise ScoreError("谱中有无法保存的过短音符。")
        write_until(start, "0")
        write_until(finish, str(note.degree))
    write_until(end, "0")
    for (_, label), bar in zip(boundaries[:-1], bars, strict=True):
        if bar:
            lines.append(f"[{label}] " + " ".join(bar))
    return "\n".join(lines) + "\n"


def save_edited_score(score, folder, *, target=None, original=None):
    if target is not None:
        if target.parent != folder or target.suffix.lower() != ".txt" or target.is_symlink():
            raise ScoreError("只能覆盖曲库内的 TXT 曲谱。")
        if target.read_bytes() != original:
            raise ScoreError("原曲谱已经在其他地方修改，请另存为新曲。")
    content = serialize_score(score, original.decode("utf-8-sig") if original else "")
    with tempfile.TemporaryDirectory(prefix=".score-edit-", dir=folder) as temp:
        staged = Path(temp) / "score.txt"
        staged.write_text(content, encoding="utf-8", newline="\n")
        verified = load_text(staged)
        if (len(verified.notes) != len(score.notes)
                or not math.isclose(verified.duration, score.duration, abs_tol=EPSILON)):
            raise ScoreError("保存校验失败，请检查曲谱时值。")
        if target is None:
            name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", score.title).strip(" .")[:100] or "新曲谱"
            if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]", name.split(".")[0], re.IGNORECASE):
                name = "_" + name
            return move_with_unique_name(staged, folder, Path(name + ".txt"))

        fields = read_song_details(folder).get(target.name)
        if fields:
            set_song_details(target, folder, {})
        try:
            staged.replace(target)
        except OSError:
            if fields:
                set_song_details(target, folder, fields)
            raise
        return target
