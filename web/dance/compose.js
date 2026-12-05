(() => {
 const e=id=>document.getElementById(id);
 const form=e('dispatchForm'),button=e('send'),status=e('result'),replay=e('replay');
 let session;
 const state={queued:'排队中',extracting:'准备音频和已审动作图鉴',choreographing:'等待模型返回舞谱',solving:'本地解算动作和交接',ready:'可回放',failed:'未完成',unknown:'请求结果未知',interrupted:'进程已中断'};
 const terminal=['ready','failed','unknown','interrupted'];
 async function json(url,options) {
  const r=await fetch(url,{cache:'no-store',...options});
  const v=await r.json(); if(!r.ok)throw Error(typeof v.detail==='string'?v.detail:'请求失败 '+r.status); return v;
 }
 function mode(){return new FormData(form).get('mode')}
 function updateMode(){e('manual').hidden=mode()!=='manual'}
 form.onchange=updateMode;
 async function watch(id){
  try {
   const r=await json('/api/dance/status/'+encodeURIComponent(id));
   status.textContent=(state[r.status]||r.status)+(r.error?'：'+r.error:'')+(r.requestAttempts?' · '+r.model+' · 第 '+r.requestAttempts+' 次（'+(r.attemptLabel||'编舞')+'）':'');
   if(r.status==='ready'){replay.href='/dance#'+encodeURIComponent(id);replay.hidden=false}
   if(!terminal.includes(r.status))setTimeout(()=>watch(id),1800);else button.disabled=!session.configured;
  } catch(err){status.textContent='读取结果失败：'+err.message+'。可在调度台查看记录，不会重发请求。';button.disabled=!session.configured}
 }
 form.onsubmit=async ev=>{
  ev.preventDefault();if(!session?.configured)return;
  const manual=mode()==='manual', body={track_id:e('track').value,card:e('card').value};
  if(manual){body.start=e('start').valueAsNumber;body.seconds=e('seconds').valueAsNumber;
    if(!Number.isInteger(body.start)||!Number.isInteger(body.seconds)){status.textContent='请输入整秒开始位置与片长。';return}}
  button.disabled=true;replay.hidden=true;status.textContent='正在提交…';
  try {const r=await json('/api/dance/compose',{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Key':session.token},body:JSON.stringify(body)});watch(r.id)}
  catch(err){status.textContent=err.message+'；无自动重发。';button.disabled=false}
 };
 (async()=>{try {
  session=await json('/api/dance/session');
  e('track').replaceChildren(...session.tracks.map(t=>new Option(t.title+' · '+t.duration.toFixed(2)+' 秒',t.id)));
  e('connection').textContent=`ORCA · ${session.model} / ${session.thinking} · ${session.approvedCount} 条可选动作`+(session.configured?'':' · 尚未配置本机 ORCA 密钥');
  button.disabled=!session.configured||!session.tracks.length;
 }catch(err){e('connection').textContent=err.message}})();
})();
