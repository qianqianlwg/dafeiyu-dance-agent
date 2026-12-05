(() => {
  'use strict';
  const $ = id => document.getElementById(id), api='/api/move-review';
  const fmt = n => '#' + String(n).padStart(3,'0');
  const state = row => row.withdrawn ? ['历史下架','off'] : !row.reviewed ? ['待审 · 不参与编舞',''] : row.enabled ? ['已审 · 开启','on'] : ['已停用','off'];
  const matches = {pending:r=>!r.reviewed&&!r.withdrawn, enabled:r=>r.enabled, passed:r=>r.reviewed&&r.enabled, disabled:r=>r.reviewed&&!r.enabled&&!r.withdrawn, withdrawn:r=>r.withdrawn};
  let all=[], visible=[], selected, token, saving=false, seq=0, rig=[], track, playing=false, frame=-1, anchor=0, start=0, duration=0, angle=0, motionRequest;
  function notice(id,text,error=false){const el=$(id);el.textContent=text;el.dataset.error=String(error);}
  async function request(url,options){
    const response=await fetch(url,options);
    if(!response.ok){
      let body;try{body=await response.json();}catch{}
      throw Error(body?.error||`请求失败（HTTP ${response.status}）`);
    }
    return response.json();
  }
  function summary(){
    const counts=[`${all.length} 个动作版本`,`${all.filter(matches.pending).length} 待审`,`${all.filter(matches.passed).length} 已审开启`,`${all.filter(matches.disabled).length} 已停用`,`${all.filter(matches.withdrawn).length} 历史下架`];
    $('summary').replaceChildren(...counts.map(text=>Object.assign(document.createElement('span'),{textContent:text})));
  }
  function filters(){
    const q=$('query').value.trim().toLowerCase(), group=$('group').value, status=$('status').value;
    return all.filter(r=>(!group||r.group===group)&&(!q||[r.title,fmt(r.no),r.no,r.group,r.source,r.credit,r.id,r.take].some(x=>String(x).toLowerCase().includes(q)))&&(!status||matches[status](r)));
  }
  function list(){
    visible=filters();$('count').textContent=`匹配 ${visible.length} / ${all.length} 个版本`;
    if(!visible.length){$('items').replaceChildren(Object.assign(document.createElement('div'),{className:'empty',textContent:'没有匹配的动作。'}));controls();return;}
    const scroll=$('items').scrollTop;
    $('items').replaceChildren(...visible.map(r=>{
      const b=document.createElement('button');b.type='button';b.className='row';b.dataset.no=r.no;b.setAttribute('aria-current',String(r===selected));
      const [label,tone]=state(r), t=Object.assign(document.createElement('span'),{className:'tag',textContent:label});t.dataset.tone=tone;
      b.append(Object.assign(document.createElement('span'),{textContent:`${fmt(r.no)}  ${r.title}`}),t,Object.assign(document.createElement('small'),{textContent:`${r.group} · ${r.seconds.toFixed(2)} 秒${r.research?' · 研究限定':''}`}));
      b.onclick=()=>select(r);return b;
    }));
    $('items').scrollTop=scroll;controls();
  }
  function controls(){
    const r=selected, locked=!r||r.withdrawn||saving;
    $('pass').disabled=locked||(r.reviewed&&r.enabled);$('off').disabled=locked||(r.reviewed&&!r.enabled);$('reset').disabled=locked||!r.reviewed;
    $('prev').disabled=!r||!visible.some(x=>x.no<r.no);$('next').disabled=!r||!visible.some(x=>x.no>r.no);
    $('nextPending').disabled=!all.some(x=>x!==r&&matches.pending(x)&&(!$('group').value||x.group===$('group').value));
  }
  function detail(){
    const r=selected;if(!r)return;
    $('title').textContent=r.title;$('meta').textContent=`${fmt(r.no)} / ${r.group} / ${r.take}`;
    const [label,tone]=state(r), badge=$('badge');badge.hidden=false;badge.textContent=label;badge.dataset.tone=tone;
    $('source').textContent=[r.credit||r.source,r.record,`${r.seconds.toFixed(2)} 秒`].filter(Boolean).join(' · ');
    const special=$('special');special.hidden=!r.withdrawn&&!r.research;special.textContent=r.withdrawn?'此版本此前已下架，仅供复查，不能在这里重新启用。':'研究限定素材：本工作台可查看，不送入编舞模型。';
  }
  function draw(f){
    if(!track||f===frame)return;frame=f;rig.forEach(v=>v.draw(track,f/30));$('seek').value=f;
    $('clock').textContent=`${(f/30).toFixed(2)} / ${duration.toFixed(2)} 秒`;
  }
  function play(on){playing=on;anchor=Math.max(frame,0);start=performance.now();$('play').textContent=on?'暂停':'播放';}
  function loop(now){if(playing&&track)draw(Math.floor(anchor+Math.max(0,now-start)*.03)%(Number($('seek').max)+1));requestAnimationFrame(loop);}
  const ready=Promise.resolve().then(()=>Promise.all([Deck3D.make($('human'),'human'),Deck3D.make($('robot'),'porcelain')])).then(v=>{rig=v;return true;},()=>false);
  async function select(r,bring=false){
    if(!r||selected===r)return;
    selected=r;const ticket=++seq;motionRequest?.abort();motionRequest=new AbortController();track=null;frame=-1;angle=0;play(false);
    $('seek').value=0;$('clock').textContent='— / —';for(const id of ['seek','play','camera'])$(id).disabled=true;
    for(const id of ['human','robot'])$(id).style.visibility='hidden';
    notice('previewState','正在加载预览…');notice('feedback','');detail();list();
    if(bring){const el=$('items').querySelector(`[data-no="${r.no}"]`);el?.scrollIntoView({block:'nearest'});}
    try{
      const [motion,ok]=await Promise.all([request(`${api}/${r.no}/motion`,{signal:motionRequest.signal}),ready]);
      if(ticket!==seq)return;
      if(!ok)throw Error('3D 预览初始化失败');
      track=Deck3D.unpack(motion);rig.forEach(v=>v.view(angle));duration=(motion.source.n-1)/30;
      $('seek').max=motion.source.n-1;for(const id of ['seek','play','camera'])$(id).disabled=false;
      for(const id of ['human','robot'])$(id).style.visibility='visible';
      draw(0);play(true);notice('previewState','');
    }catch(e){if(ticket===seq)notice('previewState',e.message,true);}
  }
  async function change(enabled){
    const r=selected;if(!r||r.withdrawn||saving)return;saving=true;controls();notice('feedback','正在保存…');
    try{
      const patch=await request(api,{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Key':token},body:JSON.stringify({no:r.no,enabled})});
      Object.assign(r,patch);summary();list();detail();
      notice('feedback',`${fmt(r.no)} ${enabled===null?'已撤回审核，不参与编舞':enabled?'已通过并开启':'已停用'}`);
    }catch(e){notice('feedback',e.message,true);}finally{saving=false;controls();}
  }
  $('play').onclick=()=>{if(track)play(!playing);};
  $('seek').oninput=()=>{play(false);draw(Number($('seek').value));};
  $('camera').onclick=()=>{angle=angle===0?65:0;rig.forEach(v=>v.view(angle));const f=frame;frame=-1;draw(f);};
  $('pass').onclick=()=>change(true);$('off').onclick=()=>change(false);$('reset').onclick=()=>change(null);
  $('prev').onclick=()=>select([...visible].reverse().find(r=>r.no<selected.no),true);
  $('next').onclick=()=>select(visible.find(r=>r.no>selected.no),true);
  $('nextPending').onclick=()=>{
    const pending=all.filter(r=>r!==selected&&matches.pending(r)&&(!$('group').value||r.group===$('group').value));
    const r=pending.find(x=>!selected||x.no>selected.no)||pending[0];if(!r)return;
    $('status').value='pending';$('query').value='';select(r,true);
  };
  function refresh(){list();if(!visible.includes(selected)&&visible.length)select(visible[0]);}
  $('query').oninput=refresh;$('group').onchange=refresh;$('status').onchange=refresh;
  (async()=>{
    try{
      const data=await request(api);token=data.token;all=data.items;
      [...new Set(all.map(r=>r.group))].sort((a,b)=>a.localeCompare(b,'zh-CN')).forEach(g=>$('group').add(new Option(g,g)));
      summary();list();await select(all[0]);requestAnimationFrame(loop);
    }catch(e){$('summary').textContent='动作库读取失败：'+e.message;}
  })();
})();
