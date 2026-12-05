const $=id=>document.getElementById(id),el=(tag,txt,cls)=>{const x=document.createElement(tag);if(txt!=null)x.textContent=txt;if(cls)x.className=cls;return x};
const AUDIO=$('audio'),models={human:'林 · 真人',dsv7:'DeepSeek · V7','claude-v3':'Claude · V3','gpt-v2':'GPT · V2','gemini-v2':'Gemini · V2','glm-v1':'GLM · V1','grok-v1':'Grok · V1','qwen-v1':'Qwen · V1','kimi-v1':'Kimi · V1','minimax-v2':'MiniMax · V2','doubao-v2':'豆包 · V2','ts-sotai':'TS 4.0 · 素体','fish-girl':'大肥鱼 · 少女版','bluefish-vrm':'蓝色大肥鱼 · VRM','bluefish-vrc':'蓝色大肥鱼 · VRC',porcelain:'青瓷 · QL-01',copper:'绯弦 · FX-02',classic:'弦仔 · RX-02',mini:'初代 · 五轴'},views=[0,-26,68],viewNames=['正面','斜前','侧面'],lex={open:'侧迈',close:'收步',forward:'前迈',back:'后撤',tap:'点步',plant:'双脚踩实',low:'垂放',rib:'收腰',cross:'横过胸前',point:'前指',high:'举高',arc:'画弧',wide:'侧展',guard:'护胸',hit:'击点',flow:'延展',hold:'定住',shoulder:'提肩',dip:'下沉',twist:'转胸',lean:'侧倾',lift:'抬胸',still:'停顿'},trackName={stylePlan:'舞风',movePlayback:'舞步',feet:'脚步',arms:'双臂',torso:'躯干'},stages={selecting:'Gemini 正在听全曲选段','awaiting-key':'等待本次密钥',paused:'已暂停',unknown:'请求结果待核对',analyzing:'历史：听音','plan-ready':'逐秒分析已保存',choreographing:'正在等待模型返回舞谱',queued:'已入队',extracting:'截取原声、检测拍点',listening:'Gemini 正在听音乐并编排',solving:'已收到指令，正在解算身体关节',ready:'完成，可回放',failed:'未完成','attempt-failed':'调用未成功，保留记录',imported:'从旧版导入'};
let rows=[],take,raw,activeId='',serial=0,groups=[],active=-2,currentCue=-1,layout=innerWidth<600?2:4,layoutModels=[],angles=[0,0,0,0],slots=[],dirty=true,frame=-1,svc=true,selectedFilter='all',userLoop=false;
const cache=new Map(),requests=new Map(),safeId=id=>/^[a-zA-Z0-9_-]+$/.test(id),url=(id,file)=>'runs/'+encodeURIComponent(id)+'/'+file,stamp=t=>Number(t||0).toFixed(2),timefmt=n=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0'),date=s=>new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
function note(t){$('msg').textContent=t}
function options(obj,sel){return Object.entries(obj).map(([id,name])=>{const o=el('option',name);o.value=id;o.selected=id===sel;return o})}
// The downloaded MMD models are available only from the loopback rehearsal service.
const localGameModels=svc?{
 'genshin-mitia':'原神 · 米提亚',
 'genshin-furina':'原神 · 芙宁娜',
 'genshin-furina-ousia':'原神 · 芙宁娜（荒）',
 'genshin-linnea':'原神 · 莉奈娅',
 'genshin-valeri':'原神 · 瓦列里',
 'genshin-zibai':'原神 · 兹白',
 'aha-mmd':'崩铁 · 阿哈（本体）',
 'aha-skin-mmd':'崩铁 · 阿哈（皮肤）',
 'genshin-hutao':'原神 · 胡桃（经典）',
 'genshin-raiden':'原神 · 雷电将军',
 'genshin-zhongli':'原神 · 钟离',
 'genshin-ganyu':'原神 · 甘雨',
 'genshin-xiao':'原神 · 魈',
 'genshin-keqing':'原神 · 刻晴',
 'genshin-venti':'原神 · 温迪',
 'genshin-kazuha':'原神 · 枫原万叶',
 'genshin-neuvillette':'原神 · 那维莱特',
 'genshin-arlecchino':'原神 · 阿蕾奇诺（仆人）',
 'genshin-wanderer':'原神 · 流浪者（散兵）',
 'zzz-miyabi':'绝区零 · 星见雅',
 'zzz-ellen':'绝区零 · 艾莲（女仆）',
 'zzz-ellen-alt':'绝区零 · 艾莲（校服）',
 'zzz-nicole':'绝区零 · 妮可',
 'zzz-astra':'绝区零 · 耀嘉音',
 'zzz-evelyn':'绝区零 · 伊芙琳',
 'zzz-burnice':'绝区零 · 柏妮思',
 'zzz-caesar':'绝区零 · 凯撒',
 'zzz-harumasa':'绝区零 · 浅羽悠真',
}:{};
const localGameIds=Object.keys(localGameModels);
Object.assign(models,localGameModels);
async function makeCastView(host,id,options){
 if(!Object.hasOwn(localGameModels,id))return Deck3D.make(host,id,options);
 const {makeMmdAvatar}=await import('./mmd-avatars.bundle.js?v=character-spring1');
 return makeMmdAvatar(host,id,{...options,onChange:()=>{dirty=true}});
}
const MAX_PANES=100, DIRECT_PANES=10;
let wall=null;
const stageClassics=['human','porcelain','copper','classic','mini'];
const castOrder=[...localGameIds,...Object.keys(models).filter(id=>!Object.hasOwn(localGameModels,id)&&!stageClassics.includes(id)),...stageClassics];
function castOptions(sel){
 const sets=[['舞台原班',['human','porcelain','copper','classic','mini']],['AI 拟人角色',['dsv7','claude-v3','gpt-v2','gemini-v2','glm-v1','grok-v1','qwen-v1','kimi-v1','minimax-v2','doubao-v2']],['其他角色与素体',['fish-girl','bluefish-vrm','bluefish-vrc','ts-sotai']]];
 if(localGameIds.length)sets.push(['国产游戏角色（本机测试）',localGameIds]);
 return sets.map(([label,keys])=>{const g=el('optgroup');g.label=label;g.append(...options(Object.fromEntries(keys.map(k=>[k,models[k]])),sel));return g})
}

