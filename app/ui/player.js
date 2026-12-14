// UI state uses score seconds. Only transport and game workers apply the rate.
let songs=[],selected=-1,tab='all',mode='auto',kind='fall',board=false,sort='',direction=1;
let recent=[],fav=new Set(),keys='ASDFJKL',gameKeys='ASDFJKL',keyword='星布谷地',volume=.65,zoom=1,advance=0;
let pos=0,playing=false,game=false,toastTimer,notes=[],draft=null,pending=false,epoch=0;
const empty={get name(){return T('还没有曲谱')},len:0,bpm:'—',art:0,notes:[]};
const cur=()=>songs[selected]||empty,editor=()=>tab==='edit',manual=()=>mode==='manual'&&!editor(),roll=()=>editor()||kind==='roll';
const current=()=>editor()&&draft?{...draft,art:cur().art}:cur();
const rate=()=>Number(el('rate').value);
const shade=q('.shade'),box=q('.box'),held=new Map(),canvas=el('board');
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const colors=['#63ecd0','#7bd6fb','#ada6ff','#ef9ed7','#ffbc8b','#eddb80','#8be59e'];
const degrees=['do','re','mi','fa','sol','la','ti'];
async function call(cmd,args=null){
 const r=await window.pywebview.api.request(cmd,args);
 if(r.error)throw Error(r.error);
 return r.value
}
function error(e){
 const msg=e.message||String(e);
 if(!shade.hidden&&q('.err'))q('.err').textContent=msg;else notify(msg);
}
window.onunhandledrejection=e=>error(e.reason);
window.onerror=(m,f,n)=>error(m+' · '+n);
let hideGuide=false,guideAfterNotice=false;
let writes=Promise.resolve();
function persist(overrides=null){
 const cfg={fav:[...fav].map(i=>songs[i]?.file).filter(Boolean),recent:recent.map(i=>songs[i]?.file).filter(Boolean),
            keys,gameKeys,keyword,volume,muted,lang,kind,zoom,advance,hideGuide,selected:cur().file,...overrides};
 const write=writes.then(()=>call('persist',cfg));
 writes=write.catch(e=>{if(!overrides)error(e)});
 return overrides?write:writes
}
const covers=new Map();
function paintCovers(){
 all('[data-art]').forEach(c=>{
  if(!c.clientWidth)return;
  let k=Number(c.dataset.art);
  if(!covers.has(k)){landscape(c,k,true);covers.set(k,c)}
  else{let src=covers.get(k);c.width=src.width;c.height=src.height;c.getContext('2d').drawImage(src,0,0)}
 })
}
async function reload(prefer){
 await writes;
 const cfg=await call('preferences'),r=await call('library');
 songs=r.songs.map((s,id)=>({...s,id}));
 const find=file=>songs.findIndex(s=>s.file===file);
 fav=new Set((cfg.fav||[]).map(find).filter(i=>i>=0));
 recent=(cfg.recent||[]).map(find).filter(i=>i>=0);
 hideGuide=cfg.hideGuide===true;
 muted=!!cfg.muted;setLanguage(cfg.lang);
 keys=cfg.keys||keys;gameKeys=cfg.gameKeys||'ASDFJKL';keyword=cfg.keyword||keyword;volume=cfg.volume??volume;
 kind=cfg.kind==='roll'?'roll':'fall';zoom=cfg.zoom||1;advance=cfg.advance||0;
 selected=find(prefer||cfg.selected);if(selected<0&&songs.length)selected=0;
 pos=0;notes=cur().file?(await call('score',cur().file)).notes:[];
 board=manual()&&!!notes.length;
 refresh();
 if(r.errors.length)report(T('部分文件未载入'),r.errors.join('\n'))
}
function updatePlay(){
 const play=action('play');
 const symbol=playing?(game?'square':'pause'):'play';
 if(play.dataset.symbol!==symbol){
   play.dataset.symbol=symbol;play.innerHTML=icon(symbol);
   play.setAttribute('aria-label',playing?(game?T('停止'):T('暂停')):T('播放'));icons()
 }
 play.disabled=!notes.length;
 for(const n of ['prev','next'])action(n).disabled=editor()||!songs.length;
 el('out').disabled=editor();
 if(editor()&&el('out').selectedIndex){el('out').selectedIndex=0}
 const device=q('.device');
 if(device.dataset.output!==el('out').value){
   device.dataset.output=el('out').value;
   device.firstElementChild.outerHTML=icon(el('out').selectedIndex?'gamepad-2':'headphones');icons()
 }
 reflectVolume();
 el('seek').disabled=!current().len;
 action('manual').disabled=!songs.length;
 el('query').disabled=editor();
 q('.scene').classList.toggle('editing',editor());
 const label=editor()?(playing?T('本地试听'):draft?.dirty?T('尚未保存'):T('曲谱编辑')):playing?(game?T('准备切换到游戏'):manual()?T('手动演奏'):T('正在播放')):pos>0?T('已暂停'):T('当前曲目');
 el('status').textContent=label;
 if(editor()){
  action('undo').disabled=!draft.undo;action('redo').disabled=!draft.redo;
  action('save').disabled=!notes.length
 }
}
async function choose(id){
 if(!songs[id]||editor())return;
 pause();const seq=++epoch;
 const data=await call('score',songs[id].file);
 if(seq!==epoch)return;
 if(id!==selected)pos=0;
 selected=id;notes=data.notes;board=manual();refresh();persist()
}

