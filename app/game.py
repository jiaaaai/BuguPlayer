"""Game output is opt-in. Manual mode only translates user-played keys."""
import language
from language import tr
import ctypes
import multiprocessing as mp
import queue
import threading
import time
from bisect import bisect_right
from instrument_keys import InstrumentKeys
from playback import Playback, PlaybackClock
from score import make_timeline, timeline_from, validate_keys
from falling_overlay import FallingOverlay, COLORS, DEEP_COLORS, PANEL, FONT, TEXT, tk


class Roll(FallingOverlay):
    judged = False

    def hotkeys(self):
        down = {vk for vk in (0x76, 0x78) if self.api.GetAsyncKeyState(vk) & 0x8000}
        pressed = down - self.held_keys
        self.held_keys = down
        if 0x76 in pressed:
            self.hidden = not self.hidden
            self.apply_alpha()
        if 0x78 in pressed:
            self.paused = not self.paused
            self.clock.pause_requested = self.paused

    def countdown(self, seconds):
        self.canvas.delete("all")
        self.canvas.create_rectangle(0, 0, 354, 40, fill=PANEL)
        self.canvas.create_text(177, 20, text=f"Switch to the game in {seconds}s" if language.active=="en" else f"{seconds} 秒后切入七行谱   ·   请切到游戏", fill=TEXT)

    def rebuild(self):
        self.apply_alpha()
        self.clock.display_tail = max(0, -self.layout["offset"]/1000)
        self.canvas.delete("all")
        self.last_frame = None
        self.width = min(950, int(self.w*.74))
        self.left = (self.w-self.width)//2
        self.row = min(34, max(17, self.h//35))
        c,x,y = self.canvas,self.left,46
        c.create_rectangle(x,14,x+self.width,y+7*self.row+4,fill=PANEL,outline="#41595d")
        self.label = c.create_text(x+16,30,anchor="w",fill=TEXT,font=(FONT,10))
        for i,key in enumerate(self.keys):
            b=y+self.row*(6-i)
            c.create_text(x+20,b+self.row/2,text=key,fill=COLORS[i],font=(FONT,10,"bold"))
            c.create_line(x+40,b,x+self.width-5,b,fill="#314454")

    def render(self):
        t=self.clock.now()-self.clock.origin if self.clock.origin is not None else -self.lead_in
        c=self.canvas
        state=(t,self.paused)
        if self.last_frame==state:
            return
        self.last_frame=state
        label="已暂停" if self.paused else f"准备 {int(-t)+1}" if t<0 else "手动演奏"
        if language.active=="en":
            label="Paused" if self.paused else f"Ready {int(-t)+1}" if t<0 else "Manual"
            label+="    ·    F7 Show / hide    F9 Pause / resume    Esc Stop"
        else:
            label+="    ·    F7 显隐    F9 暂停 / 继续    Esc 停止"
        c.itemconfig(self.label,text=label)
        c.delete("moving")
        t+=self.layout["offset"]/1000
        x=self.left+40
        end=self.left+self.width-6
        line=x+.18*(end-x)
        rate=(end-line)/(self.lookahead*1.6)
        start=bisect_right(self.spans,t-(line-x)/rate,key=lambda n:n.end)
        for i in range(start,len(self.spans)):
            n=self.spans[i]
            a=max(x,line+(n.start-t)*rate)
            if a>=end:
                break
            b=min(end,max(a+2,line+(n.end-t)*rate-3))
            y=46+self.row*(7-n.degree)
            color=(DEEP_COLORS if self.alternate[i] else COLORS)[n.degree-1]
            c.create_rectangle(a,y+2,b,y+self.row-2,fill=color,outline="",tags="moving")
            if b-a>15:
                c.create_text((a+b)/2,y+self.row/2,text=n.key,fill="white" if self.alternate[i] else PANEL,tags="moving")
        c.create_line(line,44,line,46+7*self.row,width=2,fill="white",tags="moving")


def worker(stop,updates,spans,duration,keys,mode,kind,keyword,instrument,lang="zh"):
    language.active=lang
    root=overlay=thread=mapper=None
    status,reason="error","启动失败"
    clock=PlaybackClock()
    msgs=queue.SimpleQueue()
    try:
        if mode=="manual":
            root=tk.Tk()
            root.withdraw()
            overlay=(Roll if kind=="roll" else FallingOverlay)(root,keys,spans,clock,stop)
        player=Playback(spans,duration,stop,msgs,keyword,mode=mode,clock=clock,
                        lead_in=overlay.lead_in if overlay else 0)
        thread=threading.Thread(target=player.run)
        thread.start()
        deadline=last=0
        while thread.is_alive() or not msgs.empty():
            if not mp.parent_process().is_alive():
                stop.set()
            while not msgs.empty():
                event,data=msgs.get()
                if event=="countdown":
                    deadline=data
                elif event=="target":
                    if overlay:
                        if keys != instrument:
                            mapper=InstrumentKeys(player.keyboard, player.target, keys, instrument)
                            mapper.install()
                            overlay.mapper=mapper
                        overlay.align_to(data)
                elif event=="playing":
                    if overlay:
                        overlay.ready()
                else:
                    status,reason=event,data
            now=time.perf_counter()
            if now-last>.07:
                elapsed=clock.now()-clock.origin if clock.origin else now-deadline
                try:
                    updates.put_nowait(("paused" if clock.pause_requested else "playing",elapsed,""))
                except queue.Full:
                    pass
                if overlay and clock.origin is None:
                    overlay.countdown(max(1,int(deadline-now)+1))
                last=now
            if root:
                if mapper:
                    mapper.set_active(not (clock.pause_requested or stop.is_set()))
                root.update()
                overlay.sample_keys()
            time.sleep(.006 if root else .025)
        if status=="done" and overlay and overlay.judge:
            reason=overlay.judge.summary()
        if overlay and overlay.failure:
            reason=overlay.failure
    except Exception as exc:
        reason=str(exc)
    finally:
        stop.set()
        if mapper:
            try:
                mapper.close()
            except OSError as exc:
                status,reason="error",str(exc)
        if thread:
            thread.join()
        if root:
            root.destroy()
        while updates.full():
            try:
                updates.get(timeout=.1)
            except queue.Empty:
                break
        updates.put((status,clock.now()-clock.origin if clock.origin else 0,reason))


class Game:
    def __init__(self):
        self.process=None
        self.state=("stopped",0,"")

    def start(self,score,speed,offset,mode,kind,keys,keyword,instrument=None,lang="zh"):
        self.stop()
        keys=validate_keys(keys)
        instrument=keys if instrument is None else validate_keys(instrument)
        if not keyword.strip() or mode not in ("auto","manual") or not .25<=speed<=2 or not 0<=offset<score.duration:
            raise ValueError("请检查演奏设置和起播位置")
        timeline,duration=make_timeline(score,instrument if mode=="auto" else keys,speed,separate_repeats=mode=="auto")
        _,spans=timeline_from(timeline,offset/speed)
        if not spans:
            raise ValueError("当前位置之后没有音符")
        self.signal=mp.Event()
        self.queue=mp.Queue(8)
        self.state=("playing",-3,"")
        self.process=mp.Process(target=worker,args=(self.signal,self.queue,spans,duration-offset/speed,keys,mode,kind,keyword.strip(),instrument,lang),daemon=True)
        self.process.start()

    def poll(self):
        if self.process:
            dead=not self.process.is_alive()
            try:
                while True:
                    self.state=self.queue.get_nowait()
            except queue.Empty:
                pass
            if dead:
                if self.state[0] in ("playing","paused"):
                    self.state=("error",self.state[1],"游戏演奏进程退出，请检查运行环境。")
                self.stop()
        return self.state

    def stop(self):
        if self.process:
            self.signal.set()
            deadline=time.monotonic()+3
            while self.process.is_alive() and time.monotonic()<deadline:
                try:
                    self.queue.get(timeout=.05)
                except queue.Empty:
                    pass
            self.process.join(timeout=.1)
            if self.process.is_alive():
                raise RuntimeError("正在退出上一次演奏，请稍后重试")
            self.process.close()
            self.queue.close()
            self.process=None