// Limit simultaneous model decoding when several windows open or switch together.
const waiting=[];let loadingCount=0;
function pumpViews(){
 while(loadingCount<2&&waiting.length){
  const item=waiting.shift();if(!item.current()){item.done();continue}
  loadingCount++;item.start().finally(()=>{loadingCount--;item.done();pumpViews()})
 }
}
function viewAt(ix,model){
 const slot=slots[ix];if(!slot)return;const v=++slot.version;slot.view?.dispose();slot.view=null;slot.host.replaceChildren();const child=el('div',null,'viewport');slot.host.append(child);layoutModels[ix]=slot.model=model;slot.sel.value=model;
 const loading=(!['human','fish-girl','porcelain','copper','classic','mini'].includes(model))?el('span','正在载入'+models[model]+'…','avatar-loading'):null;if(loading)child.append(loading);
 const current=()=>v===slot.version;
 return new Promise(done=>{waiting.push({current,done,start:async()=>{
  try{const h=await makeCastView(child,model,{jumpRoom:layoutModels.slice(0,layout).includes('fish-girl')});if(!current()){h.dispose();return}loading?.remove();slot.view=h;h.view(views[angles[ix]]);if(take)h.draw(take,AUDIO.currentTime||0);dirty=true}
  catch(e){if(current()){slot.view?.dispose();slot.view=null;child.textContent='这个角色未能载入，请切换角色重试。';console.error('viewport',model,e)}}
 }});pumpViews()})
}
function updateStageLink(){
 const u=new URL(location.href),ids=layoutModels.slice(0,layout);
 if(ids.every((id,i)=>id===castOrder[i%castOrder.length])){u.searchParams.delete('cast');u.searchParams.set('windows',layout)}
 else{u.searchParams.set('cast',ids.join(','));u.searchParams.delete('windows')}
 if(angles.slice(0,layout).some(Boolean))u.searchParams.set('angles',angles.slice(0,layout).join(','));else u.searchParams.delete('angles');
 if(document.body.classList.contains('stage-large'))u.searchParams.set('stage','large');else u.searchParams.delete('stage');
 try{history.replaceState(history.state,'',u)}catch{} // Some file: viewers disallow replacing the query string.
}
function arrangeScreens(){
 const grid=$('screens'),n=layout,w=grid.clientWidth,h=grid.clientHeight;if(!w||!h)return;
 let cols=n===1?1:2;
 if(n!==1&&n!==2&&n!==4){
  let best=-Infinity;
  for(let c=1;c<=(n>DIRECT_PANES?n:Math.min(n,Math.max(2,Math.floor(w/138))));c++){
   // Our dancers are taller than they are wide. Prefer taller cells and complete rows.
   const r=Math.ceil(n/c),score=Math.min(w/c,h/r*.94)*(1-.14*(r*c-n)/n);
   if(score>best){best=score;cols=c}
  }
 }
 grid.style.setProperty('--cols',cols);grid.style.setProperty('--rows',Math.ceil(n/cols));
 wall?.resize();
}
function changeLayout(n,syncLink=true){
 if(!Number.isInteger(n)||n<1||n>MAX_PANES)return;
 layout=n;$('screens').dataset.count=n;document.querySelectorAll('button[data-count]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.count===n));$('paneCount').value=String(n);
 for(let i=0;i<n;i++){
  if(!Object.hasOwn(models,layoutModels[i]))layoutModels[i]=castOrder[i%castOrder.length];
  if(!Number.isInteger(angles[i])||!viewNames[angles[i]])angles[i]=0;
 }
 if(n>DIRECT_PANES){
  while(slots.length){const s=slots.pop();s.version++;s.view?.dispose();s.cell.remove()}
  $('screens').classList.add('cast-wall');
  if(!wall)wall=new CastWall($('screens'),$('wallControls'),makeCastView,castOptions,models,viewNames,updateStageLink,()=>{dirty=true});
  wall.set(n,layoutModels,angles);arrangeScreens();if(syncLink)updateStageLink();dirty=true;draw(true);return;
 }
 if(wall){wall.dispose();wall=null;$('screens').classList.remove('cast-wall')}
 arrangeScreens();
 while(slots.length>n){const s=slots.pop();s.version++;s.view?.dispose();s.cell.remove()}
 for(let ix=0;ix<n;ix++){
  let s=slots[ix];
  if(!s){
   const cell=el('div',null,'screen'),host=el('div',null,'viewport'),tools=el('div',null,'celltools'),sel=el('select'),cam=el('button',null,'cam');
   sel.setAttribute('aria-label','窗口 '+(ix+1)+' 机体');sel.replaceChildren(...castOptions(layoutModels[ix]));cam.setAttribute('aria-label','切换窗口 '+(ix+1)+' 的视角');
   tools.append(el('span',String(ix+1).padStart(2,'0')),sel);cell.append(host,tools,cam);$('screens').append(cell);s={cell,host,sel,cam,version:0,view:null};slots.push(s);
   sel.onchange=()=>{viewAt(ix,sel.value);updateStageLink()};
   cam.onclick=()=>{angles[ix]=(angles[ix]+1)%views.length;cam.textContent=viewNames[angles[ix]]+' ↻';s.view?.view(views[angles[ix]]);updateStageLink();dirty=true;draw(true)};
  }
  s.cam.textContent=viewNames[angles[ix]]+' ↻';
  if(s.model!==layoutModels[ix])viewAt(ix,layoutModels[ix]);else s.view?.view(views[angles[ix]]);
 }
 if(syncLink)updateStageLink();
 dirty=true;draw(true)
}
const loadTake=id=>{if(window.STUDIO_TAKES?.[id])return Promise.resolve(window.STUDIO_TAKES[id]);if(requests.has(id))return requests.get(id);const p=new Promise((ok,no)=>{const s=el('script');s.src=url(id,'replay.js');s.onload=()=>{requests.delete(id);window.STUDIO_TAKES?.[id]?ok(window.STUDIO_TAKES[id]):no(Error('舞谱无效'))};s.onerror=()=>{requests.delete(id);no(Error('舞谱未能读取'))};document.head.append(s)});requests.set(id,p);return p};
function lineText(k,r){if(k==='stylePlan')return r.style+' / 幅度'+r.amplitude+' · 密度'+r.density+' · '+r.feel+'　'+r.evidence;if(k==='movePlayback')return r.title+' / '+r.take+' · '+r.event;const s=r.side==='L'?'左':'右';if(k==='arms')return '左手'+lex[r.L]+' · 右手'+lex[r.R]+' / '+lex[r.shape];if(k==='feet')return r.move==='plant'?lex[r.move]:s+'脚'+lex[r.move];return (['lift','dip','still'].includes(r.move)?'':s+'侧')+lex[r.move]}
let scoreRequest=0,copyFeedback;
function lines(){
 const request=++scoreRequest,isData=selectedFilter==='raw'||selectedFilter==='executed',id=activeId;
 $('arrayTools').hidden=!isData;
 if(isData){
  groups=[];active=-2;currentCue=-1;$('scoreFile').hidden=true;
  const show=archive=>{if(request!==scoreRequest||id!==activeId||!raw||!['raw','executed'].includes(selectedFilter))return;const effective=selectedFilter==='executed'&&raw.direction.executionScore;ChoreographyScore.mount(raw.direction,duration,jump,{...archive,score:effective||archive.score,original:archive.score});$('scoreFile').href=url(id,effective?'execution-score.json':'model-score.json');$('scoreFile').textContent=effective?'整份执行谱 ↗':'整份原谱 ↗';$('scoreFile').hidden=!archive.score&&!effective;lyrics(AUDIO.currentTime||0,true)};
  show({message:'正在读取本次编舞原谱…'});
  ScoreArrays.read(id).then(score=>show({score}),()=>show({message:'本条记录的 AI 原始数组不可用。可切到「编舞指令」查看回放记录。'}));return;
 }
 if(selectedFilter==='choreo'){groups=[];active=-2;currentCue=-1;ChoreographyScore.mount(raw.direction,duration,jump);lyrics(AUDIO.currentTime||0,true);return}ChoreographyScore.clear();
 active=-2;const last=new Map();for(const k of ['feet','arms','torso','movePlayback','stylePlan']){if(selectedFilter!=='all'&&k!==selectedFilter)continue;for(const r of raw.direction[k]||[]){if(k==='movePlayback'&&r.status!=='played')continue;const key=Math.round(r.t*10000);if(!last.has(key))last.set(key,{t:r.t,rows:[]});last.get(key).rows.push({k,r})}}
 groups=[...last.values()].sort((a,b)=>a.t-b.t);const frag=document.createDocumentFragment();
 for(const [i,g] of groups.entries()){const b=el('button',null,'line');b.dataset.i=i;b.append(el('time',stamp(g.t)));const body=el('div');for(const {k,r} of g.rows){body.append(el('em',trackName[k]+'　'+(r.at||r.from)+(k==='stylePlan'?'　/　段落':k==='movePlayback'?'　/　到位':'　/　力度 '+Math.round(r.strength*100)+'%')),el('b',lineText(k,r)))}b.append(body);b.onclick=()=>{jump(g.t);draw(true)};g.node=b;frag.append(b)}$('lyric').replaceChildren(frag);lyrics(AUDIO.currentTime||0,true)
}
// Notes are an optional replay attachment. A bad attachment must never stop the shared animation clock.
let notesFailed=false;
function notes(method,...args){if(method==='set')notesFailed=false;if(notesFailed)return;try{window.ScorePlan?.[method](...args)}catch(err){notesFailed=true;$('planPanel').hidden=true;console.warn('跳过这条记录的听音注释',err)}}
function lyrics(t,force=false){if(!raw)return;notes('tick',t);if(['choreo','raw','executed'].includes(selectedFilter)){ChoreographyScore.tick(t,force,$('follow').checked);return}let i=-1;while(i+1<groups.length&&groups[i+1].t<=t+.0005)i++;
 if(i!==active||force){active=i;for(const [n,g] of groups.entries()){g.node.classList.toggle('active',n===i);g.node.classList.toggle('prev',n<i);g.node.setAttribute('aria-current',n===i?'time':'false')}
 const g=groups[Math.max(0,i)];if(g&&$('follow').checked){const l=$('lyric');l.scrollTo({top:g.node.offsetTop-l.clientHeight*.34+g.node.offsetHeight/2,behavior:force||AUDIO.paused?'instant':'smooth'})}
 }
 const cues=raw.direction.cues||[];let c=-1;while(c+1<cues.length&&cues[c+1].t<=t+.0005)c++;if(c!==currentCue||force){currentCue=c;$('cue').textContent=c<0?'等待第一句…':cues[c].sound+' · '+cues[c].watch}}
let duration=12,accentNodes=[];
function accentPanel(r){
 const a=r?.alignment,box=$('accentButtons');box.replaceChildren();accentNodes=[];$('accents').hidden=!a?.total;if(!a?.total)return;
 $('accentStat').textContent='真人骨架：'+a.within50ms+' / '+a.total+' 在 ±50 ms 内';
 const check=$('rigResult');check.textContent=a.rigs?['porcelain','copper','classic'].map(k=>{const g=a.rigs[k];return models[k].split(' · ')[0]+' '+g.within50ms+'/'+g.total+'（最大偏差 '+g.maxAbsMs+' ms）'}).join('　 /　 '):'';
 for(const x of a.accents){const b=el('button'),d=x.offsetMs;b.append(el('strong',stamp(x.at)+' s'),el('span',x.sound),el('small',d==null?'未测到低点':(d>0?'晚 '+d:d<0?'早 '+Math.abs(d):'同刻')+(d?' ms':'')));
 b.title='音头 '+x.at.toFixed(3)+' s　/　'+(x.poseTime==null?'未测到低点':'髋部最低点 '+x.poseTime.toFixed(3)+' s');b.onclick=()=>{jump(Math.max(0,x.at-.50));play()};box.append(b);accentNodes.push([x.at,b])}
}
function renderPanes(t){if(wall)wall.draw(take,t);else for(const s of slots)s.view?.draw(take,t)}
function draw(force=false){if(!take)return;const t=AUDIO.currentTime||0,end=Math.round(duration*30),f=Math.min(end,Math.floor(t*30));if(force||dirty||frame!==f){renderPanes(t);$('frame').textContent='F '+String(f).padStart(3,'0')+' / '+end;for(const [at,node] of accentNodes)node.classList.toggle('onBeat',t>=at-.03&&t<at+.22);frame=f;dirty=false}$('clock').textContent=stamp(t);$('seek').value=t;lyrics(t)}
function tick(){if(!AUDIO.paused||dirty)draw();requestAnimationFrame(tick)}
function jump(t){t=Math.min(duration,Math.max(0,t));if(AUDIO.readyState)AUDIO.currentTime=t;else{const v=serial;AUDIO.addEventListener('loadedmetadata',()=>{if(serial===v)AUDIO.currentTime=t},{once:true})}dirty=true;draw(true)}
$('copyArrays').onclick=async()=>{const btn=$('copyArrays'),text=ChoreographyScore.currentJSON(AUDIO.currentTime||0);if(!text)return;
 let copied=false;try{await navigator.clipboard.writeText(text);copied=true}catch{const box=el('textarea');box.className='copyBuffer';box.value=text;document.body.append(box);try{box.select();copied=document.execCommand('copy')}catch{}finally{box.remove();btn.focus({preventScroll:true})}}
 clearTimeout(copyFeedback);btn.textContent=copied?'已复制':'请选中原文复制';copyFeedback=setTimeout(()=>btn.textContent='复制当前',1600)};
const replayTag=r=>({'long-groove/no-full-hold':' · 无全身定格','long-groove/album-tails':' · 新编舞','long-groove/continuous-tails':' · 收尾修复版','long-groove/continuous-1':' · 连贯版'}[r.strategy]||'');

function showRecords(){
 const list=$('records');list.replaceChildren();
 $('tally').textContent=rows.filter(r=>r.status==='ready').length+' 条可回放 / '+rows.length+' 条记录';
 for(const [i,r] of rows.entries()){
  if(!safeId(r.id))continue;
  const b=el('button',null,'record'+(r.id===activeId?' selected':''));b.dataset.id=r.id;
  b.append(el('span',String(i+1).padStart(2,'0'),'num'),el('b',r.title+(r.style?' · '+r.style:'')),
   el('small',r.status==='ready'?r.duration+' 秒 · '+r.count+' 舞句':RequestTiming.stage(r.status,r)));
  b.title=date(r.created)+' · '+(r.error||'');
  b.onclick=async()=>{
    if(r.status!=='ready'){details(r);note(r.error||RequestTiming.stage(r.status,r));return}
    await select(r.id);document.querySelector('.workspace').scrollIntoView({behavior:'smooth',block:'start'});play()
  };list.append(b);
 }
}
function details(r){
 $('recordName').textContent=r.title+(r.style?' · '+r.style:'');
 $('desc').textContent=date(r.created)+'（北京时间） · '+(r.duration==null?'':r.duration+' 秒 · ')+r.model+' / '+r.thinkingLevel;
 RequestTiming.archive(r);ModelBilling.archive(r);
}

async function select(id,at=0){if(!safeId(id))return;const r=rows.find(x=>x.id===id);if(!r||r.status!=='ready')return;const s=++serial;AUDIO.pause();take=null;raw=null;ChoreographyScore.clear();$('lyric').replaceChildren();$('cue').textContent='等待读取舞谱…';notes('set',null);accentPanel(null);activeId=id;duration=r.playbackDuration??r.duration;$('seek').max=duration;$('durationLabel').textContent=duration.toFixed(2)+' s';frame=-1;note('');$('play').disabled=true;showRecords();details(r);$('song').textContent=r.title+(r.style&&r.style!=='跟随音乐'?' · '+r.style:'')+replayTag(r);$('source').textContent=timefmt(r.start)+' – '+timefmt(r.start+r.duration)+'　/　'+(r.artist||'录音')+(r.thinkingLevel?'　·　'+r.model+' / '+r.thinkingLevel:'');AUDIO.src=url(id,'audio.m4a');AUDIO.load();AUDIO.loop=userLoop;AUDIO.playbackRate=+$('speed').value;
 try{const js=await loadTake(id);if(s!==serial)return;raw=js;if(!cache.has(id))cache.set(id,Deck3D.unpack(js));take=cache.get(id);accentPanel(raw.direction);notes('set',raw.direction,r);lines();jump(at);dirty=true;draw(true);$('play').disabled=false;history.replaceState(null,'','#'+id)}catch(e){if(s===serial)note('没有读到这次回放：'+e.message)}}
document.querySelectorAll('button[data-count]').forEach(b=>b.onclick=()=>changeLayout(+b.dataset.count));$('filter').onchange=e=>{selectedFilter=e.target.value;try{localStorage.setItem('kinetic-score-track',selectedFilter)}catch{}if(raw)lines()};$('follow').onchange=()=>lyrics(AUDIO.currentTime,true);
const play=()=>{if(!take)return;if(AUDIO.ended)jump(0);AUDIO.play().catch(()=>note('播放没有启动，请再点一次播放。'))};$('play').onclick=()=>AUDIO.paused?play():AUDIO.pause();$('restart').onclick=()=>jump(0);$('seek').oninput=e=>jump(+e.target.value);
$('loop').onclick=e=>{AUDIO.loop=userLoop=!userLoop;e.currentTarget.setAttribute('aria-pressed',userLoop)};$('speed').onchange=e=>AUDIO.playbackRate=+e.target.value;const volumeKey='kinetic-deck-music-volume';try{const savedVolume=localStorage.getItem(volumeKey);if(savedVolume!==null&&Number.isFinite(+savedVolume))$('volume').value=Math.max(0,Math.min(1,+savedVolume))}catch{}AUDIO.volume=+$('volume').value;$('volumeValue').value=Math.round(AUDIO.volume*100)+'%';$('volume').oninput=e=>{AUDIO.volume=+e.target.value;$('volumeValue').value=Math.round(AUDIO.volume*100)+'%';try{localStorage.setItem(volumeKey,e.target.value)}catch{}};AUDIO.onplay=()=>$('play').textContent='Ⅱ 暂停';AUDIO.onpause=()=>{$('play').textContent='▶ 播放';draw(true)};AUDIO.onseeked=()=>draw(true);AUDIO.onended=()=>draw(true);AUDIO.onerror=()=>{if(AUDIO.getAttribute('src'))note('原声读取失败，请重新选择这条记录。')};
try{const choice=new URLSearchParams(location.search).get('score')||localStorage.getItem('kinetic-score-track');if([...$('filter').options].some(o=>o.value===choice))$('filter').value=selectedFilter=choice}catch{}
const castChoice=(new URLSearchParams(location.search).get('cast')||'').split(',');
if(castChoice.length<=MAX_PANES&&castChoice.every(id=>Object.hasOwn(models,id))){layout=castChoice.length;layoutModels=castChoice.slice()}
else {const n=Number(new URLSearchParams(location.search).get('windows'));if(Number.isInteger(n)&&n>=1&&n<=MAX_PANES)layout=n}
const savedAngles=new URLSearchParams(location.search).get('angles')?.split(',').map(Number);
if(savedAngles?.length===layout&&savedAngles.every(x=>Number.isInteger(x)&&x>=0&&x<views.length))angles=savedAngles;
for(let i=1;i<=MAX_PANES;i++)$('paneCount').append(new Option(i+' 窗',String(i)));
$('paneCount').onchange=e=>changeLayout(Number(e.target.value));
$('rosterOrder').onclick=()=>{layoutModels=[];angles=[];changeLayout(layout);note('已按角色名单重新排窗，播放位置保留。')};
let previousScroll=0;
function stageSize(large,syncLink=true){
 if(large)previousScroll=scrollY;
 document.body.classList.toggle('stage-large',large);
 const btn=$('stageSize');btn.textContent=large?'退出放大':'放大舞台';btn.setAttribute('aria-pressed',String(large));
 if(!large){scrollTo(0,previousScroll);btn.focus({preventScroll:true})}
 arrangeScreens();dirty=true;if(syncLink)updateStageLink()
}
$('stageSize').onclick=()=>stageSize(!document.body.classList.contains('stage-large'));
document.addEventListener('keydown',e=>{if(!e.defaultPrevented&&e.key==='Escape'&&document.body.classList.contains('stage-large')){e.preventDefault();stageSize(false)}});
if(new URLSearchParams(location.search).get('stage')==='large')stageSize(true,false);
new ResizeObserver(arrangeScreens).observe($('screens'));

let historySignature='';
async function refresh(){
 try {
  const res=await fetch('/api/history',{cache:'no-store'});if(!res.ok)throw Error(res.status);
  const next=await res.json(),sign=JSON.stringify(next);if(historySignature!==sign){rows=next;historySignature=sign;showRecords()}
  if(!activeId){
   const hash=location.hash.slice(1),r=rows.find(x=>x.id===hash&&x.status==='ready')||rows.find(x=>x.status==='ready');
   if(r){const at=Number(new URLSearchParams(location.search).get('at'));await select(r.id,hash===r.id&&Number.isFinite(at)?at:0)}
   else {$('song').textContent='暂时没有回放';note('请先迁入回放或新建调度。')}
  }
 } catch(e) {note('调度记录读取失败：'+e.message)}
}
changeLayout(layout,false);refresh();setInterval(()=>{if(!document.hidden)refresh()},6000);requestAnimationFrame(tick);

window.addEventListener('hashchange',()=>{const id=location.hash.slice(1);if(id!==activeId&&safeId(id)&&rows.some(r=>r.id===id&&r.status==='ready'))select(id)});
function panesReady(){return !!take&&(wall?wall.rendered(take).every(Boolean):slots.every(s=>!!s.view&&(!s.view.ready||s.view.ready(take))))}
function panePhysics(){return wall?wall.physics():slots.map(({model,view})=>({id:model,...view?.physics?.()}))}
window.desk={select,draw,jump,changeLayout,captureAt(t){if(!panesReady())throw Error('人物画面未就绪：'+JSON.stringify(panePhysics().filter(p=>p.state&&p.state!=='ready')));renderPanes(t)},physics:panePhysics,panes:()=>wall?wall.panes():slots.map(s=>s.host.querySelector('canvas')),ready:panesReady,status:()=>({id:activeId,t:AUDIO.currentTime,layout,frame,active,track:raw?.direction,rendered:wall?wall.rendered():slots.map(s=>!!s.view)})};