// Web Audio schedules actual note boundaries ahead of the UI's animation frames.
let audio,master,waveform,timer,raf,base,startAt,runningRate,nextNote,lastPaint;
const voices=new Set();
function initAudio(){
 if(!audio){
  audio=new AudioContext({latencyHint:'interactive'});
  master=audio.createGain();master.connect(audio.destination);master.gain.value=muted?0:volume;
  waveform=audio.createPeriodicWave(new Float32Array(6),new Float32Array([0,1,.115,.065,.019,.01]))
 }
 return audio.resume()
}
function voice(d,t,end){
 const osc=audio.createOscillator(),g=audio.createGain();
 osc.setPeriodicWave(waveform);osc.frequency.value=523.251*2**([0,2,4,5,7,9,11][d-1]/12);
 osc.connect(g).connect(master);
 const a=g.gain,len=end-t;
 a.setValueAtTime(0,t);a.linearRampToValueAtTime(.19,t+Math.min(.012,len*.3));
 a.linearRampToValueAtTime(.15,t+Math.min(.085,len*.58));
 a.setValueAtTime(.15,end-Math.min(.035,len*.3));a.linearRampToValueAtTime(0,end);
 const v={osc,g,t};voices.add(v);
 osc.onended=()=>{osc.disconnect();g.disconnect();voices.delete(v)};
 osc.start(t);osc.stop(end+.002);return v
}
function silence(v){
 if(!v||!voices.has(v))return;
 const t=audio.currentTime;
 v.g.gain.cancelScheduledValues(t);
 v.g.gain.setValueAtTime(t<v.t?0:v.g.gain.value,t);
 v.g.gain.linearRampToValueAtTime(0,t+.012);v.osc.stop(t+.013);voices.delete(v)
}
function releaseKeys(){for(const v of held.values())silence(v);held.clear()}
function schedule(){
 if(!playing||game||manual())return;
 const now=audio.currentTime;
 while(nextNote<notes.length){
  let [a,b,d]=notes[nextNote];
  const t=startAt+(Math.max(base,a)-base)/runningRate,end=startAt+(b-base)/runningRate;
  if(t>now+(document.hidden?1.6:.32))return;
  nextNote++;
  if(end>now+.002)voice(d,Math.max(now,t),end);
 }
}
function pause(){
 ++epoch;
 if(game){call('stop').catch(error);game=false}
 playing=false;cancelAnimationFrame(raf);clearInterval(timer);releaseKeys();
 for(const v of voices)silence(v);
 updatePlay();drawBoard()
}
function step(){
 if(!playing||game)return;
 const t=audio.currentTime;
 pos=clamp(base+(t-startAt)*runningRate,base,current().len);
 if(t>=lastPaint+.033){updateTime();lastPaint=t}
 if(board)drawBoard(base+(t-startAt)*runningRate);
 if(pos>=current().len){finished();return}
 raf=requestAnimationFrame(step)
}
function finished(){pause();pos=0;updateTime();updatePlay();drawBoard();el('status').textContent=T('演奏结束')}
function remember(){
 if(editor())return;
 recent=[selected,...recent.filter(i=>i!==selected)].slice(0,60);persist();
 if(tab==='recent'&&!board)drawList()
}
async function play(){
 if(playing){pause();return}
 if(!notes.length)return;
 if(pos>=current().len-.0001)pos=0;
 if(manual()&&!board){board=true;refresh()}
 const seq=++epoch;
 base=pos;runningRate=rate();
 game=!editor()&&el('out').selectedIndex===1;
 playing=true;updatePlay();
 try{
  if(game){
   await call('game',[cur().file,runningRate,base,mode,kind,keys,keyword,gameKeys]);
   if(seq!==epoch)return;
   poll(seq);return
  }
  await initAudio();if(seq!==epoch)return;
  startAt=audio.currentTime+(manual()?1.25:.04);lastPaint=-1;
  nextNote=notes.findIndex(n=>n[1]>base);if(nextNote<0)nextNote=notes.length;
  schedule();timer=setInterval(()=>{schedule();if(document.hidden){cancelAnimationFrame(raf);step()}},48);step();remember()
 }catch(e){if(seq===epoch)pause();throw e}
}
async function poll(seq){
 let logged=false;
 try{
  while(seq===epoch&&game){
   const [state,t,why]=await call('poll');
   if(seq!==epoch)return;
   if(t>=0&&!logged){remember();logged=true}
   pos=clamp(base+Math.max(0,t)*runningRate,0,cur().len);updateTime();drawBoard(base+t*runningRate);
   if(state==='done'){
    finished();
    if(manual() && !roll() && why)el('status').textContent=why;
    return
   }
   if(!['playing','paused'].includes(state)){pause();notify(why);return}
   el('status').textContent=state==='paused'?T('游戏已暂停 · F9 继续'):t<0?T('请切到游戏 · ')+Math.ceil(-t)+T(' 秒'):T('游戏演奏 · F9 暂停 · Esc 停止');
   await new Promise(r=>setTimeout(r,85))
  }
 }catch(e){if(seq===epoch)pause();throw e}
}
function seek(n){
 if(playing)pause();
 pos=clamp(n,0,current().len);updateTime();drawBoard();updatePlay()
}
let resumeSeek=false;
el('seek').oninput=e=>{if(playing&&!game)resumeSeek=true;seek(+e.target.value)};
el('seek').onchange=()=>{if(resumeSeek){resumeSeek=false;play()}};
el('rate').onchange=()=>{if(playing){let local=!game;pause();if(local)play()}el('rate').blur()};
el('out').onchange=()=>{
 resumeSeek=false;
 pause();
 el('out').blur();
 if(el('out').selectedIndex===1){
  seek(0);
  notify(T('点击播放后有 3 秒切到游戏。窗口失焦会停止演奏。'))
 }
};
el('query').oninput=()=>{board=false;el('practice').hidden=true;el('list').hidden=false;el('list').scrollTop=0;drawList()};

