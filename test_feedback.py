"""Falling guide feedback geometry on a hidden Tk canvas, without a game."""
import sys
import tkinter as tk
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'app'))
from falling_overlay import FallingOverlay, defaults
from judgment import Hit, RhythmJudge
from score import DEFAULT_KEYS


class TestFeedback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def make_overlay(self, w, h, layout):
        o=object.__new__(FallingOverlay)
        o.w,o.h=w,h
        o.keys=DEFAULT_KEYS
        o.judge=RhythmJudge([])
        o.half=w*layout['width']/200
        o.cap=min(44,max(23,h*.039))
        o.canvas=tk.Canvas(self.root,width=w,height=h)
        self.addCleanup(o.canvas.destroy)
        o.lanes=[]
        for i,(dx,dy) in enumerate(layout['lanes']):
            x=max(o.half,min(w-o.half,w*(.5+(i-3)*layout['spacing']/100+dx)))
            y=max(o.cap,min(h-o.cap-5,h*(layout['line']/100+dy)))
            o.lanes.append((x,y,max(0,y-h*layout['height']/100),0,0))
        o.make_feedback()
        return o

    def test_tracks_at_different_sizes(self):
        for w,h in [(800,600),(1366,768),(1920,1080),(3840,2160)]:
            for layout in (defaults(),dict(defaults(),width=4.8,spacing=7,line=78,height=52)):
                o=self.make_overlay(w,h,layout)
                count=len(o.canvas.find_all())
                for i in [0,3,3,6,2,5,1,4]:
                    for grade,delta in [('Perfect',12),('Miss',None),('Good',-115),('Great',77)]:
                        o.judge.last=Hit(0,i,grade,delta)
                        o.judge.combo=123 if delta is not None else 0
                        o.feedback(0)
                        x,y=o.lanes[i][:2]
                        a,b,c,d=o.canvas.bbox('result')
                        self.assertAlmostEqual((a+c)/2,x,delta=1)
                        self.assertGreater(b,y+o.cap+3)
                        self.assertLessEqual(d,h)
                        o.feedback(.2)
                        self.assertLess(o.canvas.bbox('result')[1],b)
                        self.assertGreater(o.canvas.bbox('result')[1],y+o.cap+3)
                        self.assertEqual(len(o.canvas.find_all()),count)
                o.feedback(.8)
                self.assertIsNone(o.canvas.bbox('result'))

    def test_custom_layout_and_bottom_edge(self):
        for line in [18,70,94]:
            layout=dict(defaults(),line=line)
            layout['lanes'][0]=[-.6,.3]
            layout['lanes'][6]=[.6,-.12]
            o=self.make_overlay(1024,600,layout)
            for i,(_,y,*_) in enumerate(o.lanes):
                o.judge.last=Hit(0,i,'Perfect',0)
                for age in [0,.05,.25]:
                    o.feedback(age)
                    a,b,c,d=o.canvas.bbox('result')
                    self.assertTrue(0<=a<c<=o.w and 0<=b<d<=o.h)
                    self.assertLess(abs((b+d)/2-y),105)
                    for cx,cy,*_ in o.lanes:
                        self.assertTrue(c<=cx-o.half or a>=cx+o.half or d<=cy or b>=cy+o.cap+3)


if __name__=='__main__':
    unittest.main()
