"""Portable score catalog. File access is restricted to indexed scores and native dialogs."""
import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path

from library import (SOURCE, import_song, read_song_details, remove_song, scan_library,
                     set_song_details, validate_details, write_library_json)
from midi import load_midi
from score import DEFAULT_KEYS, Score, Note, edit_score, load_text, load_json, validate_keys
from score_editor import ScoreDraft, new_score, save_edited_score, serialize_score


def read_score(path):
    if path.stat().st_size > 8*1024*1024:
        raise ValueError("曲谱文件超过 8 MB")
    ext=path.suffix.lower()
    if ext==".txt":
        return load_text(path)
    if ext==".json":
        data=json.loads(path.read_text("utf-8-sig"))
        if "sheet" not in data:
            return load_json(path)
        return parse_bugu(data,path.stem)
    midi=load_midi(path)
    from arrange import rank_tracks, arrange
    return arrange(midi,*rank_tracks(midi)[0][1])


def parse_bugu(data,default_title):
    bpm=float(data["bpm"])
    sheet=re.sub(r"\s|\|","",data["sheet"].upper())
    beats=re.findall(r"\[[ASDFJKL0-]+\]|[ASDFJKL0-]",sheet)
    if "".join(beats)!=sheet or not 1<=bpm<=999:
        raise ValueError("布谷琴谱格式无效")
    notes=[]
    active=False
    for i,beat in enumerate(beats):
        group=beat.strip("[]")
        for j,k in enumerate(group):
            a,b=[(i+step/len(group))*60/bpm for step in (j,j+1)]
            if k=="-":
                if active:
                    notes[-1]=replace(notes[-1],end=b)
            else:
                active=k!="0"
                if active:
                    notes.append(Note(a,b,DEFAULT_KEYS.index(k)+1,"布谷琴谱"))
    return Score(str(data.get("title") or default_title),tuple(notes),len(beats)*60/bpm,meter="4/4",bpm=bpm)


def check(score):
    if not score.notes or not 0<score.duration<=14400 or len(score.notes)>100000:
        raise ValueError("曲谱为空或过长")
    if score.bpm is not None and not 1<=score.bpm<=999:
        raise ValueError("BPM 应在 1 到 999 之间")
    return score


def row(s):
    return dict(name=s.title,bpm=s.bpm or "—",meter=s.meter or "4/4",len=s.duration)


def content(s):
    return dict(**row(s),notes=[[n.start,n.end,n.degree] for n in s.notes])


def fields(d):
    values={k:v for k,v in d.items() if k in ("title","meter","bpm") and v!=""}
    validate_details(values)
    if not values.get("title","").strip() or len(values["title"])>120:
        raise ValueError("请输入 1 到 120 个字的曲名")
    if "bpm" in values and not 1<=values["bpm"]<=999:
        raise ValueError("速度范围为 1 到 999 BPM")
    if len(values.get("meter",""))>9:
        raise ValueError("拍号过长")
    return values


