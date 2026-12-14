"""Read-only public song lookup and local import previews."""
import json
import re
import tempfile
import uuid
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError
from arrange import rank_tracks, arrange
from catalog import check, content, parse_bugu
from midi import load_midi
from score_editor import ScoreDraft, save_edited_score
from library import import_song

DOMAIN="bugu-tunes.yixiaojiu.top"
MAX_SIZE=8*1024*1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def song_id(link):
    url=urlsplit(link.strip().rstrip(' \t\r\n,，。！!、;；)）]】.'))
    ids=parse_qs(url.query).get("id",[])
    if (url.scheme!='https' or url.netloc.lower()!=DOMAIN or url.path.rstrip('/')!='/song'
            or len(ids)!=1 or not re.fullmatch('[A-Za-z0-9_-]{1,64}',ids[0])):
        raise ValueError("请粘贴布谷小调的 HTTPS 歌曲链接")
    return ids[0]


def fetch_song(key):
    req=Request(f"https://{DOMAIN}/api/v1/songs",headers={
        "Accept":"application/json","User-Agent":"BuguPlayer/1.1 (Windows; score import)"})
    try:
        with build_opener(NoRedirect).open(req,timeout=12) as r:
            data=r.read(MAX_SIZE+1)
    except HTTPError as e:
        raise ValueError(f"布谷小调请求失败 (HTTP {e.code})") from e
    except OSError as e:
        raise ValueError("无法连接布谷小调，请检查网络后重试") from e
    try:
        if len(data)>MAX_SIZE:
            raise ValueError
        songs=json.loads(data)["songs"]
        item=next((s for s in songs if s.get("id")==key),None)
    except (KeyError,ValueError,AttributeError,TypeError) as e:
        raise ValueError("网站返回的数据格式不受支持") from e
    if not item:
        raise ValueError("找不到这首公开曲谱，请检查链接")
    if item.get("instrument")!="recorder":
        raise ValueError("仅支持七键竖笛曲谱")
    return check(parse_bugu(item,key))


def signature(s):
    return (round(s.duration,5),tuple((round(n.start,5),round(n.end,5),n.degree) for n in s.notes))


class Imports:
    def __init__(self,catalog):
        self.catalog=catalog
        self.paths={}
        self.preview=None
        self.cached=None

    def select(self,files):
        self.paths={uuid.uuid4().hex:Path(p) for p in files if Path(p).suffix.lower() in ('.mid','.midi')}
        regular=[p for p in files if Path(p).suffix.lower() not in ('.mid','.midi')]
        result=self.catalog.add(regular)
        result['midi']=[dict(token=k,name=p.name) for k,p in self.paths.items()]
        self.cached=None
        return result

    def prepare(self,opts):
        choices=[]
        selected=None
        origin=''
        if "link" in opts:
            origin=song_id(opts["link"])
            score=fetch_song(origin)
        else:
            token=opts['token']
            p=self.paths[token]
            if p.stat().st_size>MAX_SIZE:
                raise ValueError("曲谱文件超过 8 MB")
            if not self.cached or self.cached[0]!=token:
                midi=load_midi(p)
                self.cached=token,midi,rank_tracks(midi)
            _,midi,ranked=self.cached
            choices=[dict(track=i+1,channel=ch+1,label=label,count=n) for _,(i,ch),label,n in ranked]
            selected=int(opts.get("track",0))
            i,ch=ranked[selected][1]
            score=arrange(midi,i,ch) if opts.get("smart",True) else midi.melody(i,ch,midi.default_tonic(i)[0])
        name=re.sub(r'[\x00-\x1f]+',' ',score.title).strip()
        name=re.sub(r'\s+(?=#|//)','',name)[:120] or 'Untitled'
        score=ScoreDraft(check(replace(score,title=name))).score
        uid=uuid.uuid4().hex
        self.preview=uid,score,origin
        return dict(**content(score),uid=uid,choices=choices,selected=selected)

    def commit(self,uid):
        if not self.preview or self.preview[0]!=uid:
            raise ValueError("预览已失效，请重新解析")
        _,score,origin=self.preview
        c=self.catalog
        marker=f"# BuguTunes-ID {origin}\n" if origin else ""
        match=signature(score)
        for name,s in c.raw.items():
            if name not in c.files:
                continue
            if marker and name.lower().endswith('.txt'):
                with c.files[name].open(encoding="utf-8-sig") as f:
                    if marker in f.read(4096):
                        return dict(file=name,duplicate=True)
            if len(s.notes)==len(score.notes) and signature(s)==match:
                return dict(file=name,duplicate=True)
        with tempfile.TemporaryDirectory(dir=c.folder) as temp:
            path=save_edited_score(score,Path(temp))
            if marker:
                path.write_text(marker+path.read_text('utf8'),encoding='utf8')
            target=import_song(path,c.folder)
        self.preview=None
        c.files[target.name]=target
        c.raw[target.name]=score
        return dict(file=target.name,duplicate=False)

