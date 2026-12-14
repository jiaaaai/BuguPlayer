"""读取标准 MIDI 文件（SMF 0、1、2）并提取单音旋律。"""

from bisect import bisect_right
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from score import MAJOR_SCALE, TONICS, Note, Score, ScoreError


@dataclass(frozen=True)
class MidiNote:
    start: int
    end: int
    pitch: int


@dataclass
class Track:
    name: str = ""
    instrument: str = ""
    instruments: dict = field(default_factory=dict)
    programs: dict = field(default_factory=dict)
    end: int = 0
    notes: dict = field(default_factory=lambda: defaultdict(list))
    tempo: list = field(default_factory=list)
    keys: list = field(default_factory=list)
    meters: list = field(default_factory=list)


class Reader:
    def __init__(self, data, location, offset=0):
        self.data = data
        self.location = location
        self.offset = offset
        self.pos = 0

    def fail(self, reason):
        raise ScoreError(f"{self.location}，字节偏移 0x{self.offset + self.pos:X}：{reason}")

    def take(self, count):
        end = self.pos + count
        if end > len(self.data):
            self.fail("数据提前结束。")
        result = self.data[self.pos:end]
        self.pos = end
        return result

    def byte(self):
        if self.pos == len(self.data):
            self.fail("数据提前结束。")
        result = self.data[self.pos]
        self.pos += 1
        return result

    def integer(self, count):
        return int.from_bytes(self.take(count), "big")

    def variable(self):
        value = 0
        for _ in range(4):
            byte = self.byte()
            value = (value << 7) | (byte & 0x7F)
            if byte < 128:
                return value
        self.fail("可变长数字超过 4 字节。")


def midi_text(payload):
    for encoding in ("utf-8", "gb18030", "cp1252"):
        try:
            return payload.decode(encoding).replace("\x00", "").strip()
        except UnicodeDecodeError:
            continue
    return payload.decode("latin-1").replace("\x00", "").strip()


class TrackNotes:
    def __init__(self, track):
        self.track = track
        self.held = defaultdict(deque)
        self.sustained = defaultdict(list)
        self.pedal = set()

    def finish(self, channel, pitch, start, tick):
        if tick > start:
            self.track.notes[channel].append(MidiNote(start, tick, pitch))

    def note_off(self, channel, pitch, tick):
        key = (channel, pitch)
        if key not in self.held:
            return
        start = self.held[key].popleft()
        if not self.held[key]:
            del self.held[key]
        if channel in self.pedal:
            self.sustained[channel].append((pitch, start))
        else:
            self.finish(channel, pitch, start, tick)

    def pedal_up(self, channel, tick):
        self.pedal.discard(channel)
        for pitch, start in self.sustained.pop(channel, ()):
            self.finish(channel, pitch, start, tick)

    def close_channel(self, channel, tick, *, immediate=False):
        if immediate:
            for pitch, start in self.sustained.pop(channel, ()):
                self.finish(channel, pitch, start, tick)
        for key in [key for key in self.held if key[0] == channel]:
            if immediate:
                for start in self.held.pop(key):
                    self.finish(channel, key[1], start, tick)
            else:
                while key in self.held:
                    self.note_off(*key, tick)

    def message(self, status, data, tick):
        kind, channel = status >> 4, status & 15
        if kind == 9 and data[1]:
            self.held[channel, data[0]].append(tick)
        elif kind in (8, 9):
            self.note_off(channel, data[0], tick)
        elif kind == 11:
            control, value = data
            if control == 64 and value >= 64:
                self.pedal.add(channel)
            elif control in (64, 121):
                self.pedal_up(channel, tick)
            elif control == 120 or 123 <= control <= 127:
                self.close_channel(channel, tick, immediate=control == 120)


def read_track(reader):
    track = Track()
    notes = TrackNotes(track)
    tick = running = 0
    prefix = None
    while reader.pos < len(reader.data):
        tick += reader.variable()
        status = reader.byte()
        if status < 128:
            if not running:
                reader.fail("省略了 MIDI 状态字节，但前面没有可沿用的通道消息。")
            reader.pos -= 1
            status = running
        if status < 0xF0:
            running = status
            prefix = None
            data = reader.take(1 if status >> 4 in (12, 13) else 2)
            if any(byte >= 128 for byte in data):
                reader.fail("通道消息的数据字节超出 0–127。")
            if status >> 4 == 12:
                track.programs.setdefault(status & 15, data[0] + 1)
            notes.message(status, data, tick)
            continue

        running = 0
        if status in (0xF0, 0xF7):
            reader.take(reader.variable())
            continue
        if status != 0xFF:
            reader.fail(f"不支持的 MIDI 状态 0x{status:02X}。")
        kind = reader.byte()
        payload = reader.take(reader.variable())
        if kind == 0x2F:
            if payload:
                reader.fail("轨道结束事件的长度应为 0。")
            break
        if kind == 3 and not track.name:
            track.name = midi_text(payload)
        elif kind == 4:
            name = midi_text(payload)
            if name and prefix is not None:
                track.instruments.setdefault(prefix, name)
            elif name and not track.instrument:
                track.instrument = name
        elif kind == 0x20 and len(payload) == 1 and payload[0] < 16:
            prefix = payload[0]
        elif kind == 0x51:
            tempo = int.from_bytes(payload, "big")
            if len(payload) != 3 or not tempo:
                reader.fail("速度事件需要 3 字节的非零四分音符时长。")
            track.tempo.append((tick, tempo))
        elif kind == 0x59 and len(payload) == 2:
            fifths = int.from_bytes(payload[:1], "big", signed=True)
            tonic = fifths * 7 % 12 if -7 <= fifths <= 7 and payload[1] in (0,1) else None
            track.keys.append((tick, tonic))
        elif kind == 0x58 and len(payload) >= 2 and payload[0] and payload[1] < 16:
            track.meters.append((tick, f"{payload[0]}/{2 ** payload[1]}"))

    track.end = tick
    for channel in range(16):
        notes.close_channel(channel, tick, immediate=True)
    return track


