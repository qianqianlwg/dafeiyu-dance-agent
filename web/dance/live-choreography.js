// A read-only view of the archived playback instructions. The soundtrack is the only clock.
window.ChoreographyScore=(()=>{
 let rows=[],source=null,last='',focusKey='',empty='',dataMode=false;
 const finite=Number.isFinite,fmt=v=>v.toFixed(2),els=(tag,cls,txt)=>{const e=document.createElement(tag);e.className=cls;e.textContent=txt;return e};
 function mount(d,seconds,seek,archiveState){
  source=d;last=null;focusKey='';rows=[];dataMode=!!archiveState;
  empty=dataMode?(archiveState.message||'没有与本次渲染对应的原始数组。'):'这条回放没有保存分段编舞指令。可切回「全部部位」查看已有记录。';
  const items=x=>Array.isArray(x)?x.filter(r=>r&&typeof r==='object'):[];
  const cues=items(d.cues),moves=items(d.movePlayback),layers=items(d.layers);
  const add=(r,kind,title,body,t0,t1,info)=>{if(!finite(t0)||!finite(t1)||t1<=t0)return;const array=dataMode?ScoreArrays.find(archiveState.score,r,kind==='点缀'):null;if(dataMode&&!array)return;rows.push({r,kind,title,body:body||'',t0,t1,info,array})};
  for(const r of moves)if(r.status==='played'){
   const cue=cues.find(x=>x.at===r.at||x.t===r.t);
   add(r,'主舞句',r.title,r.idea?'':r.cue||cue?.watch||r.display,r.start,r.end,[r.event&&'领拍：'+r.event,finite(r.t)&&'重拍 '+fmt(r.t)+' s',r.holdSeconds>0&&r.hold!=='无'&&r.hold+'定格 '+r.holdSeconds+' s'].filter(Boolean).join(' · '));
  }
  if(!dataMode&&d.standingOutro){const r=d.standingOutro;add(r,'本地收尾',r.title,'音乐结束后放松手臂，平滑回到自然站姿',r.start,r.end,'不调用模型 · 不使用动作库');}
  for(const r of layers)add(r,'点缀',r.title,r.cue,r.start,r.end,[r.side,finite(r.strength)&&'力度 '+Math.round(r.strength*100)+'%'].filter(Boolean).join(' · '));
  rows.sort((a,b)=>a.t0-b.t0||Number(a.kind==='点缀')-Number(b.kind==='点缀'));
  const list=document.getElementById('lyric'),frag=document.createDocumentFragment();list.classList.add('choreographic');list.setAttribute('aria-label','编舞指令：按时间高亮，点击跳到起点');
  for(const [i,x] of rows.entries()){
   const btn=els('button','line choreoRow','');btn.type='button';btn.dataset.kind=x.kind;btn.dataset.start=x.t0;btn.dataset.end=x.t1;
   const time=els('time','',fmt(x.t0)),body=els('div','','');body.append(els('em','',x.kind+'　'+fmt(x.t0)+'–'+fmt(x.t1)+' s'),els('b','',x.title));
   if(dataMode){ScoreArrays.content(body,x.array);const origin=x.kind==='主舞句'&&ScoreArrays.find(archiveState.original,x.r,false);if(origin&&origin[7]==='全身'&&origin[8]>0&&x.r.hold==='无')body.append(els('small','arrayOverride','原谱：全身定格 '+origin[8]+' 秒 → 本版：不定格。说明文字保留原文。'))}else body.append(els('span','choreoText',x.body),els('small','choreoMeta',x.info));
   if(x.r.sound)body.append(els('span','choreoText','听感：'+x.r.sound));
   if(finite(x.r.speed))body.append(els('span','choreoText','速度：'+x.r.speed+'/10'));
   if(x.r.idea)body.append(els('span','choreoText','构想：'+x.r.idea));
   btn.append(time,body);btn.onclick=()=>seek(x.t0);x.node=btn;x.index=i;frag.append(btn);
  }
  if(!rows.length)frag.append(els('p','choreoEmpty',empty));list.replaceChildren(frag)
 }
 function tick(t,force,follow){
  if(!source)return;const active=rows.filter(x=>x.t0<=t&&t<x.t1);
  const sections=source.musicPlan?.sections,section=Array.isArray(sections)?sections.find(x=>x.from<=t&&t<x.to):null;
  const hk=active.filter(x=>x.kind==='主舞句'&&finite(x.r.t)&&Math.abs(t-x.r.t)<(x.r.holdSeconds>0?x.r.holdSeconds/2:.075)).map(x=>x.index),ids=active.map(x=>x.index).join(','),key=ids+'|'+hk.join(',')+'|'+(section?.from??'')+'|'+(t>=rows.at(-1)?.t1);
  if(!force&&last===key)return;last=key;
  if(dataMode){document.getElementById('copyArrays').disabled=active.length===0;const hold=active.find(x=>x.kind==='主舞句'&&x.r.holdSeconds>0&&x.r.hold!=='无'&&hk.includes(x.index)),n=document.getElementById('holdNotice');n.hidden=!hold;if(hold)n.textContent=hold.r.hold+'定格中 · '+hold.r.holdSeconds+' 秒'}
  for(const x of rows){const on=active.includes(x);x.node.classList.toggle('active',on);x.node.classList.toggle('prev',x.t1<=t);x.node.classList.toggle('onHit',hk.includes(x.index));x.node.setAttribute('aria-current',on?'time':'false')}
  const focus=active.at(-1)?.node;
  if(focus&&follow&&(force||focusKey!==ids)){const l=document.getElementById('lyric');l.scrollTo({top:focus.offsetTop-l.clientHeight*.35,behavior:force?'instant':'smooth'})}focusKey=ids;
  document.getElementById('cue').textContent=active.find(x=>x.r.sound)?.r.sound||section?.sound||active.map(x=>x.body).filter(Boolean).join('；')||(rows.length?'当前没有正在执行的舞句。':'未记录分段编舞。');
 }
 function clear(){source=null;rows=[];last=null;focusKey='';dataMode=false;const l=document.getElementById('lyric');l.classList.remove('choreographic');l.setAttribute('aria-label','按时间滚动的指令，点击跳到对应时刻')}
 function currentJSON(t){const a=dataMode?rows.filter(x=>x.t0<=t&&t<x.t1).map(x=>x.array):[];return a.length?JSON.stringify(a.length===1?a[0]:a,null,2):''}
 return {mount,tick,clear,currentJSON};
})();
