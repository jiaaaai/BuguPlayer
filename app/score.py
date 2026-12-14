"""数字简谱、旧 JSON 和七键演奏时间轴。时间统一用秒。"""

import json
import math
import re
from bisect import bisect_right
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path


class ScoreError(ValueError):
    pass


DEGREES = ("do", "re", "mi", "fa", "sol", "la", "ti")
MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
TONICS = ("C", "C♯/D♭", "D", "D♯/E♭", "E", "F", "F♯/G♭", "G", "G♯/A♭", "A", "A♯/B♭", "B")
DEFAULT_KEYS = tuple("ASDFJKL")
KEY_OPTIONS = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


@dataclass(frozen=True)
class Note:
    start: float
    end: float
    degree: int
    source: str


@dataclass(frozen=True)
class Score:
    title: str
    notes: tuple[Note, ...]
    duration: float
    key: str = ""
    meter: str = ""
    tempo: str = ""
    approximated: int = 0
    bpm: float | None = None
    bars: tuple[tuple[float, int], ...] = ()
    bar_end: float | None = None


def edit_score(score, fields):
    bpm = fields.get("bpm")
    if bpm is not None and bpm != score.bpm:
        if score.bpm is None:
            raise ScoreError("这份曲谱使用固定时间码，无法按 BPM 换算。")
        factor = score.bpm / bpm
        duration = score.duration * factor
        if not math.isfinite(duration) or (score.duration and duration <= 0):
            raise ScoreError("这个 BPM 会使换算后的曲谱时长无效。")
        notes = tuple(replace(note, start=note.start * factor, end=note.end * factor)
                      for note in score.notes)
        if any(note.start >= note.end for note in notes):
            raise ScoreError("这个 BPM 会使部分音符短到无法播放。")
        suffix = score.tempo.partition("，")[2]
        tempo = f"{bpm:g} BPM" + (f"，{suffix}" if suffix else "")
        bars = tuple((start * factor, label) for start, label in score.bars)
        bar_end = score.bar_end * factor if score.bar_end is not None else None
        score = replace(score, notes=notes, duration=duration, tempo=tempo, bpm=bpm, bars=bars, bar_end=bar_end)
    meter = fields.get("meter", score.meter)
    return replace(score, title=fields.get("title", score.title), meter=meter,
                   bars=score.bars if meter == score.meter else (),
                   bar_end=score.bar_end if meter == score.meter else None)


@dataclass(frozen=True)
class KeySpan:
    start: float
    end: float
    degree: int
    key: str
    source: str
    level: float = 1.0


def validate_keys(values):
    if len(values) != 7 or any(value not in KEY_OPTIONS for value in values):
        raise ValueError("请为七个音各选一个 A–Z 或 0–9 键。")
    if len(set(values)) != 7:
        raise ValueError("七个音的键位不能重复。")
    return tuple(values)


def make_timeline(score, keys, speed, *, separate_repeats=True):
    """截断重叠音，同键相接时留最多 35 毫秒供游戏识别重按。"""
    spans = []
    for index, note in enumerate(score.notes):
        start, end = note.start / speed, note.end / speed
        if index + 1 < len(score.notes):
            following = score.notes[index + 1]
            boundary = following.start / speed
            end = min(end, boundary)
            if separate_repeats and note.degree == following.degree:
                gap = min(0.035, (end - start) / 4)
                end = min(end, boundary - gap)
        if end > start:
            spans.append(KeySpan(start, end, note.degree, keys[note.degree - 1], note.source))
    return tuple(spans), score.duration / speed


def timeline_position(timeline, elapsed):
    upcoming = bisect_right(timeline, elapsed, key=lambda span: span.start)
    if upcoming and elapsed < timeline[upcoming - 1].end:
        return upcoming - 1, upcoming
    return None, upcoming


def timeline_from(timeline, offset):
    """Return the first original index and spans timed relative to the start marker."""
    active, upcoming = timeline_position(timeline, offset)
    first = active if active is not None else upcoming
    if offset == 0:
        return first, timeline
    return first, tuple(replace(span, start=max(0, span.start - offset), end=span.end - offset)
                        for span in timeline[first:])