// Both guides read the same note times. Editor grid is independent of playback speed.
let view,drag=null;
function drawBoard(clock=pos){
 if(!board)return;
 const size=surface(canvas);if(!size)return;
 const [c,w,h]=size,hz=roll(),ed=editor(),s=current();
 let t=clock+(ed?0:advance/1000*rate());
 const beat=60/(Number(s.bpm)||120),unit=beat/+el('snap').value;
 const line=hz?Math.max(63,w*(ed?.16:.23)):h-40;
 const px=ed?clamp(105/beat,65,500)*zoom:hz?(w-line)/3.5*zoom/rate():line/2.15*zoom/rate();
 const lane=hz?h/7:w/7;
 const X=a=>line+(a-t)*px;
 const paint=(x,y,b,d,r,color)=>{c.fillStyle=color;c.beginPath();c.roundRect(x,y,Math.max(1,b),Math.max(1,d),r);c.fill()};
 const label=(v,x,y,color='#c3d6db',font='bold 13px Segoe UI')=>{c.font=font;c.textAlign='center';c.textBaseline='middle';c.fillStyle=color;c.fillText(v,x,y)};
 view={w,h,px,line,unit,lane,t};
 for(let i=0;i<7;i++){
  const on=held.has(keys[i]);
  const shade=on?colors[i]+'45':i%2?'#151f26':'#10181f';
  if(hz)paint(0,(6-i)*lane,w,lane-1,0,shade);else paint(i*lane+1,0,lane-2,h,0,shade)
 }
 const left=hz?t-line/px:t, right=t+(hz?w-line:line)/px;
 const grid=ed?unit:beat;
 const beatsPerBar=s.meter.split('/').map(Number);
 const bar=beat*beatsPerBar[0]*4/beatsPerBar[1];
 if(px*grid>=4)for(let i=Math.max(0,Math.floor(left/grid));i*grid<right;i++){
  const a=i*grid,g=Math.abs(a/bar-Math.round(a/bar))<.001?'#4b6874':'#27343e';
  if(hz)paint(X(a),0,1,h,0,g);else paint(0,line-(a-t)*px,w,1,0,g)
 }
 if(ed&&X(s.len)<w)paint(X(s.len),0,w-X(s.len),h,0,'#0005');
 for(let i=0;i<notes.length;i++){
  const [a,b,d]=notes[i];if(b<left)continue;if(a>right)break;
  const k=d-1,hi=a<=t&&b>t;
  let color=colors[k];
  if(i&&notes[i-1][2]===d&&notes[i-1][1]>=a-.2)color=i%2?color+'b0':color;
  if(hz){
   let x=X(a),y=(6-k)*lane+3,l=Math.max(4,(b-a)*px-3);
   paint(x,y,l,lane-6,5,hi&&!ed?'#f2fffa':color);
   if(l>14)label(keys[k],x+l/2,y+lane/2-3,'#11232a');
   if(ed&&l>10)paint(x+l-5,y+5,2,lane-16,1,'#102d3455')
  }else if(b>t){
   let x=k*lane+lane*.15,bottom=Math.min(line,line+(t-a)*px),y=Math.min(bottom-5,line+(t-b)*px+4);
   paint(x,y,lane*.7,bottom-y,6,hi?'#f2fffa':color);
   if(bottom-y>=15)label(keys[k],x+lane*.35,bottom-9,'#142129')
  }
 }
 if(drag&&drag.preview){
   const [a,b,d]=drag.preview;paint(X(a),(7-d)*lane+2,(b-a)*px-1,lane-4,5,'#ffffffad')
 }
 if(hz){paint(0,0,44,h,0,'#17252c');paint(line,0,2,h,0,'#fbffed')}
 else{paint(0,line,w,h-line,0,'#17252c');paint(0,line,w,2,0,'#fbffed')}
 for(let i=0;i<7;i++)label(keys[i],hz?22:(i+.5)*lane,hz?(6.5-i)*lane:line+21,held.has(keys[i])?'white':colors[i],'bold 16px Segoe UI');
}
function point(e){
 const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,{lane,t,line,px,unit}=view;
 const a=t+(x-line)/px;
 return {x,y,a,d:clamp(7-Math.floor(y/lane),1,7),snap:Math.max(0,Math.round(a/unit)*unit)}
}
function hit(p){return notes.findIndex(n=>n[2]===p.d&&n[0]<=p.a&&n[1]>p.a)}
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{
 if(!editor()){if(roll())seek(point(e).a);return}
 if(pending)return;
 pause();const p=point(e),i=hit(p);
 if(e.button===2){if(i>=0)change('delete',i);return}
 if(p.x<44)return;
 if(e.shiftKey){seek(p.a);return}
 const n=notes[i];
 drag={i,n,p,resize:n&&(n[1]-p.a)*view.px<8};
 canvas.setPointerCapture(e.pointerId)
};
canvas.onpointermove=e=>{
 if(!editor()||!view)return;
 const p=point(e),n=notes[hit(p)];
 canvas.style.cursor=n?(n[1]-p.a)*view.px<8?'ew-resize':'grab':'crosshair';
 if(!drag)return;
 const {n:old,p:origin,resize}=drag,u=view.unit;
 let a=origin.snap,b=Math.max(a+u,p.snap);
 if(old){
  const delta=Math.round((p.a-origin.a)/u)*u;
  a=resize?old[0]:Math.max(0,old[0]+delta);
  b=resize?Math.max(a+u,old[1]+delta):a+old[1]-old[0]
 }
 drag.preview=[a,b,resize?old[2]:p.d];drawBoard()
};
canvas.onpointercancel=()=>{drag=null;drawBoard()};
canvas.onpointerup=e=>{
 if(!drag)return;
 const {i,n,p,preview}=drag;drag=null;drawBoard();
 const note=preview||n||[p.snap,p.snap+view.unit,p.d];
 if(n&&n.every((v,j)=>Math.abs(v-note[j])<1e-7)){seek(n[0]);return}
 change('put',{index:i<0?null:i,note})
};
canvas.onwheel=e=>{
 if(!roll())return;
 e.preventDefault();
 if(e.ctrlKey){zoom=clamp(zoom*Math.exp(-e.deltaY*.002),.5,3);drawBoard()}
 else seek(pos+Math.sign(e.deltaY||e.deltaX)*view.unit*2)
};
el('snap').onchange=()=>{drawBoard();el('snap').blur()};

