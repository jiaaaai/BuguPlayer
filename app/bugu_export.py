"""Render monophonic score events into the Bugu Tunes recorder grammar."""
from math import ceil
from pathlib import Path
import json
from score import DEFAULT_KEYS, make_timeline
from catalog import parse_bugu
from score_editor import rhythm


def build_sheet(score,bpm,precision):
    spans,_=make_timeline(score,DEFAULT_KEYS,1,separate_repeats=False)
    # Each change belongs to one beat. A repeated pitch is still a fresh attack.
    count=ceil(score.duration*bpm/60-1e-8)
    if not spans or not 0<count<=10000:
        raise ValueError("曲谱过长或为空，无法导出")
    events=[[] for _ in range(count)]
    for i,n in enumerate(spans):
        start=round(n.start*bpm/60,9)
        events[int(start)].append((start%1,n.key))
        end=round(n.end*bpm/60,9)
        if end<count and (i+1==len(spans) or spans[i+1].start-n.end>1e-7):
            events[int(end)].append((end%1,'0'))
    beats=[]
    held=False
    for changes in events:
        # Prefer the smallest exact subdivision (including tuplets). Irregular MIDI
        # times can use a bounded approximation, but never merge two attacks.
        best=None
        for div in range(1,65):
            slots=[round(t*div) for t,_ in changes]
            if slots and (slots[-1]>=div or len(set(slots))!=len(slots)):
                continue
            error=max((abs(t-k/div) for (t,_),k in zip(changes,slots)),default=0)
            if best is None or error<best[0]:
                best=error,div,slots
            if error<=precision*bpm/60:
                break
        if not best:
            raise ValueError("音符过密，无法保留所有起音")
        _,div,slots=best
        cells=['']*div
        for k,(_,event) in zip(slots,changes):
            cells[k]=event
        for k,ch in enumerate(cells):
            if ch:
                held=ch!='0'
            else:
                cells[k]='-' if held else '0'
        beats.append(cells[0] if div==1 else '['+''.join(cells)+']')
    _,bar_length=rhythm(score)
    size=bar_length*bpm/60
    per_bar=round(size) if abs(size-round(size))<1e-6 and size>=1 else 4
    bars=[' '.join(beats[i:i+per_bar])+' |' for i in range(0,len(beats),per_bar)]
    sheet='\n'.join(' '.join(bars[i:i+4]) for i in range(0,len(bars),4))
    data=dict(title=score.title,bpm=bpm,instrument="recorder",sheet=sheet)
    parsed=parse_bugu(data,score.title)
    if len(parsed.notes)!=len(spans) or any(n.degree!=m.degree for n,m in zip(parsed.notes,spans)):
        raise ValueError("音符过密，无法保留所有起音")
    shift=max(max(abs(n.start-m.start),abs(n.end-m.end)) for n,m in zip(parsed.notes,spans))
    return data,round(shift*1000,1)


def convert(score):
    if len(score.title.encode('utf-16-le'))//2>80:
        raise ValueError("请将曲名缩短到 80 个字符以内")
    bpm=max(20,min(400,round(score.bpm or 120)))
    for tolerance in (1e-7,.003,.006,.012,.02):
        data,ms=build_sheet(score,bpm,tolerance)
        if len(data['sheet'])<=20000:
            return data,ms
    raise ValueError("谱面超过布谷小调的 20000 字符限制，请分段导出")


def save_json(out,folder,data):
    p=Path(out)
    if p.suffix.lower()!='.json':
        raise ValueError("请保存为 JSON 文件")
    if p.resolve().parent==folder.resolve():
        raise ValueError("请导出到曲库以外的文件夹，库内请使用另存")
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

