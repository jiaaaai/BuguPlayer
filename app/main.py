"""布谷播放器 BuguPlayer • Windows desktop entry point."""
import multiprocessing as mp
if __name__=="__main__":
    mp.freeze_support()

import re
import json
import threading
import traceback
import webview

from catalog import Catalog, content
from game import Game
from imports import Imports
from bugu_export import convert, save_json
from language import message
from library import RES, HOME, SOURCE
from score_editor import ScoreDraft


def html():
    def ui(name):
        return (RES/"ui"/name).read_text("utf8")
    head="""<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'">
    <title>布谷播放器 · BuguPlayer</title><style>"""
    scripts=ui("lucide.min.js")+"\n;(()=>{\n"+ui("design.js")+"\n"+ui("language.js")+"\n"+ui("player.js")+"\n"+ui("controls.js")+"\n})();"
    return head+ui("style.css")+ui("desktop.css")+ui("upgrade.css")+"</style></head><body>"+ui("body.html")+"<script>\n"+scripts+"\n</script></body></html>"


class Api:
    def __init__(self,folder=SOURCE):
        self._catalog=Catalog(folder)
        self._imports=Imports(self._catalog)
        self._lang=self._catalog.settings().get("lang","zh")
        self._lock=threading.RLock()
        self._game=Game()
        self._closing=False

    def request(self,cmd,args):
        try:
            with self._lock:
                if self._closing:
                    raise RuntimeError("播放器已关闭")
                return {"value":self._run(cmd,args)}
        except Exception as exc:
            return {"error":message(str(exc) or "操作失败",self._lang)}

    def _run(self,cmd,args):
        c=self._catalog
        if cmd=="library":
            result=c.scan()
            result["errors"]=[message(e,self._lang) for e in result["errors"]]
            return result
        if cmd=="preferences":
            return c.settings()
        if cmd=="persist":
            c.save_settings(args)
            self._lang=args.get('lang','zh')
        elif cmd=="prepare":
            return self._imports.prepare(args)
        elif cmd=="commit":
            return self._imports.commit(args)
        elif cmd=="score":
            return content(ScoreDraft(c.scores[args]).score)
        elif cmd=="details":
            c.details(*args)
        elif cmd=="remove":
            c.remove(args)
        elif cmd=="begin":
            view=c.begin(args)
            if not args and self._lang=="en":
                from dataclasses import replace
                c.draft.score=c.draft.original=replace(c.draft.score,title="New score")
                view=c.view()
            return view
        elif cmd=='discard':
            c.draft=None
        elif cmd=="edit":
            return c.change(*args)
        elif cmd=="save":
            return c.save(args)
        elif cmd=="import":
            paths=webview.windows[0].create_file_dialog(webview.FileDialog.OPEN,allow_multiple=True,
                  file_types=(("Scores" if self._lang=="en" else "曲谱")+" (*.txt;*.mid;*.midi;*.json)",))
            if not paths:
                return None
            result=self._imports.select(paths)
            result["errors"]=[message(e,self._lang) for e in result["errors"]]
            return result
        elif cmd in ("exportBugu","copyBugu"):
            data,ms=convert(c.scores[args])
            if cmd=="copyBugu":
                return dict(text=json.dumps(data,ensure_ascii=False,indent=2),ms=ms)
            name=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",data["title"]).strip(" .") or "score"
            path=webview.windows[0].create_file_dialog(webview.FileDialog.SAVE,save_filename=name+".json",
                                                      file_types=("Bugu Tunes (*.json)",))
            if path:
                save_json(path if isinstance(path,str) else path[0],c.folder,data)
                return dict(ms=ms)
        elif cmd=="export":
            name=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",c.scores[args].title).strip(" .")[:90]
            path=webview.windows[0].create_file_dialog(webview.FileDialog.SAVE,save_filename=name+".txt",
                                                     file_types=(("Score" if self._lang=="en" else "数字简谱")+" (*.txt)",))
            if path:
                c.export(args,path if isinstance(path,str) else path[0])
                return True
        elif cmd=="game":
            self._game.start(c.scores[args[0]],*args[1:],lang=self._lang)
        elif cmd=="poll":
            state,t,why=self._game.poll()
            return state,t,message(why,self._lang)
        elif cmd=="stop":
            self._game.stop()

    def _close(self):
        with self._lock:
            self._closing=True
            self._game.stop()


def start():
    api=Api()
    window=webview.create_window("布谷播放器 · BuguPlayer",html=html(),js_api=api,
        width=1130,height=798,min_size=(820,620),background_color="#121619",text_select=False)
    def closing():
        if api._catalog.draft and api._catalog.draft.dirty and not window.create_confirmation_dialog(
                "BuguPlayer",message("有未保存的曲谱改动，确定放弃并退出吗？",api._lang)):
            return False
        api._close()
    window.events.closing+=closing
    window.events.closed+=api._close
    webview.settings["ALLOW_DOWNLOADS"]=False
    webview.start(gui="edgechromium",private_mode=True,debug=False,icon=str(RES/"bugu.ico"))


if __name__=="__main__":
    try:
        start()
    except Exception:
        import ctypes
        try:
            (HOME/"startup-error.log").write_text(traceback.format_exc(),encoding="utf8")
        finally:
            ctypes.windll.user32.MessageBoxW(0,"启动失败。请将整个目录解压到可写位置，检查 WebView2 运行时和 startup-error.log。","布谷播放器",16)
