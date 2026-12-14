"""Onset judgments for the single-voice falling guide. Times are visual seconds."""
from dataclasses import dataclass

PERFECT = .045
GREAT = .090
GOOD = .150
EPS = 1e-8
GRADES = ("Perfect", "Great", "Good", "Miss")


@dataclass(frozen=True)
class Hit:
    when: float
    lane: int
    grade: str
    delta: int | None


class RhythmJudge:
    def __init__(self, spans):
        self.spans = spans
        self.index = self.combo = self.best = 0
        self.counts = dict.fromkeys(GRADES, 0)
        self.last = None
        self.down = None

    def _record(self, t, grade, delta=None):
        note = self.spans[self.index]
        self.index += 1
        self.counts[grade] += 1
        self.combo = 0 if grade == "Miss" else self.combo + 1
        self.best = max(self.best, self.combo)
        self.last = Hit(t, note.degree - 1, grade, delta)

    def update(self, t, down, paused=False):
        # Releasing and pressing again is required even for repeated pitches.
        pressed = down - self.down if self.down is not None else set()
        self.down = down
        if paused:
            return
        notes = self.spans
        while self.index < len(notes) and t - notes[self.index].start > GOOD + EPS:
            self._record(t, "Miss")
        if not pressed or self.index == len(notes) or notes[self.index].start - t > GOOD + EPS:
            return
        # In dense runs, prefer the nearest matching attack. Earlier unplayed
        # notes are misses, never future obligations or extra combo points.
        target = None
        if len(pressed) == 1:
            for i in range(self.index, len(notes)):
                distance = abs(t - notes[i].start)
                if distance > GOOD + EPS:
                    break
                if notes[i].degree - 1 in pressed and (target is None or distance < target[0]):
                    target = distance, i
        if target is None:
            self._record(t, "Miss")
            return
        distance, i = target
        while self.index < i:
            self._record(t, "Miss")
        grade = "Perfect" if distance <= PERFECT + EPS else "Great" if distance <= GREAT + EPS else "Good"
        self._record(t, grade, round((t - notes[i].start) * 1000))

    def summary(self):
        return "   ·   ".join(f"{g} {self.counts[g]}" for g in GRADES) + f"   ·   Max combo {self.best}"

