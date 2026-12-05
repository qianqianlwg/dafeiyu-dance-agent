(() => {
 const q=id=>document.getElementById(id),box=q('planPanel'),keys=q('planSeconds');
 let plan=null,dir=null,cur=-1,segment=-2,markers=[],actions=[],secs=[],sections=[],perMove=false;
 const finite=v=>typeof v==='number'&&Number.isFinite(v);
 function set(r,record){
  dir=r;plan=r?.musicPlan;cur=-1;segment=-2;markers=[];actions=[];sections=[];secs=[];keys.replaceChildren();box.hidden=true;
  if(!Array.isArray(plan?.seconds))return;
  // Saved scores use either {start,end} or {t}. Keep old scores playable without rewriting their files.
  perMove=(dir.movePlayback||[]).some(x=>x.status==='played'&&x.sound&&x.idea);
  const lines=perMove?dir.movePlayback.filter(x=>x.status==='played').map(x=>({start:x.start,end:x.end,sound:x.sound,idea:x.idea,speed:x.speed})):plan.seconds;
  secs=lines.filter(s=>s&&(finite(s.start)||finite(s.t))).map(s=>({...s,start:finite(s.start)?s.start:s.t})).sort((a,b)=>a.start-b.start);
  secs.forEach((s,i)=>{if(!finite(s.end)||s.end<=s.start)s.end=secs[i+1]?.start??Math.max(s.start+1,record?.duration||0)});
  if(!secs.length)return;box.hidden=false;
  sections=(Array.isArray(plan.sections)?plan.sections:[]).filter(x=>x&&finite(x.from)&&finite(x.to));
  actions=secs.map(()=>[]);
  for(const k of ['feet','arms','torso'])for(const a of dir[k]||[]){
   const i=Number(a.planRef?.slice(1));if(actions[i])actions[i].push({t:a.t,text:trackName[k]+' · '+lineText(k,a)});
  }
  for(const a of dir.movePlayback||[])if(a.status==='played')actions[perMove?secs.findIndex(s=>s.start===a.start):Math.floor(a.t)]?.push({t:a.t,text:'舞步 · '+a.title});
  for(const items of actions)items.sort((a,b)=>a.t-b.t);
  for(const s of secs){const b=el('button',perMove?s.start.toFixed(2):String(s.start).padStart(2,'0'));b.type='button';b.title=s.start+'–'+s.end+' 秒';b.setAttribute('aria-label','跳到第 '+s.start+' 秒');b.onclick=()=>jump(s.start);markers.push(b);keys.append(b)}
  tick(0);
 }
 function tick(t){
  if(!secs.length)return;const i=Math.max(0,secs.findLastIndex(s=>s.start<=t)),k=sections.findIndex(x=>x.from<=t&&t<x.to);
  const outro=dir.standingOutro,inOutro=outro&&t>=outro.start;
  if(inOutro&&cur===-3||!inOutro&&cur===i&&segment===k)return;segment=k;
  if(cur>=0)markers[cur].removeAttribute('aria-current');cur=i;markers[i].setAttribute('aria-current','time');
  // Reveal the active second within the strip without scrolling the stage or the page.
  if(keys.clientWidth){const strip=keys.getBoundingClientRect(),button=markers[i].getBoundingClientRect();
   if(button.left<strip.left||button.right>strip.right)keys.scrollLeft+=button.left-strip.left-(strip.width-button.width)/2;}
  if(inOutro){
   q('planTime').textContent=outro.start+'–'+outro.end+' 秒';q('planSound').textContent='音乐已结束';q('planIdea').textContent='本地平滑回到自然站姿';q('planSpeed').hidden=true;q('planCmd').textContent='收尾 · 不使用动作库素材';
   cur=-3;markers[i].removeAttribute('aria-current');return;
  }
  const s=secs[i],part=sections[k];q('planTime').textContent=s.start+'–'+s.end+' 秒';q('planSound').textContent=part?.sound||s.sound||'—';q('planIdea').textContent=part?.idea||s.idea||'—';
  const speed=q('planSpeed');speed.hidden=!finite(s.speed);speed.textContent=speed.hidden?'':'速度 '+s.speed+'/10';
  const c=q('planCmd');c.replaceChildren();if(!actions[i].length){c.textContent=perMove?'当前没有舞句。':'延续上一段姿态，本秒未下达新指令。';return}
  for(const a of actions[i])c.append(el('span',a.t.toFixed(2)+' s　'+a.text));
 }
 window.ScorePlan={set,tick};
})();
