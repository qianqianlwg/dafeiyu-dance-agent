import './live-stage.bundle.js';
'use strict';
const $=id=>document.getElementById(id),preview=new URLSearchParams(location.search).get('preview')==='1';
const transferParams=new URLSearchParams(location.hash.slice(1));
const transferTicket=!preview&&transferParams.get('output-transfer');
if(transferTicket){transferParams.delete('output-transfer');const hash=transferParams.toString();history.replaceState(null,'',location.pathname+location.search+(hash?'#'+hash:''));}
const cid=crypto.randomUUID().replaceAll('-',''),bus=new BroadcastChannel('live-director-v1');
const config=fetch('/api/session',{cache:'no-store'}).then(r=>{
  if(!r.ok)throw Error(`无法读取采集会话（HTTP ${r.status}）`);
  return r.json();
});
let catalogRequest;
function avatarCatalog(){
  if(!catalogRequest)catalogRequest=(async()=>{
    let lastError;
    for(let attempt=0;attempt<3;attempt++){
      if(attempt)await new Promise(resolve=>setTimeout(resolve,250*attempt));
      try{
        const r=await fetch('/api/avatars',{cache:'no-store',signal:AbortSignal.timeout(3500)});
        if(!r.ok)throw Error(`HTTP ${r.status}`);
        const info=await r.json();
        if(!info.avatars)throw Error('目录格式无效');
        return info.avatars;
      }catch(e){lastError=e;}
    }
    throw Error(`角色目录加载失败：${lastError?.message||'本机服务未响应'}`);
  })().catch(e=>{catalogRequest=null;throw e;});
  return catalogRequest;
}
const stateLabel=$('stage-state'),scene=$('scene'),caption=$('caption'),enable=$('enable');
const captionText=$('reef-caption-text')||caption;
const audio=preview?null:new Audio();
const overlay=window.LiveAudience;
const shutter=document.createElement('div');
shutter.className='reef-shutter';shutter.hidden=true;shutter.setAttribute('aria-hidden','true');$('frame').append(shutter);
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)');
let shutterAnimation=null,closing=false,playbackAbort=null;
function cancelShutter(){
  shutter.hidden=true;delete shutter.dataset.cut;
  const animation=shutterAnimation;shutterAnimation=null;animation?.cancel();
}
async function cutDance(direction,switchShot){
  if(document.hidden||reducedMotion.matches||!shutter.animate){switchShot();return true;}
  const enter=direction==='in'?'-110%':'110%',leave=direction==='in'?'110%':'-110%';
  const slide=(from,to,duration,easing)=>shutter.animate([
    {transform:`translateX(${from})`},{transform:`translateX(${to})`},
  ],{duration,easing,fill:'both'});
  const cover=slide(enter,'0%',230,'cubic-bezier(.35,0,.25,1)');
  shutterAnimation=cover;shutter.dataset.cut=`${direction}-cover`;shutter.hidden=false;
  try{
    await cover.finished;
    if(shutterAnimation!==cover)return false;
    switchShot();shutter.dataset.cut=`${direction}-hold`;
    // Keep the old composition covered until the new WebGL frame gets a chance to paint.
    await new Promise(resolve=>{
      const timer=setTimeout(resolve,80);
      requestAnimationFrame(()=>{clearTimeout(timer);resolve();});
    });
    if(shutterAnimation!==cover)return false;
    const reveal=slide('0%',leave,270,'cubic-bezier(.45,0,.3,1)');
    shutterAnimation=reveal;shutter.dataset.cut=`${direction}-reveal`;cover.cancel();
    await reveal.finished;
    if(shutterAnimation!==reveal)return false;
    cancelShutter();return true;
  }catch(e){
    if(e?.name==='AbortError')return false;
    cancelShutter();throw e;
  }
}
let renderedAvatar=null;
let stage=null;
let avatar='001',model=null,prepared=null,ready=false,armed=false,active=false,context,analyser,muteGain,samples;
let take=null,current=null,reported=null,rev=0,mouth=0,lastGood=performance.now(),stageEpoch=-1,finishPayload=null;
let playback=null,remoteClock=0,lastPulse=0,blocked=false,localStop=false,preparingPose=false;
if(preview)document.body.classList.add('is-preview');
if(audio){audio.preload='auto';audio.playbackRate=1;audio.addEventListener('ended',()=>{if(current&&audio.ended){if(current.kind==='dance')void closeDance();else finish();}});audio.addEventListener('error',()=>{if(current&&audio.error&&audio.src)finish('音频无法播放');});}
function banner(msg=''){stateLabel.textContent=msg;stateLabel.hidden=!msg;}
async function post(action,data={}){const {token}=await config;const response=await fetch('/api/output/'+action,{method:'POST',signal:AbortSignal.timeout(1600),headers:{'Content-Type':'application/json','X-Live-Key':token},body:JSON.stringify({client:cid,...data})});if(!response.ok)throw Error('输出服务拒绝');return response.json();}
const takes=new Map();
function loadTake(id){
  if(!/^\d{8}T\d{6}Z-[a-f0-9]{10}$/.test(id))return Promise.reject(Error('舞谱编号无效'));
  if(!takes.has(id)){
    if(takes.size>=8)takes.delete(takes.keys().next().value);
    takes.set(id,new Promise((resolve,reject)=>{
      const s=document.createElement('script');s.src=`/media/dance/${id}/replay.js`;
      s.onload=()=>{try{const raw=window.STUDIO_TAKES?.[id];if(!raw)throw Error('舞谱未返回');
        delete window.STUDIO_TAKES[id];resolve(LiveStage.unpack(raw));}catch(e){reject(e)}finally{s.remove()}};
      s.onerror=()=>{s.remove();reject(Error('舞谱读取失败'))};document.head.append(s);
    }).catch(e=>{takes.delete(id);throw e}));
  }
  return takes.get(id);
}
async function waitForPose(rig,take,valid=()=>true){
  if(!rig.canRender)return valid();
  const until=performance.now()+20000;
  while(valid()){
    if(rig.canRender(take))return true;
    if(performance.now()>until)throw Error('角色动作准备超时');
    await new Promise(resolve=>setTimeout(resolve,65));
  }
  return false;
}
async function make(number){
  const {avatars,rehearsal_take}=await config;
  const entry=avatars?.[number]||(rehearsal_take?(await avatarCatalog())[number]:null);
  if(!entry||!entry.live)throw Error('角色不在直播白名单');
  let rig;
  try{
    const stand=entry.renderer==='mmd'?await loadTake(rehearsal_take):null;
    rig=await LiveStage.load(entry,stand?idleTake(stand):null);
    stage?.validate(rig);
    await waitForPose(rig);
    if(!rig.idle(0))throw Error('角色待机姿势未就绪');
    return {rig,number,entry};
  }catch(e){rig?.dispose();throw e;}
}
const idleFrames=new WeakMap();
function idleTake(take){
  if(!idleFrames.has(take)){
    const h=take.h;
    const q=h.q.slice(-88),p=h.p.slice(-3);p[0]=p[2]=0;
    idleFrames.set(take,{h:{...h,n:1,q,p,follow:[[0,0]]}});
  }
  return idleFrames.get(take);
}
function destroy(x){x?.rig.dispose();}
function swapTo(next){
  if(!stage.paint(next.rig,()=>next.rig.idle(0)))throw Error('角色待机姿势未就绪');
  const old=model;model=next;avatar=next.number;renderedAvatar=avatar;document.body.dataset.avatar=avatar;
  $('stage-credit').textContent=next.entry.credit||'模型：水原镜 · 非商业';
  overlay?.role?.(next.entry.name);destroy(old);
}
async function boot(){
  try{const initial=await make('001');stage=LiveStage.create(scene,initial.rig);swapTo(initial);ready=true;banner();
    if(!preview){enable.hidden=false;if(transferTicket)await transferOutput();}
  }catch(e){banner('角色加载失败：'+e.message);}
}
function clear(){rev++;cancelShutter();closing=false;playbackAbort?.abort();playbackAbort=null;current=null;take=null;playback=null;preparingPose=false;remoteClock=0;caption.hidden=true;mouth=0;if(audio){audio.pause();audio.removeAttribute('src');audio.load();}document.body.dataset.mode='idle';}
function finish(error){if(!current||preview)return;const id=current.id;reported=id;finishPayload={id,error:error||''};clear();}
async function closeDance(){
  if(closing||!current||!take)return;
  closing=true;const version=rev;
  try{
    const done=await cutDance('out',()=>{take=null;document.body.dataset.mode='idle';caption.hidden=true;});
    if(!done||rev!==version)return;
    if(preview)clear();else finish();
  }catch(e){if(rev===version){if(preview)clear();else finish(e.message);}}
}
function waitForDanceAudio(signal){
  if(!audio||audio.readyState>=3)return Promise.resolve();
  return new Promise((resolve,reject)=>{
    const settle=error=>{clearTimeout(timer);events.abort();error?reject(error):resolve();};
    const events=new AbortController(), options={once:true,signal:events.signal};
    const timer=setTimeout(()=>settle(Error('音源准备超时')),10000);
    audio.addEventListener('canplay',()=>settle(),options);
    audio.addEventListener('error',()=>settle(Error('音频无法播放')),options);
    signal.addEventListener('abort',()=>settle(new DOMException('播放已取消','AbortError')),options);
    if(signal.aborted)settle(new DOMException('播放已取消','AbortError'));
    else if(audio.error)settle(Error('音频无法播放'));
  });
}
async function start(item,clock){
  if(current?.id===item?.id)return;
  if(preview&&!item&&current?.kind==='dance'&&(take||closing)){void closeDance();return;}
  clear();if(!item||item.id===reported||!ready||blocked||(audio&&!active))return;
  current=item;const version=rev;
  const controller=new AbortController();playbackAbort=controller;
  try{
    if(item.kind==='dance'){
      document.body.dataset.mode='preparing';
      if(audio)audio.src=`/media/dance/${item.take_id}/audio.m4a`;
      const t=await loadTake(item.take_id);if(rev!==version)return;
      if(model.rig.canRender){
        // Keep the last idle frame visible. Drawing a different pose while waiting would cancel the bake.
        preparingPose=true;document.body.dataset.mode='preparing';
        try{if(!await waitForPose(model.rig,t,()=>rev===version))return;}
        finally{if(rev===version)preparingPose=false;}
      }
      if(rev!==version)return;
      await waitForDanceAudio(controller.signal);if(rev!==version)return;
      const selectShot=()=>{take=t;caption.hidden=true;document.body.dataset.mode='dance';};
      // Monitoring an already-playing dance should join it rather than replay the intro.
      if(preview&&clock?.id===item.id&&clock.at>.25){remoteClock=clock.at;selectShot();}
      else if(!await cutDance('in',selectShot)||rev!==version)return;
    }
    if(rev!==version)return;
    playback={began:performance.now(),deadline:performance.now()+12000,lastProgress:performance.now(),clock:0};
    if(audio&&item.kind!=='hold'){
      if(item.kind==='speech')audio.src=`/media/voice/${item.voice_id||item.id}.wav`;
      await audio.play();if(rev!==version)return;
    }
    captionText.textContent=overlay&&item.kind==='dance'?'':item.title;caption.hidden=overlay?item.kind!=='speech':false;document.body.dataset.mode=item.kind;
  }catch(e){if(rev===version){if(preview){banner(e.message);clear();}else finish(e.message);}}
}
let preloading='', wantedSwap='';
async function preload(swap){
  if(preloading===swap.id||(prepared?.id===swap.id&&swap.ready))return;
  preloading=swap.id;
  const valid=()=>!blocked&&active&&wantedSwap===swap.id;
  try{
    if(prepared?.id!==swap.id){
      let next;
      try{next=await make(swap.avatar_no);}
      catch(e){
        if(valid()){
          const error=String(e?.message||'角色未能加载').slice(0,160);
          console.error(`角色 ${swap.avatar_no} 预加载失败：${error}`);
          try{await post('preloaded',{id:swap.id,ok:false,error});}catch{}
        }
        return;
      }
      if(!valid()){destroy(next);return;}
      destroy(prepared?.model);prepared={id:swap.id,model:next};
    }
    if(valid()){
      // A lost acknowledgement is not a model failure. The next heartbeat retries it.
      try{await post('preloaded',{id:swap.id,ok:true});}catch{}
    }
  }finally{if(preloading===swap.id)preloading='';}
}
let updating='';
function apply(s){
  if(s.epoch<stageEpoch)return;
  stageEpoch=s.epoch;wantedSwap=s.swap?.id||'';blocked=s.hold||localStop;lastGood=performance.now();if(muteGain)muteGain.gain.value=s.mute?0:1;
  if(s.avatar!==avatar && !s.current && updating!==s.avatar){
    if(prepared?.model.number===s.avatar){swapTo(prepared.model);prepared=null;}
    else if(preview||active){updating=s.avatar;make(s.avatar).then(model=>swapTo(model)).catch(e=>banner(e.message)).finally(()=>{updating='';});}
  }else if(s.avatar!==avatar&&prepared?.model.number===s.avatar&&current===null){swapTo(prepared.model);prepared=null;}
  if(prepared&&s.avatar!==prepared.model.number&&s.swap?.id!==prepared.id){destroy(prepared.model);prepared=null;}
  if(s.swap&&active&&!blocked)preload(s.swap);
  overlay?.update(s.audience,s.clock);
  if(blocked){if(current)clear();}else start(s.current,s.clock);
}
let canClaim=false,claiming=false;
function showOutputStatus(s){
  active=s.active===true;
  canClaim=!active&&s.can_claim===true;
  enable.textContent=canClaim?'接管闲置输出':'启用观众输出';
  enable.hidden=!canClaim;
  if(active){banner();apply(s);}
  else{clear();banner(canClaim?'已有旧输出页在线，可接管闲置输出':'已有另一个观众输出页启用');}
}
async function tick(){
  try{
    if(preview){const r=await fetch('/api/stage',{cache:'no-store',signal:AbortSignal.timeout(1600)});if(r.ok)apply(await r.json());}
    else if(armed){
      if(finishPayload){const done=finishPayload;const s=await post('finish',done);if(finishPayload===done)finishPayload=null;if(s.active){active=true;apply(s);}}
      if(!claiming)showOutputStatus(await post('heartbeat',{rendered_avatar:renderedAvatar,...(current&&audio?{id:current.id,at:audio.currentTime,total:audio.duration}:{})}));
    }else if(overlay){
      const r=await fetch('/api/stage',{cache:'no-store',signal:AbortSignal.timeout(1600)});
      if(r.ok)overlay.update((await r.json()).audience);
    }
  }catch{if(performance.now()-lastGood>2000){clear();if(armed)banner('直播台断开，已停止播放');}}
  finally{setTimeout(tick,preview?450:240);}
}
async function enableAudio(){
  if(!context){context=new AudioContext();const input=context.createMediaElementSource(audio);analyser=context.createAnalyser();analyser.fftSize=512;const gain=context.createGain();muteGain=gain;samples=new Float32Array(analyser.fftSize);input.connect(analyser);analyser.connect(gain);gain.connect(context.destination);}
  const resumed=await Promise.race([context.resume().then(()=>context.state==='running'),new Promise(resolve=>setTimeout(()=>resolve(false),2000))]);
  if(!resumed)throw Error('浏览器要求先启用音频');
}
async function transferOutput(){
  claiming=enable.disabled=true;
  try{
    await enableAudio();
    const s=await post('claim',{ticket:transferTicket});
    if(!s.active){banner(s.reason==='invalid_transfer'?'本次采集交接已失效':'舞台已忙，未接管输出');return;}
    armed=true;showOutputStatus(s);
  }catch(e){banner('未自动接管：'+e.message);}
  finally{claiming=enable.disabled=false;}
}
enable.onclick=async()=>{
  if(armed&&canClaim){
    claiming=enable.disabled=true;
    try{
      const s=await post('claim');
      if(s.active)showOutputStatus(s);
      else banner('正在播放或预加载，请空闲后再接管');
    }catch(e){banner('接管失败：'+e.message);}
    finally{claiming=enable.disabled=false;}
    return;
  }
  enable.disabled=true;
  try{await enableAudio();armed=true;enable.hidden=true;}
  catch(e){banner('浏览器未启用音频：'+e.message);}finally{enable.disabled=false;}
};
bus.onmessage=ev=>{const m=ev.data;if(m.control==='stop'){localStop=true;blocked=true;clear();setTimeout(()=>{localStop=false;},1000);}else if(m.control==='resume'){localStop=false;}else if(m.control==='mute'&&muteGain){muteGain.gain.value=m.value?0:1;}else if(preview&&m.id===current?.id){remoteClock=m.time;mouth=m.mouth;}};
window.addEventListener('pagehide',()=>{if(active)config.then(({token})=>fetch('/api/output/detach',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-Live-Key':token},body:JSON.stringify({client:cid})})).catch(()=>{});});
function paint(ms){
  overlay?.player(document.body.dataset.mode==='dance'?current:null,audio?.currentTime??(remoteClock||overlay.clockFor(current,'at')),audio?.duration??overlay.clockFor(current,'total'),preview?!!(remoteClock>0||overlay.clockFor(current,'at')>0):!!(audio&&!audio.paused&&!audio.ended&&!audio.seeking&&audio.readyState>=3));
  if(model&&!preparingPose){try{
    if(audio&&current&&current.kind!=='hold'&&playback&&!closing){if(audio.currentTime>playback.clock){playback.clock=audio.currentTime;playback.lastProgress=ms;}
      if(ms>playback.deadline&&ms-playback.lastProgress>7500)finish('音频未开始或停止推进');}
    let drawn;
    if(current?.kind==='dance'&&take){const t=audio?audio.currentTime:remoteClock;drawn=stage.paint(model.rig,()=>model.rig.poseAt(take,t),take,t);}
    else{if(audio&&current?.kind==='speech'&&!audio.paused&&analyser){analyser.getFloatTimeDomainData(samples);let energy=0;for(const x of samples)energy+=x*x;const v=Math.min(1,Math.max(0,(Math.sqrt(energy/samples.length)-.008)*7.5));mouth+=(v-mouth)*.36;}else if(audio)mouth*=.7;drawn=stage.paint(model.rig,()=>model.rig.idle(ms/1000,mouth));}
    renderedAvatar=drawn===false?null:model.number;
    if(audio&&active&&current&&ms-lastPulse>85){lastPulse=ms;bus.postMessage({id:current.id,time:audio.currentTime,mouth});}
  }catch(e){renderedAvatar=null;banner('舞台渲染错误：'+e.message);if(current&&!preview)finish(e.message);}}
  requestAnimationFrame(paint);
}
boot();tick();requestAnimationFrame(paint);
