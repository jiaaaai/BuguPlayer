// Local gain lives after all voices, so moving this control never restarts playback.
let muted=false,volumeTimer;
const volumeBox=el('gain'),slider=el('volume'),mute=el('mute');
function reflectVolume(){
 volumeBox.hidden=!!el('out').selectedIndex;
 const silent=muted||volume===0;
 const label=T(silent?'取消静音':'静音');
 slider.value=Math.round(volume*100);
 slider.setAttribute('aria-label',T('本地音量'));
 slider.style.setProperty('--amount',slider.value+'%');
 volumeBox.classList.toggle('silent',silent);
 mute.setAttribute('aria-label',label);
 mute.setAttribute('aria-pressed',String(silent));
 mute.title=label;
 el('percent').textContent=(silent?0:slider.value)+'%';
 const glyph=silent?'volume-x':volume<.5?'volume-1':'volume-2';
 if(mute.dataset.symbol!==glyph){
  mute.dataset.symbol=glyph;
  mute.innerHTML=icon(glyph);icons()
 }
 if(master)master.gain.setTargetAtTime(silent?0:volume,audio.currentTime,.012)
}
function adjustVolume(value){
 volume=clamp(value,0,1);muted=false;
 reflectVolume();clearTimeout(volumeTimer);volumeTimer=setTimeout(persist,140)
}
slider.oninput=()=>adjustVolume(slider.value/100);
slider.onchange=()=>{clearTimeout(volumeTimer);persist()};
volumeBox.onwheel=e=>{
 e.preventDefault();adjustVolume(Math.round(volume*100-Math.sign(e.deltaY)*5)/100)
};
mute.onclick=()=>{
 muted=!muted;
 if(!volume){volume=.65;muted=false}
 reflectVolume();persist()
};

let previewTimer=null,importSequence=0;
function stopPreview(){
 clearInterval(previewTimer);previewTimer=null;
 for(const v of voices)silence(v);
 if(el('listen'))el('listen').textContent=T('试听')
}
async function previewScore(data){
 if(previewTimer){stopPreview();return}
 const btn=el('listen');
 await initAudio();
 if(!btn.isConnected)return;
 const origin=audio.currentTime+.04-data.notes[0][0];
 let index=0;
 const tick=()=>{
  const t=audio.currentTime;
  while(index<data.notes.length&&origin+data.notes[index][0]<t+.4){
   const [a,b,d]=data.notes[index++];
   if(origin+b>t)voice(d,Math.max(t,origin+a),origin+b)
  }
  if(t>=origin+data.len)stopPreview()
 };
 btn.textContent=T('结束试听');previewTimer=setInterval(tick,55);tick()
}
function importMenu(){
 pause();
 modal(T('导入曲谱'),'<div class="sources"><button id="ap-file">'+icon('folder-open')+'<span>'+T('从本地导入')+'<small>TXT · JSON · MIDI</small></span></button>'+
 '<button id="ap-link">'+icon('link')+'<span>'+T('从布谷小调导入')+'<small>bugu-tunes.yixiaojiu.top</small></span></button></div>');
 el('ok').parentElement.hidden=true;
 el('file').onclick=async()=>{
  closeBox();
  const result=await call('import');
  if(!result)return;
  if(result.added.length){
   await leave();el('query').value='';tab='all';await reload(result.added[0])
  }
  const msg=lang==='en'?'Added '+result.added.length+' · Skipped duplicates '+result.skipped:'已添加 '+result.added.length+' 首，跳过重复 '+result.skipped+' 首';
  if(result.errors.length)report(T('导入结果'),msg+'\n'+result.errors.join('\n'));
  else if(result.added.length||result.skipped)notify(msg);
  if(result.midi.length){
   if(result.errors.length&&el('ok'))el('ok').onclick=()=>nextMidi(result.midi);
   else nextMidi(result.midi)
  }
 };
 el('link').onclick=()=>{
  modal(T('从布谷小调导入'),'<label>'+T('歌曲链接')+'<input id="ap-url" type="text" autocomplete="off" placeholder="https://bugu-tunes.yixiaojiu.top/song?id=…"></label>',async()=>{
   const btn=el('ok');
   btn.textContent=T('正在解析…');
   try{
    const song=await call('prepare',{link:el('url').value});
    if(btn.isConnected)showPreview(song)
   }finally{btn.textContent=T('解析曲谱')}
  },T('解析曲谱'))
 }
}
async function nextMidi(queue){
 if(!queue.length){closeBox();return}
 const file=queue.shift();
 modal('MIDI', '<p>'+escape(file.name)+'</p><p>'+T('正在解析…')+'</p>',()=>nextMidi(queue),T('跳过'));
 const btn=el('ok');
 try{
  const result=await call('prepare',{token:file.token});
  if(btn.isConnected)showPreview(result,file,queue)
 }catch(e){
  if(btn.isConnected)modal('MIDI','<p>'+escape(file.name)+'<br>'+escape(e.message)+'</p>',()=>nextMidi(queue),T('跳过'))
 }
}
function showPreview(data,file=null,queue=[]){
 stopPreview();
 const midi=!!file;
 const controls=midi?'<label>'+T('轨道与通道')+'<select id="ap-voice">'+data.choices.map((v,i)=>
  '<option value="'+i+'">'+(!i?T('推荐')+' · ':'')+T('轨道')+' '+v.track+' / '+T('通道')+' '+v.channel+' '+escape(v.label)+' ('+v.count+')</option>').join('')+
  '</select></label><label>'+T('改编方式')+'<select id="ap-smart"><option>'+T('智能七音改编')+'</option><option>'+T('原始八度折叠')+'</option></select></label>':'';
 modal(T('导入预览'),'<div class="preview"><strong id="ap-preview-title"></strong><small id="ap-preview-info"></small><button class="small" id="ap-listen"></button></div>'+controls,async()=>{
  stopPreview();
  const btn=el('ok');
  const r=await call('commit',data.uid);
  if(!r.duplicate){
   await leave();tab='all';el('query').value='';await reload(r.file);await persist();
   q('.item.active')?.scrollIntoView({block:'nearest'})
  }
  notify(T(r.duplicate?'已在曲库中':'已保存到曲库')+' · '+data.name);
  if(btn.isConnected&&queue.length)await nextMidi(queue)
 },T('导入这首歌'));
 function render(){
  el('preview-title').textContent=data.name;
  el('preview-info').textContent=data.bpm+' BPM · '+time(data.len)+' · '+data.notes.length+(lang==='en'?' notes':' 音');
  el('listen').textContent=T('试听');
  el('listen').onclick=()=>previewScore(data)
 }
 render();
 if(!midi)return;
 if(queue.length){
  el('cancel').textContent=T('跳过');
  el('cancel').onclick=()=>{stopPreview();nextMidi(queue)}
 }
 el('voice').onchange=el('smart').onchange=async()=>{
  stopPreview();
  const ticket=++importSequence,ok=el('ok');
  ok.disabled=el('listen').disabled=true;
  try{
   const result=await call('prepare',{token:file.token,track:+el('voice').value,smart:!el('smart').selectedIndex});
   if(ok.isConnected&&ticket===importSequence){
    data=result;render();ok.disabled=el('listen').disabled=false;q('.err').textContent=''
   }
  }catch(e){if(ok.isConnected&&ticket===importSequence)error(e)}
 }
}

