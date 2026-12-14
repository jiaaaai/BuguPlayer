"""Strings shown by native windows. Each game worker has its own locale."""
import re

active="zh"
EN={
 "无法启用乐器按键映射":"Could not start instrument key mapping.",
 "请保存为 JSON 文件":"Save as a JSON file.",
 "请将曲名缩短到 80 个字符以内":"Shorten the title to 80 characters or less.",
 "谱面超过布谷小调的 20000 字符限制，请分段导出":"This score exceeds the 20,000-character limit. Export shorter sections.",
 "音符过密，无法保留所有起音":"Notes are too close together to preserve every attack.",
 "曲谱过长或为空，无法导出":"This score is too long or empty.",

 "轨道宽":"Lane width","中心间距":"Spacing","判定线位置":"Hit line","下落高度":"Height",
 "下落速度":"Speed","透明度":"Transparency","提示提前":"Lead time",
 "轨道布局   /   已暂停":"Layout   /   Paused","上移面板":"Move up","下移面板":"Move down",
 "恢复默认":"Reset","取消":"Cancel","保存  F8":"Save  F8",
 "拖动各条音轨对齐按键   ·   提示提前只影响按谱显示   ·   F8 保存并退出":"Drag lanes to align keys. Lead time only shifts the guide. F8 saves and exits.",
 "保存失败，请检查目录权限，或取消修改":"Save failed. Check folder permissions or cancel.",
 "手动演奏":"Manual","已暂停":"Paused","准备":"Ready",
 "有未保存的曲谱改动，确定放弃并退出吗？":"Discard unsaved changes and quit?",
 "请粘贴布谷小调的 HTTPS 歌曲链接":"Paste an HTTPS song link from Bugu Tunes.",
 "无法连接布谷小调，请检查网络后重试":"Could not reach Bugu Tunes. Check your connection and try again.",
 "布谷小调请求失败":"Bugu Tunes request failed",
 "网站返回的数据格式不受支持":"The site returned an unsupported format.",
 "找不到这首公开曲谱，请检查链接":"Public song not found. Check the link.",
 "仅支持七键竖笛曲谱":"Only seven-key recorder scores are supported.",
 "预览已失效，请重新解析":"Preview expired. Load the score again.",
 "MIDI 中没有可演奏的旋律":"No playable non-drum MIDI tracks were found.",
 "曲谱文件超过 8 MB":"This score exceeds 8 MB.",
 "布谷琴谱格式无效":"Invalid Bugu score format.",
 "曲谱为空或过长":"The score is empty or too long.",
 "游戏窗口已失焦，演奏停止。":"Playback stopped because the game lost focus.",
 "已按 Esc 停止。":"Playback stopped with Esc.",
 "当前位置之后没有音符":"No notes remain. Choose an earlier position.",
 "请检查演奏设置和起播位置":"Check the playback settings and start position.",
 "正在退出上一次演奏，请稍后重试":"Waiting for the previous session to close. Try again shortly.",
 "游戏演奏进程退出，请检查运行环境。":"Game playback exited unexpectedly.",
 "音符超出范围":"Note out of range.",
 "请输入 1 到 120 个字的曲名":"Enter a title with 1–120 characters.",
 "曲名应为单行文字。":"Enter a single-line title.",
 "拍号过长":"Time signature too long.",
 "速度范围为 1 到 999 BPM":"Tempo must be between 1 and 999 BPM.",
 "BPM 应在 1 到 999 之间":"Tempo must be between 1 and 999 BPM.",
 "BPM 应为正数。":"Enter a positive BPM.",
 "这里已有音符，请留出足够的空位。":"This space is occupied. Move the note further away.",
 "原曲谱已经在其他地方修改，请另存为新曲。":"The file changed outside BuguPlayer. Save a copy.",
 "文件已更改，请刷新曲库":"File changed. Refresh the library.",
 "请导出到曲库以外的文件夹，库内请使用另存":"Export outside the library, or save a copy in the editor.",
 "请保存为 TXT 文件":"Save as a TXT file.",
 "演奏结束。":"Playback finished.","已停止。":"Stopped.",
 "TXT 曲名不能包含带前置空格的注释符号（# 或 //）。":"Remove the space before # or // in the title.",
 "七个音的键位不能重复。":"Use seven distinct keys.",
 "请输入游戏窗口标题关键字":"Enter part of the game window title.",
 "音符时值或位置无效。":"Invalid duration or position.",
 "启动失败":"Launch failed"
}


def tr(text):
    return EN.get(text,text) if active=="en" else text


def message(text,lang):
    if lang!="en" or not text:
        return text
    if " · " in text:
        name,reason=text.split(" · ",1)
        return name+" · "+message(reason,lang)
    if text.startswith("演奏取消。"):
        return "Playback cancelled. The foreground window did not match the game title."
    if text.startswith("Windows 拒绝"):
        return "Windows rejected keyboard input. Check that the game and player use the same permissions."
    if text.startswith("布谷小调请求失败"):
        return EN["布谷小调请求失败"]+text.split("失败",1)[1]
    if text in EN:
        return EN[text]
    if re.search(r"[\u4e00-\u9fff]",text):
        line=re.search(r"第 (\d+) 行",text)
        if line:
            return f"Invalid score at line {line[1]}. Check the notation."
        if "MIDI" in text:
            return "Invalid or unsupported MIDI data."
        if "JSON" in text:
            return "Invalid or unsupported JSON score."
        if "显示失败" in text:
            return "Guide unavailable. Playback stopped."
        return "Operation failed. Check the file format, settings and folder permissions."
    return text

