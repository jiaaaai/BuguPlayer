"""Manual instrument remapping against a fake window. No real input is sent."""
import ctypes
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).parent/'app'))
from catalog import Catalog
from game import Game
from instrument_keys import InstrumentKeys,KeyEvent
from playback import ForegroundWindow
from score import Score,Note,DEFAULT_KEYS


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.keyboard=Mock()
        self.api=self.keyboard.api
        self.api.GetForegroundWindow.return_value=123
        self.api.GetAsyncKeyState.return_value=0
        self.api.CallNextHookEx.return_value=0
        self.keyboard.key_code.side_effect=lambda key,thread:key
        self.window=ForegroundWindow(123,22,45,'Test instrument')
        self.sent=[]
        self.keyboard.send.side_effect=lambda code,up:self.sent.append((code,up))
        self.keys='QWERTYU'
        self.m=InstrumentKeys(self.keyboard,self.window,self.keys,DEFAULT_KEYS)
        self.m.set_active(True)

    def event(self,key,up=False,synthetic=False):
        event=KeyEvent(ord(key),0,0x80*up+0x10*synthetic,0,0)
        return self.m.on_key(0,0,ctypes.addressof(event))

    def test_all_seven_and_repeat(self):
        for i,k in enumerate(self.keys):
            self.assertEqual(self.event(k),1)
            self.assertEqual(self.event(k),1)
            self.assertEqual(self.m.lanes_down(map(ord,self.keys)),{i})
            self.assertEqual(self.event(k,True),1)
        self.assertEqual(self.sent,[(k,up) for k in DEFAULT_KEYS for up in (False,True)])

    def test_pass_through(self):
        self.assertEqual(self.event("Z"),0)
        self.assertEqual(self.event("Q",synthetic=True),0)
        self.api.GetForegroundWindow.return_value=456
        self.assertEqual(self.event("Q"),0)
        self.api.GetForegroundWindow.return_value=123
        self.api.GetAsyncKeyState.return_value=0x8000
        self.assertEqual(self.event("Q"),0)
        self.assertEqual(self.event("Q",True),0)
        self.assertEqual(self.sent,[])

    def test_swapped_keys_and_identity(self):
        self.keys="SADFJKL"
        self.m=InstrumentKeys(self.keyboard,self.window,self.keys,DEFAULT_KEYS)
        self.m.set_active(True)
        self.assertEqual(self.event("D"),0)
        self.event("S")
        self.assertEqual(self.event("A",synthetic=True),0)
        self.assertEqual(self.m.lanes_down(map(ord,self.keys)),{0})
        self.event("S",True)
        self.event("A")
        self.event("A",True)
        self.assertEqual(self.sent,[('A',False),('A',True),('S',False),('S',True)])

    def test_pause_and_exit_release_held_keys(self):
        self.event("W")
        self.m.set_active(False)
        self.assertEqual(self.sent,[("S",False),("S",True)])
        self.assertEqual(self.event("R"),0)
        self.event("R",True)
        self.m.set_active(True)
        self.assertEqual(self.event("W"),0)
        self.event("W",True)
        self.event("R")
        self.api.GetForegroundWindow.return_value=999
        self.m.close()
        self.assertEqual(self.sent[-2:],[('F',False),('F',True)])
        self.assertFalse(self.m.held)

    def test_game_timeline(self):
        score=Score("test",tuple(Note(i,i+.8,i+1,"") for i in range(7)),7)
        with patch("game.mp.Process") as proc,patch("game.mp.Queue"),patch("game.mp.Event"):
            for mode in ("auto","manual"):
                for kind in ("fall","roll"):
                    Game().start(score,1,0,mode,kind,self.keys,"game","1234567")
                    args=proc.call_args.kwargs["args"]
                    self.assertEqual(''.join(n.key for n in args[2]),"1234567" if mode=="auto" else self.keys)
                    self.assertEqual(args[4],tuple(self.keys))
                    self.assertEqual(args[8],tuple("1234567"))

    def test_restart_and_invalid_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"source"
            c=Catalog(folder)
            cfg=dict(keys=self.keys,gameKeys="1234567",fav=[],recent=[],keyword="test")
            c.save_settings(cfg)
            with self.assertRaises(ValueError):
                c.save_settings(dict(cfg,gameKeys="1111111"))
            self.assertEqual(Catalog(folder).settings(),cfg)

