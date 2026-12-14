"""Offline tests for BuguPlayer import, arrangement and export."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))
from arrange import arrange, rank_tracks, reduce_phrase
from bugu_export import convert, save_json
from catalog import Catalog, parse_bugu, read_score
from imports import Imports, signature, song_id
from midi import MidiFile, MidiNote, Track

LINK="https://bugu-tunes.yixiaojiu.top/song?id=demo1234"
SAMPLE=dict(title="示例",instrument="recorder",bpm=80,sheet="0 [AA0J] - [--0F] | [DSJ] K [L0] A |")


class Upgrade(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.c=Catalog(self.home/"source")
        self.c.scan()
        self.imp=Imports(self.c)

    def test_link(self):
        self.assertEqual(song_id(LINK+"，"),"demo1234")
        for url in ("file:///song?id=1",LINK.replace("https","http"),LINK+"&id=2",
                    LINK.replace(".top/",".top.example/"),LINK.replace("song?","import?")):
            with self.assertRaises(ValueError):
                song_id(url)

    def test_roundtrip(self):
        original=parse_bugu(SAMPLE,"")
        data,ms=convert(original)
        self.assertEqual(ms,0)
        self.assertEqual(data["instrument"],"recorder")
        self.assertIn("-",data["sheet"])
        self.assertIn("0",data["sheet"])
        out=self.home/"test.json"
        save_json(out,self.c.folder,data)
        self.assertEqual(signature(read_score(out)),signature(original))
        with self.assertRaises(ValueError):
            save_json(self.c.folder/"test.json",self.c.folder,data)

    def test_link_import(self):
        score=parse_bugu(SAMPLE,"")
        with patch("imports.fetch_song",return_value=score):
            preview=self.imp.prepare(dict(link=LINK))
            self.assertFalse((self.c.folder/"示例.txt").exists())
            entry=self.imp.commit(preview["uid"])
            self.assertFalse(entry["duplicate"])
            self.c.scan()
            self.assertEqual(signature(self.c.scores[entry["file"]]),signature(score))
            for source in [LINK,LINK.replace("demo1234","another")]:
                new=self.imp.prepare(dict(link=source))
                self.assertTrue(self.imp.commit(new["uid"])["duplicate"])

    def test_midi(self):
        path=self.home/"melody.mid"
        path.write_bytes(bytes.fromhex("4d546864000000060000000100604d54726b0000000c00903c4060803c0000ff2f00"))
        token=self.imp.select([path])["midi"][0]["token"]
        for smart in (False,True):
            item=self.imp.prepare(dict(token=token,smart=smart))
            self.assertEqual(len(item["choices"]),1)
            self.assertEqual(item["notes"][0][:2],[0,.5])
        entry=self.imp.commit(item["uid"])
        self.assertTrue(entry["file"].endswith(".txt"))
        self.assertEqual(read_score(self.c.folder/entry["file"]).duration,.5)

    def test_melody(self):
        pitches=[67,69,71,72,74,76]
        mapped=reduce_phrase(pitches,0)
        self.assertTrue(all(x<y for x,y in zip(mapped,mapped[1:])))
        bass=Track(name="Bass",end=576)
        vocal=Track(name="Vocal",end=576)
        bass.notes[0]=[MidiNote(i,i+48,36) for i in range(0,576,48)]
        vocal.notes[1]=[MidiNote(96*i,96*(i+1),p) for i,p in enumerate(pitches)]
        midi=MidiFile("sample",1,96,[bass,vocal])
        self.assertEqual(rank_tracks(midi)[0][1],(1,1))
        notes=arrange(midi,1,1).notes
        self.assertEqual([n.start for n in notes],[0,.5,1,1.5,2,2.5])
        self.assertTrue(all(1<=n.degree<=7 for n in notes))


if __name__=="__main__":
    unittest.main()
