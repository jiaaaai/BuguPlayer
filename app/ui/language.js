let lang='zh';
const english={
 '我按的键':'My keys','游戏乐器键位':'In-game instrument keys','已保存键位':'Keys saved',
 '每排需要七个不同的字母或数字':'Each row needs seven unique letters or digits.',
 '点击格子后按字母或数字。下排填游戏内实际键位。手动演奏时，上排按键会转发到对应的下排键位。自动演奏只用下排。':'Click a cell and press a letter or digit. Match the lower row to the game. Manual maps top to bottom. Auto uses the lower row.',
 '使用教程':'Quick guide','不再显示':'Don’t show on startup','开始使用':'Get started',
 '本地笛声 · 练习与改谱':'Local flute · Practice and edit',
 '不用打开游戏。选曲后按空格播放或暂停，拖动进度条反复练习。':'No game needed. Space plays or pauses. Drag the bar to replay a part.',
 '在「曲谱编辑」里调整音高和时长，随时试听改动，不会向游戏发送按键。':'Edit and preview notes in Score editor. No keys are sent to the game.',
 '游戏演奏 · 使用游戏内乐器':'Game · Play the in-game instrument',
 '手动演奏 · 本地和游戏都支持':'Manual · Practice locally or play in game',
 '点击「导入曲谱」可打开本地文件，或粘贴布谷小调歌曲链接。':'Use Import to open local files or paste a Bugu Tunes song link.',
 '选择下落式或七行谱，音符碰线时按键，长条结束时松开。':'In Falling notes or Piano roll, press at the line and hold to the end.',
 '点击下方按键试听，键位可在设置中修改。':'Click a key to hear it. Change key bindings in Settings.',
 '本地笛声已静音，可在底部调节音量。':'Local audio is muted. Adjust the volume in the bottom bar.',
 '打开游戏乐器，在右下角切到「游戏演奏」。点击播放后，3 秒内切回游戏。':'Open the instrument. Select Game at the bottom right, press Play and switch back to the game within 3 seconds.',
 '自动演奏按谱发键。手动演奏由你按键，可在设置里映射到游戏键位。':'Auto plays the score. In Manual, map your keys to the game in Settings.',
 '暂停或继续':'Pause / resume','停止演奏':'Stop playback','显示或隐藏提示':'Show / hide guide',

 '导航':'Navigation','布谷播放器':'BuguPlayer','布谷播放器 公开版':'BuguPlayer',
 '我的曲库':'Library','我的收藏':'Favorites','最近播放':'Recently played','曲谱编辑':'Score editor','快捷键':'Shortcuts','设置':'Settings',
 '搜索曲名或文件':'Search songs or files','导入曲谱':'Import','当前曲目':'Now selected','演奏方式':'Play mode',
 '自动演奏':'Auto','手动演奏':'Manual','下落式':'Falling notes','七行谱':'Piano roll','网格':'Grid','三连音':'Triplets','＋小节':'+ Bar',
 '保存':'Save','新建':'New','撤销':'Undo','重做':'Redo','布局':'Layout','选曲':'Browse','演奏指引':'Guide','从头开始':'Restart',
 '播放器':'Player','上一首':'Previous','下一首':'Next','播放':'Play','停止':'Stop','暂停':'Pause','播放位置':'Position',
 '播放速度':'Speed','演奏输出':'Output','本地笛声':'Local flute','游戏演奏':'Game','刷新曲库':'Refresh library',
 '曲目':'Title','时长':'Duration','取消收藏':'Remove from favorites','收藏':'Favorite','修改曲名和速度':'Edit title and tempo','修改曲名和 BPM':'Edit title and BPM',
 '没有匹配的曲目':'No matching songs','导入曲谱，或打开曲谱编辑新建一首':'Import a score or create one in the editor.',
 '点击曲目旁的爱心即可收藏':'Select the heart beside a song to add it here.','播放过的曲目会显示在这里':'Songs you play appear here.',
 '固定时间码':'Fixed timing','点击添加 · 拖动移音或拉长右缘 · 右键删除 · 后续自动顺移':'Click to add · Drag to move or resize · Right-click to delete · Ripple on',
 '音符经过竖线时按键':'Play when the note reaches the vertical line.','音符到达判定线时按键':'Play when the note reaches the line.',
 '还没有曲谱':'No scores yet','导入文件或新建曲谱':'Import a file or create a score','部分文件未载入':'Some files could not be loaded',
 '本地试听':'Preview','尚未保存':'Unsaved','准备切换到游戏':'Switch to the game','正在播放':'Now playing','已暂停':'Paused','演奏结束':'Finished',
 '游戏已暂停 · F9 继续':'Game paused · F9 to resume','请切到游戏 · ':'Switch to the game · ',' 秒':' s',
 '游戏演奏 · F9 暂停 · Esc 停止':'Game · F9 Pause · Esc Stop',
 '点击播放后有 3 秒切到游戏。窗口失焦会停止演奏。':'After pressing Play, switch to the game within 3 seconds. Leaving the game stops playback.',
 '确定':'OK','关闭':'Close','取消':'Cancel','知道了':'Got it','曲名':'Title','拍号':'Time signature','请填写拍号，例如 4/4':'Enter a time signature, e.g. 4/4.',
 '曲目信息':'Song details','恢复原值':'Restore','导出 TXT':'Export TXT','移出曲库':'Remove from library','已导出数字简谱':'Exported TXT score',
 '》会移到 source 下的 .trash 文件夹。':'” will be moved to source/.trash.','《':'“','移出':'Remove',
 '演奏设置':'Settings','七键映射':'Key mapping','恢复默认':'Reset','游戏窗口标题关键字':'Game window title contains',
 '默认在本地播放。选择游戏演奏后，点击播放并在 3 秒内切换到目标窗口。自动演奏会发送按键，请遵守游戏规则。':'Local audio is the default. For game output, press Play and switch to the game within 3 seconds. Auto sends keystrokes. Follow the game rules.',
 '请选择七个不同的英文字母或数字':'Choose seven different letters or digits.','请填写游戏窗口标题关键字':'Enter part of the game window title.',
 '演奏提示':'Guide settings','本地谱面速度':'Local scroll speed','本地提示提前量':'Local guide lead time',
 '在游戏下落谱中按 F8 可拖动音轨、调整宽度、透明度和显示时间。七行谱共用游戏速度、透明度和时间偏移。':'In the game, press F8 in Falling notes to move lanes or adjust width, opacity and timing. Piano roll shares the game speed, opacity and timing.',
 '恢复本地默认值':'Restore defaults','应用':'Apply','放弃改动？':'Discard changes?','当前曲谱尚未保存，离开后将丢失这些修改。':'Leaving the editor will discard your unsaved changes.',
 '放弃并继续':'Discard and continue','保存曲谱':'Save score','保存方式':'Save options','另存为新曲':'Save a copy','覆盖当前曲谱':'Replace current score',
 '将以数字简谱 TXT 保存到曲库。':'A TXT score will be added to your library.','已保存到曲库':'Saved to library',
 '导入结果':'Import results','曲库已刷新':'Library refreshed','当前列表为空':'This list is empty',
 '正在打开曲库…':'Loading library…','曲库加载失败':'Library unavailable','无法打开曲库':'Could not load library',
 '请检查文件夹读写权限及曲谱信息文件。':'Check folder permissions and the library metadata.',
 '静音':'Mute','取消静音':'Unmute','本地音量':'Flute volume','语言':'Language','从本地导入':'Local files','从布谷小调导入':'Bugu Tunes link',
 '歌曲链接':'Song URL','解析曲谱':'Load score','正在解析…':'Loading…','导入这首歌':'Add to library','已在曲库中':'Already in library',
 '试听':'Preview','结束试听':'Stop preview','导入预览':'Import preview','轨道与通道':'Track and channel','推荐':'Suggested','轨道':'Track','通道':'Ch',
 '智能七音改编':'Smart seven-note arrangement','原始八度折叠':'Octave folding','改编方式':'Arrangement','跳过':'Skip',
 '空格　播放或暂停本地演奏\nEsc　停止演奏或关闭弹窗\nCtrl + F　搜索曲库\n\n游戏内\nF7　显示或隐藏手动提示\nF8　编辑或保存下落谱布局\nF9　暂停或继续演奏\n\n编辑曲谱\n滚轮　移动时间轴　·　Ctrl + 滚轮缩放\nShift + 单击　定位播放\n右键　删除音符\nCtrl + Z / Y　撤销 / 重做\nCtrl + S　保存':
 'Space   Play / pause locally\nEsc   Stop or close dialog\nCtrl + F   Search library\n\nIn game\nF7   Toggle manual guide\nF8   Edit / save falling lanes\nF9   Pause / resume\n\nScore editor\nScroll   Move timeline · Ctrl + scroll to zoom\nShift + click   Seek\nRight-click   Delete note\nCtrl + Z / Y   Undo / redo\nCtrl + S   Save'
};
const T=key=>lang==='en'?(english[key]??key):key;
const staticLabels=[];
function initLabels(){
 for(const node of [root,...all('*')]){
  for(const attr of ['aria-label','title','placeholder']){
   const value=node.getAttribute(attr);
   if(english[value])staticLabels.push(()=>node.setAttribute(attr,T(value)))
  }
  for(const child of node.childNodes){
   const value=child.nodeType===3?child.data.trim():'';
   if(english[value])staticLabels.push(()=>child.data=T(value))
  }
 }
}
function setLanguage(code){
 lang=code==='en'?'en':'zh';
 document.documentElement.lang=root.lang=lang==='en'?'en':'zh-CN';
 for(const apply of staticLabels)apply();
 action('play').dataset.symbol='';
}

