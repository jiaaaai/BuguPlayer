"""Simulated game keys, with no actual keyboard input or output."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))
from judgment import RhythmJudge
from score import KeySpan
from falling_overlay import FallingOverlay
from game import Roll


def judge(*notes):
    value = RhythmJudge([KeySpan(t, t+.1, d, "ASDFJKL"[d-1], "") for t,d in notes])
    value.update(-1, set())
    return value


class TestJudgment(unittest.TestCase):
    def test_windows(self):
        for ms,grade in [(0,'Perfect'),(45,'Perfect'),(46,'Great'),(90,'Great'),(91,'Good'),(150,'Good')]:
            for sign in (1,-1):
                j=judge((1,1))
                j.update(1+sign*ms/1000,{0})
                self.assertEqual((j.last.grade,j.last.delta),(grade,sign*ms))
        j=judge((1,1))
        j.update(.849,{0})
        self.assertIsNone(j.last)
        j.update(1.151,{0})
        self.assertEqual(j.last.grade,'Miss')

    def test_combo_and_wrong_key(self):
        j=judge((0,1),(.4,2),(.8,3),(1.2,4),(1.6,5))
        for t,lane in [(0,0),(.4,1),(.8,4),(1.6,4)]:
            j.update(t,{lane})
            j.update(t+.01,set())
        self.assertEqual((j.combo,j.best,j.index),(1,2,5))
        self.assertEqual(j.counts['Miss'],2)
        self.assertIn('Max combo 2',j.summary())

    def test_repeat_requires_release(self):
        j=judge((0,2),(.2,2),(.4,2))
        j.update(0,{1})
        j.update(.2,{1})
        j.update(.36,set())
        j.update(.4,{1})
        self.assertEqual(j.counts['Perfect'],2)
        self.assertEqual(j.counts['Miss'],1)

    def test_nearest_and_pause(self):
        j=judge((0,1),(.1,1),(.2,2))
        j.update(.08,{0})
        self.assertEqual((j.index,j.combo,j.last.delta),(2,1,-20))
        j.update(.2,{1},paused=True)
        j.update(.2,{1})
        self.assertEqual(j.index,2)
        j.update(.2,set())
        j.update(.2,{1})
        self.assertEqual((j.index,j.combo),(3,2))

    def test_overlay_input_guard_and_offset(self):
        o=object.__new__(FallingOverlay)
        o.judge=judge((.5,2),(1,1))
        o.api=Mock()
        o.target=111
        o.clock=Mock(origin=10,pause_requested=False)
        o.clock.now.return_value=10.4
        o.note_codes=tuple(map(ord,"QWERTYU"))
        o.layout={"offset":100}
        o.editing=o.paused=False
        o.api.GetForegroundWindow.return_value=222
        o.sample_keys()
        o.api.GetAsyncKeyState.assert_not_called()
        o.api.GetForegroundWindow.return_value=o.target
        o.api.GetAsyncKeyState.return_value=0
        o.sample_keys()
        o.api.GetAsyncKeyState.side_effect=lambda v: 0x8000 if v==ord("W") else 0
        o.sample_keys()
        self.assertEqual((o.judge.last.grade,o.judge.last.delta),("Perfect",0))
        o.editing=True
        o.clock.now.return_value=12
        o.sample_keys()
        self.assertEqual(o.judge.index,1)
        self.assertFalse(Roll.judged)
        self.assertTrue(FallingOverlay.judged)


if __name__=='__main__':
    unittest.main()
