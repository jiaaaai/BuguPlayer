"""Offline checks. All modifications are under a temporary directory."""
import sys
import tempfile
import unittest
import queue
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent/'app'))
from catalog import Catalog
from playback import Playback, ForegroundWindow
from score import KeySpan, make_timeline, timeline_from, DEFAULT_KEYS


class LibraryTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.c=Catalog(self.root/'source')
        self.c.scan()

    def test_empty_library_stays_empty(self):
        self.assertEqual(Catalog(self.c.folder).scan(),{'songs':[], 'errors':[]})

    def test_portable(self):
        library=Path(__file__).resolve().parent/'app'/'source'
        scores=list(library.glob('*.txt'))
        self.assertTrue(scores)
        for path in scores+[library/'.song-details.json']:
            if path.is_file():
                (self.c.folder/path.name).write_bytes(path.read_bytes())
        self.c=Catalog(self.c.folder)
        result=self.c.scan()
        self.assertFalse(result['errors'])
        self.assertEqual({s['file'] for s in result['songs']},{p.name for p in scores})
        for s in result['songs']:
            name=s['file']
            self.c.export(name,self.root/name)
            spans,dur=make_timeline(self.c.scores[name],DEFAULT_KEYS,1.5)
            _,tail=timeline_from(spans,(spans[0].start+spans[0].end)/2)
            self.assertAlmostEqual(tail[0].start,0)
            self.assertLessEqual(tail[-1].end,dur)
        self.assertFalse(self.c.settings())

    def test_bugu(self):
        p=self.root/'a.json'
        p.write_text('{"bpm":120,"sheet":"A [--S0] D - |"}')
        r=self.c.add([p,p])
        self.assertEqual(r['skipped'],1)
        self.c.scan()
        s=self.c.scores[p.name]
        self.assertEqual([(n.start,n.end,n.degree) for n in s.notes],[(0,.75,1),(.75,.875,2),(1,2,3)])
        self.c.details(p.name,{'title':'新标题','meter':'4/4','bpm':60})
        self.c.scan()
        self.assertEqual(self.c.scores[p.name].duration,4)
        self.c.remove(p.name)
        self.assertTrue((self.c.folder/'.trash'/p.name).exists())

    def test_midi(self):
        p=self.root/'a.mid'
        p.write_bytes(bytes.fromhex('4d546864000000060000000100604d54726b0000000c00903c4060803c0000ff2f00'))
        self.assertEqual(self.c.add([p])['added'],['a.mid'])
        self.c.scan()
        self.assertEqual(self.c.scores[p.name].notes[0].degree,1)

    def test_ripple(self):
        c=self.c
        c.begin(None)
        for i in range(3):
            c.change("put",{"note":[i,i+1,i+1]})
        v=c.change("put",{"index":1,"note":[1.25,2.25,4]})
        self.assertEqual(v["notes"][2],[2.25,3.25,3])
        self.assertEqual(c.change('undo',None)['notes'][2],[2,3,3])
        c.change('redo',None)
        c.change('put',{'note':[1,1.5,2]})
        name=c.save(True)
        c.scan()
        self.assertEqual(len(c.scores[name].notes),4)
        c.begin(name)
        c.change('delete',0)
        self.assertEqual(c.save(False),name)
        c.scan()
        self.assertEqual(len(c.scores[name].notes),3)

    def test_focus_and_pause(self):
        class Keyboard:
            def __init__(self):
                self.api=self
                self.events=[]
                self.focus=True
            def foreground_window(self):
                return ForegroundWindow(333,555,111,'Mock') if self.focus else None
            def escape_pressed(self):return False
            def GetAsyncKeyState(self,k):return 0
            def key_code(self,key,thread):return key
            def send(self,key,up):self.events.append((key,up))
        for mode in ('auto','manual'):
            messages=queue.Queue()
            keyboard=Keyboard()
            p=Playback((KeySpan(0,2,1,'A','mock'),),2,threading.Event(),messages,'Mock',mode=mode)
            def prepare():
                p.keyboard=keyboard
                p.target=keyboard.foreground_window()
            p.prepare_input=prepare
            t=threading.Thread(target=p.run)
            t.start()
            self.assertEqual(messages.get(timeout=1)[0],'playing')
            time.sleep(.04)
            p.clock.pause_requested=True
            time.sleep(.04)
            p.clock.pause_requested=False
            time.sleep(.04)
            keyboard.focus=False
            t.join(timeout=1)
            self.assertEqual(messages.get(timeout=1)[0],'focus_lost')
            self.assertEqual(keyboard.events,[('A',False),('A',True)]*2 if mode=='auto' else [])

if __name__=='__main__':
    unittest.main()