class TempoMap:
    def __init__(self, division, changes):
        self.ticks = [0]
        self.seconds = [0.0]
        if division & 0x8000:
            frames = 256 - (division >> 8)
            if frames == 29:
                frames = 30000 / 1001
            self.rates = [1 / (frames * (division & 255))]
            self.label = "SMPTE 计时"
            self.bpm = None
            return

        tempos = {0: 500_000}
        tempos.update(changes)
        self.rates = [tempos[0] / (1_000_000 * division)]
        for tick, tempo in sorted(tempos.items())[1:]:
            rate = tempo / (1_000_000 * division)
            if rate != self.rates[-1]:
                self.seconds.append(self.at(tick))
                self.ticks.append(tick)
                self.rates.append(rate)
        self.bpm = 60_000_000 / tempos[0]
        self.label = f"{self.bpm:g} BPM"
        if len(self.rates) > 1:
            self.label += f"，变速 {len(self.rates) - 1} 次"

    def at(self, tick):
        index = bisect_right(self.ticks, tick) - 1
        return self.seconds[index] + (tick - self.ticks[index]) * self.rates[index]


@dataclass
class MidiFile:
    title: str
    format: int
    division: int
    tracks: list[Track]

    def choices(self, include_drums):
        choices = []
        for index, track in enumerate(self.tracks):
            for channel, notes in sorted(track.notes.items()):
                if channel == 9 and not include_drums:
                    continue
                instrument = track.instruments.get(channel, track.instrument)
                if not instrument and channel in track.programs:
                    instrument = f"音色 {track.programs[channel]}"
                name = " / ".join(filter(None, (track.name, instrument))) or "未命名"
                drums = "（鼓）" if channel == 9 else ""
                label = f"轨道 {index + 1} · 通道 {channel + 1}{drums} · {name} · {len(notes)} 音"
                choices.append(((index, channel), label))
        return choices

    def timing_tracks(self, index):
        return [self.tracks[index]] if self.format == 2 else self.tracks

    def default_tonic(self, index):
        tags = [tag for track in self.timing_tracks(index) for tag in track.keys]
        tonic = min(tags, key=lambda tag: tag[0])[1] if tags else None
        if tonic is None:
            return 0, "未识别到大调调号，默认 C"
        return tonic, f"文件调号 {TONICS[tonic]} 大调"

    def melody(self, index, channel, tonic):
        tracks = self.timing_tracks(index)
        clock = TempoMap(self.division, (tag for track in tracks for tag in track.tempo))
        meters = [tag for track in tracks for tag in track.meters]
        meter = min(meters, key=lambda tag: tag[0])[1] if meters else ""
        highest = {}
        for note in self.tracks[index].notes[channel]:
            if note.start not in highest or note.pitch > highest[note.start].pitch:
                highest[note.start] = note

        notes = []
        approximated = 0
        for tick, note in sorted(highest.items()):
            relative = (note.pitch - tonic) % 12
            # 音阶末尾补上下一八度的 do，便于跨八度找最近音。
            nearest = min((*MAJOR_SCALE, 12), key=lambda step: (abs(step - relative), step))
            approximated += nearest != relative
            degree = MAJOR_SCALE.index(nearest % 12) + 1
            notes.append(Note(clock.at(tick), clock.at(note.end), degree, f"MIDI 音高 {note.pitch}"))

        title = self.title
        if self.format == 2:
            title = self.tracks[index].name or title
        return Score(title, tuple(notes), clock.at(max(track.end for track in tracks)),
                     f"1={TONICS[tonic]}", meter, clock.label, approximated, clock.bpm)


def load_midi(path: Path):
    reader = Reader(path.read_bytes(), "MIDI 文件")
    if reader.take(4) != b"MThd":
        reader.fail("缺少 MThd 文件头。")
    header = Reader(reader.take(reader.integer(4)), "MIDI 文件头", 8)
    format, track_count, division = (header.integer(2) for _ in range(3))
    if format not in (0, 1, 2) or not track_count or (format == 0 and track_count != 1):
        header.fail("MIDI 格式或轨道数无效。")
    if division == 0 or (division & 0x8000 and
                         (division >> 8 not in (232, 231, 227, 226) or division & 255 == 0)):
        header.fail("时间分辨率无效。")

    tracks = []
    while len(tracks) < track_count:
        kind = reader.take(4)
        length = reader.integer(4)
        offset = reader.pos
        data = reader.take(length)
        if kind == b"MTrk":
            tracks.append(read_track(Reader(data, f"MIDI 轨道 {len(tracks) + 1}", offset)))
    return MidiFile(tracks[0].name or path.stem, format, division, tracks)