class Catalog:
    def __init__(self,folder=SOURCE):
        self.folder=folder
        self.config=folder.parent/"preferences.json"
        folder.mkdir(parents=True,exist_ok=True)
        self.files={}
        self.scores={}
        self.hashes={}
        self.raw={}
        self.draft=None

    def scan(self):
        details=read_song_details(self.folder)
        self.files.clear()
        self.scores.clear()
        self.hashes.clear()
        self.raw.clear()
        songs=[]
        errors=[]
        for p in scan_library(self.folder):
            try:
                self.raw[p.name]=read_score(p)
                s=check(edit_score(self.raw[p.name],details.get(p.name,{})))
                h=hashlib.sha256(p.read_bytes()).hexdigest()
            except Exception as exc:
                errors.append(p.name+" · "+str(exc))
                continue
            self.files[p.name]=p
            self.scores[p.name]=s
            self.hashes[h]=p.name
            songs.append(dict(**row(s),file=p.name,art=len(songs)%6))
        return dict(songs=songs,errors=errors)

    def settings(self):
        try:
            cfg=json.loads(self.config.read_text("utf8"))
            validate_keys(cfg["keys"])
            if "gameKeys" in cfg:
                validate_keys(cfg["gameKeys"])
            if not all(isinstance(cfg[k],list) for k in ("fav","recent")):
                return {}
            return cfg
        except (ValueError,TypeError,OSError,KeyError):
            return {}

    def save_settings(self,cfg):
        validate_keys(cfg["keys"])
        if "gameKeys" in cfg:
            validate_keys(cfg["gameKeys"])
        if not cfg["keyword"].strip():
            raise ValueError("请输入游戏窗口标题关键字")
        write_library_json(self.config,cfg)

    def add(self,paths):
        added=[]
        errors=[]
        skipped=0
        for item in paths:
            try:
                p=Path(item)
                check(read_score(p))
                h=hashlib.sha256(p.read_bytes()).hexdigest()
                if h in self.hashes:
                    skipped+=1
                    continue
                name=import_song(p,self.folder).name
                self.hashes[h]=name
                added.append(name)
            except Exception as exc:
                errors.append(Path(item).name+" · "+str(exc))
        return dict(added=added,errors=errors,skipped=skipped)

    def details(self,file,values):
        p=self.files[file]
        f=fields(values) if values else {}
        check(edit_score(read_score(p),f))
        set_song_details(p,self.folder,f)

    def remove(self,file):
        remove_song(self.files[file],self.folder)

    def begin(self,file):
        self.target=self.files.get(file)
        self.original=None
        if self.target:
            raw=self.target.read_bytes()
            if read_score(self.target) != self.raw[file]:
                raise ValueError("文件已更改，请刷新曲库")
            if self.target.suffix.lower()==".txt":
                self.original=raw
        self.draft=ScoreDraft(self.scores[file] if file else new_score())
        return self.view()

    def view(self):
        d=self.draft
        return dict(**content(d.score),dirty=d.dirty or not self.target,
                    overwrite=self.original is not None,undo=bool(d.undo_stack),redo=bool(d.redo_stack))

    def change(self,op,data):
        d=self.draft
        if op=="put":
            a,b,k=data["note"]
            i=data.get("index")
            if type(k)!=int or not (1<=k<=7 and 0<=a<b<=14400):
                raise ValueError("音符超出范围")
            note=Note(a,b,k,"编辑")
            if i is None:
                # Insert into a packed phrase by opening space to the right.
                seq=list(d.score.notes)
                i=next((n for n,v in enumerate(seq) if v.start>=a-1e-7),len(seq))
                if i<len(seq) and b>seq[i].start+1e-7 and (not i or seq[i-1].end<=a+1e-7):
                    delay=b-seq[i].start
                    tail=[replace(n,start=n.start+delay,end=n.end+delay) for n in seq[i:]]
                    d.commit(replace(d.score,notes=tuple(seq[:i]+[note]+tail),duration=d.score.duration+delay))
                else:
                    d.put(note)
            else:
                d.put(note,i,shift_after=True)
        elif op=="delete":
            d.delete(data)
        elif op in ("undo","redo","extend","trim"):
            getattr(d,op)()
        elif op=="meta":
            d.metadata(fields(data))
        return self.view()

    def save(self,copy):
        target=None if copy else self.target
        score=check(self.draft.score)
        if not copy and self.original is None:
            raise ValueError("此格式请另存为 TXT")
        p=save_edited_score(score,self.folder,target=target,original=None if copy else self.original)
        return p.name

    def export(self,file,path):
        out=Path(path)
        if out.suffix.lower()!=".txt":
            raise ValueError("请保存为 TXT 文件")
        if out.resolve().parent==self.folder.resolve():
            raise ValueError("请导出到曲库以外的文件夹，库内请使用另存")
        out.write_text(serialize_score(ScoreDraft(self.scores[file]).score),encoding="utf8")
