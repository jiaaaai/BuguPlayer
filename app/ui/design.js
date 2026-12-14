const root=document.getElementById("apmint"), q=s=>root.querySelector(s), all=s=>[...root.querySelectorAll(s)], el=k=>q('#ap-'+k), action=k=>q('[data-act="'+k+'"]');
const icon=s=>'<i aria-hidden="true" data-lucide="'+s+'"></i>';
const glyphs={'audio-lines':'∿',library:'♫',heart:'♡',history:'◷','square-pen':'✎',keyboard:'⌨','settings-2':'⚙',search:'⚲',plus:'＋',play:'▶',pause:'Ⅱ','keyboard-music':'⌨','arrow-down-to-line':'↓','rows-3':'☰','undo-2':'↶','sliders-horizontal':'☷','list-music':'♫','rotate-ccw':'↺','skip-back':'◀','skip-forward':'▶',headphones:'♬','gamepad-2':'✚',ellipsis:'•••',x:'×'};
const icons=()=>{
 all('svg[data-lucide]').forEach(b=>b.removeAttribute('data-lucide'));
 if(globalThis.lucide?.createIcons)lucide.createIcons({attrs:{width:17,height:17}});
 all('i[data-lucide]').forEach(i=>{i.dataset.fallback=glyphs[i.dataset.lucide]||'';i.setAttribute('aria-hidden','true')})
};
const palette=[
 ['#0a1930','#236478','#84f3d7','#132e43','#07121f','#d9fff3'],
 ['#1b1638','#5d518c','#e5b7fa','#3d3474','#160e30','#fff0d9'],
 ['#07142b','#1c5697','#7ccfed','#1d426c','#05112b','#e2fbff'],
 ['#482738','#b45b67','#ffc384','#742f54','#2a142d','#fff1ba'],
 ['#181939','#605d98','#f6acbd','#513873','#0c102a','#fff4ed'],
 ['#142332','#436266','#d6dc90','#304849','#0b1c29','#fcffd4']
];
const design={accent:'#64edd2',row:55,radius:15};
const time=n=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(Math.floor(n%60)).padStart(2,'0');
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function rng(seed){return ()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)}
function surface(canvas,small=false){
 const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(2,window.devicePixelRatio||1);
 if(!w||!h)return null;
 if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr)}
 const ctx=canvas.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);return [ctx,w,h]
}
function landscape(canvas,idx,small=false){
 const size=surface(canvas);if(!size)return;
 const [c,w,h]=size,r=rng(93+idx*112),p=palette[idx],X=small?w*(.38+idx*.055):w*.759,Y=h*(small?.32:.328),R=h*(small?.17:.136),floor=h*.748;
 const grad=c.createLinearGradient(0,0,0,floor);
 grad.addColorStop(0,p[0]);grad.addColorStop(.55,p[1]);grad.addColorStop(1,p[2]);c.fillStyle=grad;c.fillRect(0,0,w,h);
 let glow=c.createRadialGradient(X,Y,0,X,Y,h*1.4);glow.addColorStop(0,p[2]+'cc');glow.addColorStop(.56,p[2]+'36');glow.addColorStop(1,p[2]+'00');c.fillStyle=glow;c.fillRect(0,0,w,floor);
 if(!small){
  c.globalCompositeOperation='screen';
  for(let j=0;j<3;j++){
   for(let x=0;x<w;x+=1.5){
    const u=x/w,y=(.29+.13*j+.12*Math.sin(10*u+.77*j)+.08*Math.sin(5*u-1)+.025*Math.cos(24*u+3*j))*h, a=c.createLinearGradient(0,y-h*.65,0,y+4);
    a.addColorStop(0,p[2]+'00');a.addColorStop(.9,p[2]+'9e');a.addColorStop(1,p[2]+'00');
    c.globalAlpha=(.14+r()*.13)*(.5+.5*Math.sin(u*19+2.1*j));c.fillStyle=a;c.fillRect(x,y-h*.65,1.7,h*.65+4);
   }
  }
  c.globalAlpha=1;c.globalCompositeOperation='source-over';
  for(let k=0;k<3;k++){
   let x=w*[.55,.89,.636][k],y=h*[.26,.18,.086][k],l=h*[.44,.28,.16][k];
   const g=c.createLinearGradient(x,y,x+l,y-l*.36);g.addColorStop(0,'#d5fff5eb');g.addColorStop(1,'#cefaff00');c.strokeStyle=g;c.lineWidth=.85;c.beginPath();c.moveTo(x,y);c.lineTo(x+l,y-l*.36);c.stroke()
  }
 }
 for(let k=0;k<w*.43;k++){let x=w*r(),y=h*r()*.56;c.fillStyle=p[5];c.globalAlpha=.22+.77*r();let z=small?.38:r()*.95+.2;c.fillRect(x,y,z,z);if(!small&&k%33===0){c.fillRect(x-2,y,5,.7);c.fillRect(x,y-2,.7,5)}}
 c.globalAlpha=1;c.shadowColor=p[5];c.shadowBlur=R*.95;c.fillStyle=p[5];c.beginPath();c.arc(X,Y,R,0,Math.PI*2);c.fill();c.shadowBlur=0;
 if(!small){
  c.save();c.clip();for(let i=0;i<54;i++){c.fillStyle=p[2]+'35';c.beginPath();c.arc(X+(r()*2-1)*R,Y+(r()*2-1)*R,r()*R*.25,0,Math.PI*2);c.fill()}c.restore();
  for(let i=0;i<100;i++){let x=w*r(),y=h*(.34+.32*r());c.fillStyle=p[5]+'29';c.fillRect(x,y,r()*w*.06,.25+r()*.6)}
 }
 for(let j=0;j<5;j++){
  const phase=idx*2+j*4.3;
  c.beginPath();c.moveTo(0,floor);
  for(let x=0;x<=w+1;x++){
   let u=x/w,d=Math.min(1,Math.abs(x-X)/(w*(small?.64:.225)));
   let v=.064*Math.sin(18*u+phase)+.031*Math.sin(49*u+phase)+.014*Math.sin(102*u+phase)+.008*Math.cos(173*u+phase);
   let y=floor-h*Math.max(0,(4.3-j)*.036+d*(.23+v*1.6)+v*.56+r()*.011);
   c.lineTo(x,y)
  }
  c.lineTo(w,floor);c.closePath();c.fillStyle=[p[1]+'77',p[1]+'af',p[3]+'bb',p[3],p[4]][j];c.fill()
 }
 const water=c.createLinearGradient(0,floor,0,h);water.addColorStop(0,p[2]);water.addColorStop(.19,p[1]);water.addColorStop(1,p[0]);c.fillStyle=water;c.fillRect(0,floor,w,h-floor);
 for(let i=0;i<w*1.9;i++){const z=r(),x=i%3?w*r():X+(r()+r()+r()-1.5)*(.03+z*.08)*w;c.fillStyle=i%3?p[2]+'42':p[5]+'aa';c.fillRect(x,floor+(h-floor)*z,1+r()*h*.064,small?.33:.25+r()*.61)}
 if(!small){
  function pine(x,y,len){c.beginPath();c.moveTo(x,y-len);for(const sign of [1,-1]){c.moveTo(x,y-len);for(let a=1;a<=9;a++){c.lineTo(x+sign*len*a*(.013+r()*.009),y-len+a*.112*len);c.lineTo(x+sign*.007*len*a,y-len+a*.1*len)}c.lineTo(x,y);c.closePath()}c.fill()}
  c.fillStyle=p[4];
  for(let x=0;x<w;x++){let dist=Math.min(.32,Math.abs(x-X)/w);let y=h*(1.12-dist*1.28+.021*Math.sin(x/w*29));if(y<h){c.fillRect(x,y,1.5,h-y);if(r()<.52)pine(x,y+2,(.018+r()**2*.34)*h*(dist-.085)*4.3)}}
  for(let i=0;i<12;i++)pine(w-r()*w*.062,h,h*(.32+r()*.38));
  c.fillRect(0,h-1,w,1)
 }
}
function notify(str){let n=q('.msg');clearTimeout(toastTimer);n.textContent=str;n.hidden=false;toastTimer=setTimeout(()=>n.hidden=true,2300)}
function visible(){
 let items=tab==='recent'?recent.map(i=>songs[i]):songs.filter(s=>tab!=='fav'||fav.has(s.id));
 const word=el('query').value.toLowerCase().trim();
 items=items.filter(s=>(s.name+' '+s.file).toLowerCase().includes(word));
 if(sort)items.sort((x,y)=>direction*(sort==='name'?x.name.localeCompare(y.name,'zh'):x[sort]-y[sort]));
 return items
}
function drawList(){
 const items=visible();
 el('count').textContent=editor()?'':items.length+(lang==='en'?(items.length===1?' song':' songs'):' 首');
 el('heading').textContent={all:T('我的曲库'),fav:T('我的收藏'),recent:T('最近播放'),edit:T('曲谱编辑')}[tab];
 if(board)return;
 const heading=(n,label)=>'<button data-sort="'+n+'">'+label+(sort===n?(direction===1?' ↑':' ↓'):'')+'</button>';
 el('list').innerHTML='<div class="row head"><span>#</span>'+heading('name',T('曲目'))+heading('bpm','BPM')+heading('len',T('时长'))+'</div>'+items.map((s,i)=>{
  const active=selected===s.id;
  return '<div class="row item '+(active?'active':'')+'" data-id="'+s.id+'"><div class="idx">'+(active?icon('audio-lines'):String(i+1).padStart(2,'0'))+'</div>'+
   '<button data-pick="'+s.id+'" class="song" aria-current="'+active+'"><canvas data-art="'+s.art+'" aria-hidden="true"></canvas><div><div class="name">'+escape(s.name)+'</div></div></button>'+
   '<span>'+s.bpm+'</span><span>'+time(s.len)+'</span>'+
   '<button class="'+(fav.has(s.id)?'liked':'')+'" data-fav="'+s.id+'" aria-label="'+(fav.has(s.id)?T('取消收藏'):T('收藏'))+escape(s.name)+'">'+icon('heart')+'</button>'+
   '<button data-info="'+s.id+'" aria-label="'+T('修改曲名和速度')+'" data-tooltip="'+T('修改曲名和 BPM')+'" >'+icon('ellipsis')+'</button></div>'
 }).join('')+(items.length?'':'<div class="empty">'+(el('query').value?T('没有匹配的曲目'):tab==='all'?T('导入曲谱，或打开曲谱编辑新建一首'):tab==='fav'?T('点击曲目旁的爱心即可收藏'):T('播放过的曲目会显示在这里'))+'</div>');
 paintCovers();
 icons()
}
function drawScene(){
 let s=current();el('track').textContent=s.name;
 el('info').innerHTML=[s.bpm==='—'?T('固定时间码'):s.bpm+' BPM',time(s.len)].map(t=>'<span>'+escape(t)+'</span>').join('');
 landscape(el('land'),s.art);
 el('total').textContent=time(s.len);
 el('seek').max=s.len;
 const wave=q('.wave'),length=Math.max(24,Math.floor(wave.clientWidth/4.3));
 const density=new Array(length).fill(0);
 for(const [a,b,d] of notes){
  const x=Math.floor(a/s.len*length);
  if(x<length)density[x]+=1+d/12
 }
 const peak=Math.max(1,...density);
 all('.wave b').forEach(n=>n.remove());
 for(let i=0;i<length;i++){let b=document.createElement('b');b.style.height=(10+83*Math.sqrt(density[i]/peak))+'%';wave.appendChild(b)}
 updateTime()
}
function updateTime(){
 const ratio=pos/(current().len||1);
 el('time').textContent=time(pos);
 el('seek').value=pos;
 q('.wave').style.setProperty('--pos',ratio*100+'%');
 const bars=all('.wave b');bars.forEach((b,i)=>b.classList.toggle('filled',i<bars.length*ratio))
}
function refresh(){
 for(const k of ['auto','manual','fall','roll'])action(k).setAttribute('aria-pressed',String(k===mode||k===kind));
 all('.side button').forEach(b=>b.classList.toggle('on',b.dataset.act===tab));
 el('list').hidden=board;el('practice').hidden=!board;
 el('choice').hidden=editor();el('tools').hidden=!editor();action('layout').hidden=editor();q('.scene .seg').hidden=editor();
 el('hint').textContent=editor()?T('点击添加 · 拖动移音或拉长右缘 · 右键删除 · 后续自动顺移'):roll()?T('音符经过竖线时按键'):T('音符到达判定线时按键');
 drawList();updatePlay();drawScene();drawBoard()
}