// Dialogs use escaped values from the library, with no remote dependencies.
function closeBox(){
 stopPreview();
 const wasGuide=!!el('guide-hide');
 shade.hidden=true;box.innerHTML='';
 q('.main').inert=q('.side').inert=q('.transport').inert=false;
 if(wasGuide)action('guide').focus();
 if(guideAfterNotice){guideAfterNotice=false;showGuide()}
}
function modal(title,html,accept,button=T('确定')){
 q('.main').inert=q('.side').inert=q('.transport').inert=true;
 shade.hidden=false;
 box.innerHTML='<div class="between"><div class="title" id="ap-modal-title">'+title+'</div><button class="small" id="ap-x" aria-label="'+T('关闭')+'" >'+icon('x')+'</button></div>'+html+
 '<div class="err"></div><div class="between"><button class="small" id="ap-cancel">'+(accept?T('取消'):'')+'</button><button class="mint" id="ap-ok">'+button+'</button></div>';
 icons();el('x').onclick=el('cancel').onclick=closeBox;
 el('ok').onclick=async()=>{
  const b=el('ok');b.disabled=true;
  try{if(accept)await accept();if(b.isConnected)closeBox()}catch(e){error(e)}finally{b.disabled=false}
 };
 (box.querySelector('input')||el('ok')).focus()
}
function report(title,text){modal(title,'<p>'+escape(text)+'</p>',null,T('知道了'))}
function confirmAction(title,text,run,btn){modal(title,'<p>'+escape(text)+'</p>',run,btn)}
function form(s){
 return '<label>'+T('曲名')+'<input id="ap-name" type="text" maxlength="120" value="'+escape(s.name)+'"></label><div class="flex"><label>BPM<input type="number" step="any" min="1" max="999" id="ap-bpm" '+(Number(s.bpm)?'value="'+Number(s.bpm)+'"':'disabled')+'></label><label>'+T('拍号')+'<input type="text" maxlength="9" id="ap-meter" value="'+escape(s.meter)+'"></label></div>'
}
function values(){
 const v={title:el('name').value.trim(),meter:el('meter').value.trim()};
 if(!el('bpm').disabled)v.bpm=Number(el('bpm').value);
 if(!/^[1-9]\d*\/[1-9]\d*$/.test(v.meter))throw Error(T('请填写拍号，例如 4/4'));
 return v
}
function details(i){
 pause();
 const s=songs[i];
 const update=async f=>{await call('details',[s.file,f]);await reload(cur().file)};
 modal(T('曲目信息'),form(s)+'<span class="sub">'+escape(s.file)+'</span><div class="between"><button class="small" id="ap-reset">'+T('恢复原值')+'</button><button class="small danger" id="ap-remove">'+T('移出曲库')+'</button></div><div class="flex exports"><button class="small" id="ap-export">'+T('导出 TXT')+'</button><button class="small" id="ap-bugu">'+(lang==='en'?'Export JSON':'导出布谷 JSON')+'</button><button class="small" id="ap-copy">'+(lang==='en'?'Copy JSON':'复制 JSON')+'</button></div>',()=>update(values()),T('保存'));
 const timing=r=>r.ms?(lang==='en'?' · Max timing change ':' · 最大时间偏差 ')+r.ms+' ms':'';
 el('copy').onclick=async()=>{
  const button=el('copy'), r=await call('copyBugu',s.file);
  if(!button.isConnected)return;
  const area=document.createElement('textarea');
  area.readOnly=true;
  area.value=r.text;
  area.style.cssText='position:fixed;top:0;left:0;opacity:0;pointer-events:none;user-select:text';
  box.append(area);
  area.select();
  let copied=false;
  try{copied=document.execCommand('copy')}catch{}
  if(copied){
   area.remove();
   button.focus();
   notify((lang==='en'?'Bugu Tunes JSON copied':'已复制布谷小调 JSON')+timing(r))
  }else{
   area.style.cssText='width:100%;height:96px;user-select:text';
   button.disabled=true;
   area.focus();area.select();
   notify((lang==='en'?'Press Ctrl+C to copy':'请按 Ctrl+C 复制')+timing(r))
  }
 };
 el('bugu').onclick=async()=>{
  const r=await call('exportBugu',s.file);
  if(r)notify((lang==='en'?'Exported Bugu Tunes JSON':'已导出布谷小调 JSON')+timing(r))
 };
 el('reset').onclick=async()=>{await update({});closeBox()};
 el('export').onclick=async()=>{if(await call('export',s.file))notify(T('已导出数字简谱'))};
 el('remove').onclick=()=>confirmAction(T('移出曲库'),T('《')+s.name+T('》会移到 source 下的 .trash 文件夹。'),async()=>{
  await call('remove',s.file);await reload(cur().file);persist()
 },T('移出'))
}
function showGuide(){
 pause();
 const section=(symbol,title,copy)=>'<section><span>'+icon(symbol)+'</span><div><h3>'+T(title)+'</h3>'+copy+'</div></section>';
 const line=key=>'<p>'+T(key)+'</p>';
 const pads=[...keys].map((key,i)=>'<button type="button" style="--tone:'+colors[i]+'" data-tone="'+(i+1)+'"><b>'+escape(key)+'</b><small>'+degrees[i]+'</small></button>').join('');
 const shortcut=(key,label)=>'<span><kbd>'+key+'</kbd>'+T(label)+'</span>';
 modal(T('使用教程'),'<div class="guide">'+
  section('headphones','本地笛声 · 练习与改谱',
   line('不用打开游戏。选曲后按空格播放或暂停，拖动进度条反复练习。')+
   line('在「曲谱编辑」里调整音高和时长，随时试听改动，不会向游戏发送按键。')+
   line('点击「导入曲谱」可打开本地文件，或粘贴布谷小调歌曲链接。'))+
  section('gamepad-2','游戏演奏 · 使用游戏内乐器',
   line('打开游戏乐器，在右下角切到「游戏演奏」。点击播放后，3 秒内切回游戏。')+
   line('自动演奏按谱发键。手动演奏由你按键，可在设置里映射到游戏键位。')+
   '<div class="guide-shortcuts">'+shortcut('F7','显示或隐藏提示')+shortcut('F9','暂停或继续')+shortcut('Esc','停止演奏')+'</div>')+
  section('keyboard-music','手动演奏 · 本地和游戏都支持',
   line('选择下落式或七行谱，音符碰线时按键，长条结束时松开。')+
   line(muted||!volume?'本地笛声已静音，可在底部调节音量。':'点击下方按键试听，键位可在设置中修改。')+
   '<div class="guide-pads">'+pads+'</div>')+
  '</div>',null,T('开始使用'));
 el('cancel').outerHTML='<label class="guide-option"><input type="checkbox" id="ap-guide-hide">'+T('不再显示')+'</label>';
 const check=el('guide-hide');
 check.checked=hideGuide;
 check.onchange=()=>{hideGuide=check.checked;persist()};
 let sound;
 for(const pad of all('.guide-pads button')){
  pad.onclick=async()=>{
   await initAudio();
   if(!pad.isConnected)return;
   silence(sound);
   sound=voice(+pad.dataset.tone,audio.currentTime,audio.currentTime+.42)
  }
 }
 box.scrollTop=0
}
function letterKey(e){
 const key=e.key.toUpperCase();
 if(/^[A-Z0-9]$/.test(key))return key;
 const match=/^(?:Key|Digit)([A-Z0-9])$/.exec(e.code);
 return match?match[1]:''
}
function settings(){
 pause();
 const row=(id,title,values)=>'<div class="between">'+T(title)+'<button class="small" id="ap-'+id+'-reset">'+T('恢复默认')+'</button></div>'+
  '<div class="keys" id="ap-'+id+'">'+[...values].map((k,i)=>'<label>'+degrees[i]+'<input type="text" readonly aria-label="'+T(title)+' '+degrees[i]+'" value="'+escape(k)+'"></label>').join('')+'</div>';
 modal(T('演奏设置'),'<label>'+T('语言')+'<select id="ap-language"><option value="zh">简体中文</option><option value="en">English</option></select></label>'+
  row('userkeys','我按的键',keys)+row('gamekeys','游戏乐器键位',gameKeys)+
  '<p>'+T('点击格子后按字母或数字。下排填游戏内实际键位。手动演奏时，上排按键会转发到对应的下排键位。自动演奏只用下排。')+'</p>'+
  '<label>'+T('游戏窗口标题关键字')+'<input type="text" maxlength="60" id="ap-target" value="'+escape(keyword)+'"></label>',async()=>{
    const read=id=>[...el(id).querySelectorAll('input')].map(n=>n.value).join('');
    const k=read('userkeys'),g=read('gamekeys'),title=el('target').value.trim(),language=el('language').value;
    if(![k,g].every(v=>/^[A-Z0-9]{7}$/.test(v)&&new Set(v).size===7))throw Error(T('每排需要七个不同的字母或数字'));
    if(!title)throw Error(T('请填写游戏窗口标题关键字'));
    clearTimeout(volumeTimer);
    await persist({keys:k,gameKeys:g,keyword:title,lang:language});
    keys=k;gameKeys=g;keyword=title;setLanguage(language);
    refresh();notify(T('已保存键位')+'  '+k+' → '+g)
  },T('保存'));
 el('language').value=lang;
 for(const id of ['userkeys','gamekeys']){
  const cells=[...el(id).querySelectorAll('input')];
  el(id+'-reset').onclick=()=>cells.forEach((n,i)=>n.value='ASDFJKL'[i]);
  cells.forEach((n,i)=>n.onkeydown=e=>{
   if(e.ctrlKey||e.altKey||e.metaKey)return;
   const k=letterKey(e);
   if(!k)return;
   e.preventDefault();
   if(e.repeat)return;
   const other=cells.find(v=>v!==n&&v.value===k);
   if(other)other.value=n.value;
   n.value=k;
   if(i<6)cells[i+1].focus()
  })
 }
}
function layout(){
 pause();
 modal(T('演奏提示'),'<label>' + T('本地谱面速度') + ' <output id="ap-z"></output><input type="range" id="ap-zoom" min=".5" max="3" step=".05" value="'+zoom+'"></label>'+
 '<label>' + T('本地提示提前量') + ' <output id="ap-a"></output><input type="range" id="ap-offset" min="-500" max="500" step="5" value="'+advance+'"></label>'+
 '<p>' + T('在游戏下落谱中按 F8 可拖动音轨、调整宽度、透明度和显示时间。七行谱共用游戏速度、透明度和时间偏移。') + '</p><button id="ap-reset" class="small">' + T('恢复本地默认值') + '</button>',()=>{
  zoom=+el('zoom').value;advance=+el('offset').value;persist();drawBoard()
 },T('应用'));
 const show=()=>{el('a').textContent=el('offset').value+' ms';el('z').textContent=el('zoom').value+' ×'};
 el('offset').oninput=el('zoom').oninput=show;
 el('reset').onclick=()=>{el('zoom').value=1;el('offset').value=0;show()};show()
}
function guard(run){
 if(editor()&&draft.dirty&&(draft.notes.length||draft.undo)){
  pause();confirmAction(T('放弃改动？'),T('当前曲谱尚未保存，离开后将丢失这些修改。'),run,T('放弃并继续'))
 }else return run()
}
async function leave(){
 pause();
 if(editor()){await call('discard');draft=null;tab='all';pos=0}
}
async function edit(file){
 pause();const r=await call('begin',file);
 tab='edit';board=true;pos=0;draft=r;notes=r.notes;refresh()
}
async function change(op,data=null){
 if(pending)return;
 pause();pending=true;
 try{
  draft=await call('edit',[op,data]);notes=draft.notes;pos=Math.min(pos,draft.len);
  if(op==='extend')pos=Math.max(0,draft.len-view.unit*4);
  drawScene();updatePlay()
 }finally{pending=false;drawBoard()}
}
function saveDraft(){
 pause();
 modal(T('保存曲谱'),form(draft)+(draft.overwrite?'<label>' + T('保存方式') + '<select id="ap-write"><option value="copy">' + T('另存为新曲') + '</option><option value="replace">' + T('覆盖当前曲谱') + '</option></select></label>':'<p>' + T('将以数字简谱 TXT 保存到曲库。') + '</p>'),async()=>{
  const v=values(),copy=el('write')?.value!=='replace';
  await change('meta',v);
  const file=await call('save',copy);await leave();el('query').value='';await reload(file);persist();notify(T('已保存到曲库'))
 },T('保存'))
}
async function navigate(where){
 await leave();
 mode='auto';
 tab=where;sort='';el('query').value='';board=false;el('list').scrollTop=0;
 notes=cur().file?(await call('score',cur().file)).notes:[];refresh()
}
async function click(a){
 if(a==='play')return play();
 if(a==='guide')return showGuide();
 if(a==='settings')return settings();
 if(a==='keys')return report(T('快捷键'),T('空格　播放或暂停本地演奏\nEsc　停止演奏或关闭弹窗\nCtrl + F　搜索曲库\n\n游戏内\nF7　显示或隐藏手动提示\nF8　编辑或保存下落谱布局\nF9　暂停或继续演奏\n\n编辑曲谱\n滚轮　移动时间轴　·　Ctrl + 滚轮缩放\nShift + 单击　定位播放\n右键　删除音符\nCtrl + Z / Y　撤销 / 重做\nCtrl + S　保存'));
 if(a==='layout')return layout();
 if(['all','fav','recent'].includes(a))return guard(()=>navigate(a));
 if(a==='browse')return editor()?guard(()=>navigate('all')):(board=false,refresh());
 if(a==='edit')return editor()?null:edit(cur().file||null);
 if(a==='new')return guard(()=>edit(null));
 if(['undo','redo','extend'].includes(a))return change(a);
 if(a==='save')return saveDraft();
 if(a==='rewind')return seek(0);
 if(a==='import')return guard(importMenu);
 if(a==='refresh')return guard(async()=>{
  await leave();tab='all';el('query').value='';await reload(cur().file);notify(T('曲库已刷新'))
 });
 if(a==='manual'||a==='auto'){
   if(mode!==a)pause();
   mode=a;board=manual();refresh();return
 }
 if(a==='fall'||a==='roll'){
   if(game)pause();kind=a;persist();refresh();return
 }
 if(a==='prev'||a==='next'){
   const pool=visible();if(!pool.length)return notify(T('当前列表为空'));
   const j=pool.indexOf(cur()),keep=playing&&!game;
   await choose(pool[j<0?0:(j+(a==='next'?1:-1)+pool.length)%pool.length].id);
   q('.item.active')?.scrollIntoView({block:'nearest'});if(keep)play()
 }
}
root.addEventListener('click',async e=>{
 const b=e.target.closest('button,[data-id]');
 if(!shade.hidden||!b||!window.playerReady)return;
 const d=b.dataset;
 if(d.act)return click(d.act);
 if(d.sort){direction=sort===d.sort?-direction:1;sort=d.sort;drawList();return}
 if(d.fav!==undefined){
  const i=+d.fav;
  if(fav.has(i))fav.delete(i);else fav.add(i);
  persist();drawList();return
 }
 if(d.info!==undefined)return details(+d.info);
 if(d.id!==undefined||d.pick!==undefined)return choose(+(d.id??d.pick))
});
root.addEventListener('dblclick',e=>{
 const row=e.target.closest('.item');
 if(!board&&row&&!e.target.closest('[data-fav],[data-info]')&&!playing)choose(+row.dataset.id).then(()=>{if(!playing)play()})
});
window.addEventListener('keydown',async e=>{
 if(!window.playerReady)return;
 if(!shade.hidden){
  if(e.key==='Escape')closeBox();
  else if(e.key==='Enter'&&e.target.tagName==='INPUT')el('ok').click();
  return
 }
 const k=e.key.toUpperCase();
 if(e.key==='Escape'){pause();document.activeElement.blur();return}
 if(e.ctrlKey&&k==='F'&&!editor()){e.preventDefault();el('query').select();return}
 if(e.target.matches('input:not([type=range]),select')){
  if(e.key==='Enter')e.target.blur();return
 }
 if(editor()&&e.ctrlKey&&['S','Z','Y'].includes(k)){
  e.preventDefault();return click({S:'save',Z:'undo',Y:'redo'}[k])
 }
 if(e.code==='Space'){e.preventDefault();if(!e.repeat)play();return}
 const noteKey=letterKey(e);
 if(!manual()||el('out').selectedIndex||e.ctrlKey||e.altKey||e.metaKey||!noteKey||!keys.includes(noteKey))return;
 e.preventDefault();if(e.repeat||held.has(noteKey))return;
 initAudio();held.set(noteKey,voice(keys.indexOf(noteKey)+1,audio.currentTime,audio.currentTime+60));
 if(!playing)drawBoard()
});
window.addEventListener('keyup',e=>{
 const k=letterKey(e);if(held.has(k)){silence(held.get(k));held.delete(k);if(!playing)drawBoard()}
});
window.addEventListener('blur',()=>{releaseKeys();if(board&&!playing)drawBoard()});
window.addEventListener('resize',()=>{if(window.playerReady){drawScene();drawBoard()}});
for(const type of ['dragover','drop'])window.addEventListener(type,e=>e.preventDefault());
window.addEventListener('pywebviewready',async()=>{
 action('import').insertAdjacentHTML('beforebegin','<button class="small" title="刷新曲库" aria-label="刷新曲库" data-act="refresh">'+icon('refresh-cw')+'</button>');
 initLabels();
 el('track').textContent=T('正在打开曲库…');
 try{
  await reload();window.playerReady=true;
  if(!hideGuide){
   if(shade.hidden)showGuide();
   else guideAfterNotice=true
  }
 }
 catch(e){el('track').textContent=T('曲库加载失败');report(T('无法打开曲库'),e.message+'\n'+T('请检查文件夹读写权限及曲谱信息文件。'))}
});