def number(value, location, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        raise ScoreError(f"{location}必须是数字。")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ScoreError(f"{location}必须是数字。") from None
    if not math.isfinite(result) or result < 0 or (result == 0 and not allow_zero):
        raise ScoreError(f"{location}必须是{'有限非负数' if allow_zero else '有限正数'}。")
    return result


def load_text(path: Path):
    metadata = {}
    bars = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        raw = raw.strip()
        # 允许文本谱头包含升号，例如 @key 1=F#。
        comments = r"\s+(?:#|//)" if re.match(r"^@(title|key)\b", raw, re.IGNORECASE) else r"#|//"
        line = re.split(comments, raw, maxsplit=1)[0].strip()
        if not line:
            continue
        if line.startswith("@"):
            match = re.fullmatch(r"@(\w+)\s+(.+)", line)
            if not match:
                raise ScoreError(f"第 {line_no} 行的谱头缺少字段名或值：{line}")
            field, value = match.groups()
            metadata[field.lower()] = (value, line_no)
            continue
        match = re.fullmatch(r"\[(\d+)\]\s*(.+)", line)
        if not match:
            raise ScoreError(f"第 {line_no} 行应以 [小节号] 开头，后面写音符。")
        bars.append((line_no, *match.groups()))

    if "bpm" not in metadata:
        raise ScoreError("谱头缺少 @bpm。请填写每分钟的四分音符数。")
    if not bars:
        raise ScoreError("没有找到小节。")
    bpm_text, bpm_line = metadata["bpm"]
    bpm = number(bpm_text, f"第 {bpm_line} 行 @bpm ")
    meter, meter_line = metadata.get("meter", ("", 0))
    if meter and not re.fullmatch(r"[1-9]\d*/[1-9]\d*", meter):
        raise ScoreError(f"第 {meter_line} 行 @meter 格式错误，应为正整数/正整数。")

    eighth = 30 / Decimal(str(bpm))
    cursor = Decimal(0)
    notes = []
    bar_positions = []
    can_tie = False
    for line_no, bar_no, body in bars:
        bar_positions.append((float(cursor * eighth), int(bar_no)))
        for token in body.split():
            location = f"第 {line_no} 行，小节 {bar_no}，{token!r}："
            match = re.fullmatch(r"([1-7][+-]?|0|-)\:(\d+(?:\.\d*)?|\.\d+)", token)
            if not match:
                raise ScoreError(f"{location}应为音级 1–7（可带八度 + 或 -）、0 或 -，再加冒号和时值。")
            pitch, length = match.groups()
            number(length, location + "时值")
            start = number(cursor * eighth, location + "起音时间", allow_zero=True)
            cursor += Decimal(length)
            end = number(cursor * eighth, location + "结束时间")
            if end <= start:
                raise ScoreError(f"{location}时值过短，无法放入时间轴。")
            if pitch == "-":
                if not can_tie:
                    raise ScoreError(f"{location}延音必须紧邻一个音或它的延音。")
                notes[-1] = replace(notes[-1], end=end)
            elif pitch == "0":
                can_tie = False
            else:
                notes.append(Note(start, end, int(pitch[0]), f"小节 {bar_no} · {token}"))
                can_tie = True

    duration = float(cursor * eighth)
    return Score(metadata.get("title", (path.stem, 0))[0], tuple(notes), duration,
                 metadata.get("key", ("", 0))[0], meter, f"{bpm:g} BPM", bpm=bpm,
                 bars=tuple(bar_positions), bar_end=duration)


def load_json(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise ScoreError(f"JSON 第 {error.lineno} 行第 {error.colno} 列格式错误：{error.msg}") from error
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ScoreError("JSON 顶层需要包含 events 数组。")
    eighth = number(data.get("eighth_sec"), "JSON 的 eighth_sec ")
    duration = number(data.get("total_sec", 0), "JSON 的 total_sec ", allow_zero=True)
    notes_by_start = {}
    for index, event in enumerate(data["events"]):
        where = f"events[{index}] 的 "
        if not isinstance(event, dict):
            raise ScoreError(f"events[{index}] 必须是对象。")
        start = number(event.get("t"), where + "t ", allow_zero=True)
        end = number(start + number(event.get("dur"), where + "dur ") * eighth, where + "结束时间")
        degree = event.get("deg")
        if type(degree) is not int or not 1 <= degree <= 7:
            raise ScoreError(f"{where}deg 必须是 1–7 的整数。")
        if end <= start:
            raise ScoreError(f"{where}dur 过短，无法放入时间轴。")
        octave = event.get("oct", 0)
        pitch = degree + 7 * (octave if type(octave) is int else 0)
        if start not in notes_by_start or pitch > notes_by_start[start][0]:
            notes_by_start[start] = (pitch, Note(start, end, degree, f"事件 {index + 1}"))
        duration = max(duration, end)
    bpm = number(data.get("bpm", 30 / eighth), "JSON 的 bpm ")
    return Score(str(data.get("title") or path.stem),
                 tuple(notes_by_start[start][1] for start in sorted(notes_by_start)), duration,
                 str(data.get("key") or ""), str(data.get("meter") or ""), f"{bpm:g} BPM", bpm=bpm)
