"""Single melody extraction and phrase-aware seven-note reduction."""
from collections import Counter, defaultdict
from math import log2
from statistics import median
import re
from score import MAJOR_SCALE, Note, Score, TONICS
from midi import TempoMap


def rank_tracks(midi):
    """Reward monophony, melodic range and coverage. Use names only as hints."""
    options=[]
    for (i,ch),_ in midi.choices(False):
        tr=midi.tracks[i]
        seq=tr.notes[ch]
        if not seq:
            continue
        label=" / ".join(filter(None,(tr.name,tr.instruments.get(ch,tr.instrument))))
        pitches=[n.pitch for n in seq]
        starts={n.start for n in seq}
        mono=len(starts)/len(seq)
        coverage=(max(n.end for n in seq)-min(starts))/max(1,tr.end)
        score=3*mono+coverage+min(log2(1+len(starts)),7)*.25
        score-=max(0,55-median(pitches))*.09
        score-=max(0,median(pitches)-88)*.06
        score+=min(1,len(set(pitches))/7)
        score-=Counter(pitches).most_common(1)[0][1]/len(seq)
        if re.search('melody|vocal|lead|voice|旋律|人声|主唱',label,re.I):
            score+=2.3
        if re.search('bass|drum|chord|accomp|伴奏|贝斯|和弦',label,re.I):
            score-=1.8
        options.append((score,(i,ch),label,len(seq)))
    if not options:
        raise ValueError("MIDI 中没有可演奏的旋律")
    return sorted(options,key=lambda x:-x[0])


def melody_line(seq):
    """Viterbi path through chord tones, with a modest preference for the top voice."""
    groups=defaultdict(dict)
    for n in seq:
        group=groups[n.start]
        if n.pitch not in group or n.end>group[n.pitch].end:
            group[n.pitch]=n
    costs={}
    back=[]
    for _,group in sorted(groups.items()):
        pitches=sorted(group,reverse=True)[:12]
        next_cost,links={},{}
        for j,p in enumerate(pitches):
            cost,prev=min(((v+.11*abs(p-q)+.45*max(0,abs(p-q)-7),q) for q,v in costs.items()),default=(0,None))
            next_cost[p]=cost+j*.85
            links[p]=(group[p],prev)
        back.append(links)
        costs=next_cost
    p=min(costs,key=costs.get)
    result=[]
    for links in reversed(back):
        note,p=links[p]
        result.append(note)
    return result[::-1]


def infer_key(line):
    weights=Counter()
    for n in line:
        weights[n.pitch%12]+=max(1,n.end-n.start)
    def fit(key):
        return sum(weights[(key+k)%12] for k in MAJOR_SCALE)+.04*weights[key]+.02*weights[(key+9)%12]
    return max(range(12),key=fit)


def reduce_phrase(pitches,tonic,previous=None):
    # Full diatonic coordinates retain octave direction. Accidentals lie between steps.
    def degree(p):
        octave,pc=divmod(p-tonic,12)
        return octave*7+sum(k<pc for k in MAJOR_SCALE)-(0 if pc in MAJOR_SCALE else .5)
    src=[degree(p) for p in pitches]
    lo,hi=min(src),max(src)
    span=hi-lo
    if span<=6:
        # Preserve the native degrees if they fit, else slide the entire phrase.
        start=max(0,min(lo%7,6-span))
        target=[start+d-lo for d in src]
    else:
        target=[6*(d-lo)/span for d in src]
    costs=[(j-target[0])**2+(.12*abs(previous-j) if previous is not None else 0) for j in range(7)]
    parents=[]
    for i in range(1,len(src)):
        delta=src[i]-src[i-1]
        nxt,links=[],[]
        for j in range(7):
            def transition(k):
                step=j-k
                if delta==0:
                    return 0 if step==0 else float("inf")
                if delta*step<0:
                    return 16+abs(step)
                return (2.7 if not step else 0)+.7*(step-max(-6,min(6,delta)))**2
            cost,k=min((costs[k]+transition(k),k) for k in range(7))
            nxt.append(cost+(target[i]-j)**2)
            links.append(k)
        parents.append(links)
        costs=nxt
    path=[costs.index(min(costs))]
    for links in reversed(parents):
        path.append(links[path[-1]])
    return path[::-1]


def arrange(midi,track,channel):
    tracks=midi.timing_tracks(track)
    clock=TempoMap(midi.division,(v for tr in tracks for v in tr.tempo))
    line=melody_line(midi.tracks[track].notes[channel])
    tags=sorted((t,k) for tr in tracks for t,k in tr.keys if k is not None)
    tonic=tags[0][1] if tags else infer_key(line)
    meters=[v for tr in tracks for v in tr.meters]
    meter=min(meters)[1] if meters else "4/4"
    pitches=[n.pitch for n in line]
    a=0
    out=[]
    key=tonic
    tags=[(t,k) for t,k in tags if t>line[0].start]
    for i in range(1,len(line)+1):
        end=i==len(line)
        if not end:
            n,prev=line[i],line[i-1]
            gap=clock.at(n.start)-clock.at(prev.end)
            beats=(n.start-line[a].start)/midi.division if midi.division<32768 else (clock.at(n.start)-clock.at(line[a].start))*2
            key_change=bool(tags and tags[0][0]<=n.start)
            if not (key_change or gap>=.36 or beats>=16 or (beats>=6 and (gap>.14 or abs(n.pitch-prev.pitch)>=7))):
                continue
        section=reduce_phrase(pitches[a:i],key,out[-1].degree-1 if out else None)
        for j,d in enumerate(section,a):
            note=line[j]
            stop=min(note.end,line[j+1].start) if j+1<len(line) else note.end
            out.append(Note(clock.at(note.start),clock.at(stop),d+1,f"MIDI {note.pitch}"))
        a=i
        while not end and tags and tags[0][0]<=line[i].start:
            _,key=tags.pop(0)
    title=midi.tracks[track].name if midi.format==2 and midi.tracks[track].name else midi.title
    return Score(title,tuple(out),clock.at(max(t.end for t in tracks)),f"1={TONICS[tonic]}",meter,clock.label,bpm=clock.bpm)

