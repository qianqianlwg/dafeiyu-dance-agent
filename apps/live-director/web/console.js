'use strict';
const $=id=>document.getElementById(id), element=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e};
const channel=new BroadcastChannel('live-director-v1');
const session=fetch('/api/session').then(r=>r.json());
session.then(s=>{if(s.rehearsal_take&&$('cast-link'))$('cast-link').hidden=false;}).catch(()=>{});
const names={dance:'舞蹈',speech:'口播',hold:'互动停点'}, statuses={pending:'待播',playing:'播放中',done:'已完成',failed:'未播完',stopped:'已停止'};
let douyinChecking=false;
const labels={queued:'已加入节目单',already_queued:'节目已在待播列表',not_found:'没有找到符合条件的资源',accepted:'已交给导演',paused:'已接收，AI 已暂停',duplicate:'重复事件已忽略',submitted:'编舞已提交，不会自动播出',in_flight:'已有编舞任务',lyrics_required:'未取得同步歌词，取歌已停止',existing:'已在曲库',ok:'操作已完成'};
let current=null, selected='', tab='comments', mode='dance', listKey='', feedKey='', noticeTimer, jobsTimer;
const fmt=n=>Number.isFinite(n)?`${String(Math.floor(n/60)).padStart(2,'0')}:${String(Math.max(0,Math.floor(n%60))).padStart(2,'0')}`:'—';
const notice=s=>{$('notice').textContent=s;for(const pair of [['add-dialog','add-status'],['source-dialog','source-status']])if($(pair[0]).open)$(pair[1]).textContent=s;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>{$('notice').textContent=''},6400)};
const signal=(id,txt,style='')=>{const e=$(id);e.textContent=txt;e.classList.toggle('good',style==='good');e.classList.toggle('bad',style==='bad')};
async function get(path){const r=await fetch('/api/'+path,{cache:'no-store',signal:AbortSignal.timeout(5000)});if(!r.ok)throw Error('本机服务未响应');return r.json()}
async function post(path,data){const {token}=await session;const r=await fetch('/api/'+path,{method:'POST',headers:{'X-Live-Key':token,'Content-Type':'application/json'},body:JSON.stringify(data)});const x=await r.json();if(!r.ok)throw Error(x.message||x.status);return x}
async function refresh(){try{const s=await get('state');render(s);return s}catch{
 signal('gateway','本机服务未响应','bad');signal('douyin-status','抖音状态未知');signal('source-open','弹幕状态未知');signal('output-status','本机输出状态未知');
}}
async function act(path,data,btn,report=true){try{if(btn)btn.disabled=true;const x=await post(path,data);if(report)notice(x.message||labels[x.status]||x.status);return x}catch(e){notice(e.message);return null}finally{if(btn)btn.disabled=false;await refresh()}}
const control=(action,value,name)=>act('control',{action,value,name},null,false).then(x=>{if(x&&['mute','stop','resume'].includes(action))channel.postMessage({control:action,value})});
const show=(action,value,btn,extra={})=>act('show',{action,value,...extra},btn);
const tool=(name,input,btn)=>act('tool',{name,input},btn);
function list(s){
 const rows=s.show.rows, pending=rows.filter(r=>r.status==='pending'), next=pending[0];
 if(selected&&!rows.some(r=>r.id===selected))selected='';
 const key=JSON.stringify(rows)+selected;if(key!==listKey){listKey=key;
  const list=$('rundown'),oldTop=list.scrollTop;
  if(rows.length){list.replaceChildren(...rows.map((r,i)=>{
    const b=element('button',null,`show-row ${r.status}`);b.title=r.error||r.title;b.setAttribute('aria-pressed',String(r.id===selected));b.dataset.rowId=r.id;
    const title=element('span',null,'show-title');title.append(element('b',r.title),element('small',`${names[r.kind]}${r.source==='viewer'?' · 弹幕点舞':''}`));
    b.append(element('span',String(i+1).padStart(2,'0'),'no'),title,element('span',fmt(r.duration),'duration'),element('span',r===next?'下一项':r.status==='playing'&&r.kind==='hold'?'等候继续':statuses[r.status],`st ${r===next?'next':r.status}`));
    b.onclick=()=>{selected=r.id;listState()};return b;
  }));}else{
    const empty=element('div',null,'empty'), b=element('button','加入示例舞蹈 ↗');b.id='seed';b.onclick=()=>show('dance','20261205T164250Z-b2044486b9',b);empty.append(element('span','◇','empty-mark'),element('b','第一项，由你安排'),element('p','从节目库选择舞蹈，或写一段开场欢迎。'),b);list.replaceChildren(empty);
  }list.scrollTop=oldTop;
 }
 const row=rows.find(r=>r.id===selected), i=pending.indexOf(row);
 $('selection').textContent=row?`已选第 ${rows.indexOf(row)+1} 项`:'选中节目即可调整';$('up').disabled=i<=0;$('down').disabled=i<0||i===pending.length-1;
 $('next-button').disabled=i<=0;$('remove').disabled=i<0;$('replay').hidden=!row||['pending','playing'].includes(row.status);
 $('show-summary').textContent=rows.length?`${rows.length} 个节目 · ${rows.filter(r=>r.status==='done').length} 已完成 · ${pending.length} 待播`:'把口播、舞蹈和互动排成一场演出。';
 $('cue-no').textContent=s.current?.planned?String(rows.findIndex(r=>r.id===s.current.id)+1).padStart(2,'0'):'◈';
 $('next').textContent=next?'下一项 · '+next.title:'还没有下一项';
 $('go').textContent=s.current?.kind==='hold'?'继续节目单 →':'▶  播出下一项';$('go').disabled=s.hold||!s.output||Boolean(s.current&&s.current.kind!=='hold')||(!next&&s.current?.kind!=='hold');$('go').title=!s.output?'先打开并启用观众输出':'';
}
function listState(){if(current)list(current)}
function resultRow(text,handlers=[]){const row=element('div',null,'result'),wrap=element('div');row.append(element('span',text),wrap);for(const [label,f] of handlers){const b=element('button',label);b.onclick=()=>f(b);wrap.append(b)}return row}
let activityUI;
function enableActivity(){
 if(activityUI)return;
 for(const href of ['/activity.css','/llm-chat.css','/dance-overview.css']){const css=document.createElement('link');css.rel='stylesheet';css.href=href;document.head.append(css);}
 const asset=src=>new Promise((resolve,reject)=>{const e=document.createElement('script');e.src=src;e.onload=resolve;e.onerror=reject;document.head.append(e)});
 activityUI=Promise.all([asset('/activity.js'),asset('/llm-chat.js'),asset('/dance-overview.js').catch(()=>null),asset('/dance-reference-billing.js').catch(()=>null)]).then(()=>{
  $('operations').hidden=false;LiveActivity.context(current?.compaction);
  selectOperations('agent');
 }).catch(()=>{notice('调度面板未能加载，请刷新控制台重试。')});
}
function events(s){
 const key=tab+JSON.stringify(tab==='requests'?s.requests:s.logs.filter(r=>['comment','entry','reply','barrage','error'].includes(r.kind)));if(key===feedKey)return;feedKey=key;
 const f=$('feed'),stick=f.scrollHeight-f.scrollTop-f.clientHeight<50;
 if(tab==='requests'){
   const items=s.requests.slice().reverse().map(q=>{const a=element('article'),h=element('header',q.nick),p=element('p',q.text);a.append(h,p);if(q.queued){a.append(element('p','已排入节目单','event-tag'));return a}
    a.append(element('p',q.takes.length>1?`找到 ${q.takes.length} 个版本 · 请选择`:q.takes.length?'找到现成舞谱':'暂无现成舞谱 · 未占节目单','event-tag'));
    for(const t of q.takes)a.append(resultRow(`${t.title} · ${fmt(t.duration)} · ${t.take_id.slice(-6)}`,[['排入',b=>show('dance',t.take_id,b,{request:q.id})]]));return a;});f.replaceChildren(...(items.length?items:[element('p','暂无需要处理的点舞请求。')]));
 }else{
   const rows=s.logs.filter(r=>['comment','entry','reply','barrage','error'].includes(r.kind));const articles=rows.map(r=>{const a=element('article'),h=element('header'),time=element('time',new Date(r.time*1000).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Shanghai'}));
    const delivery={barrage_queued:'公屏待发',queued:'公屏待发',sending:'公屏发送中',visible:'已收到回流',unconfirmed:'公屏未确认',native_auth_required:'公屏未发 · 缺少匹配的发送授权',send_unavailable:'网页未发送 · 检查登录或输入框',browser_login_required:'公屏未发 · 请登录专用直播网页',
      expired:'公屏已过期',rejected:'公屏被拒',cancelled:'公屏已取消',local_only:r.reason==='simulation'?'仅本机模拟':'仅控制台 · 未发',barrage_queue_full:'公屏队列已满'};
    h.append(element('span',r.kind==='barrage'?(delivery[r.delivery]||'公屏未发送'):r.source==='mock'?'模拟':r.kind==='reply'?'AI':r.kind==='entry'?'进场':r.kind==='error'?'异常':'弹幕','event-tag'),element('span',r.label),time);a.append(h,element('p',r.info));return a});f.replaceChildren(...(articles.length?articles:[element('p','开播后，这里会显示观众的消息。也可先发送模拟弹幕。')]));if(stick)f.scrollTop=f.scrollHeight;
 }
}
function render(s){current=s;if(s.compaction)enableActivity();if(typeof LiveActivity!=='undefined')LiveActivity.context(s.compaction);
 $('show-name').textContent=s.show.name;$('stage-mode').textContent=s.hold?'舞台已停止':s.current?.kind==='hold'?'等待主播继续':s.current?.kind==='speech'?'口播中':s.current?'舞蹈播放中':'舞台待机';$('now').textContent=s.current?.title||'等候上场';
 $('clock').textContent=`${fmt(s.clock?.at)} / ${fmt(s.clock?.total)}`;$('progress').value=s.clock?.total?s.clock.at/s.clock.total:0;
 $('mute').textContent=s.mute?'取消静音':'静音';$('auto').textContent=s.automation?'暂停 AI':'恢复 AI';$('resume').hidden=!s.hold;$('auto-next').checked=s.show.auto_next;
 signal('output-status',s.output?'本机输出已启用':'本机输出未启用',s.output?'good':'');
 const {comment,entry}=s.live;
 const dy=s.douyin||{}, state=dy.status||'unknown', connected=dy.connection==='connected';
 const auth={host_verified:'主播已验证',login_required:'待主播扫码',session_invalid:'主播授权失效',unverified:'主播身份未验证',wrong_account:'登录账号不是房主',probe_error:'房间查询失败'}[dy.auth]||'等待监听器回报';
 const room={live:'抖音直播中',offline:'抖音未开播'}[state]||'抖音状态未知';
 const seen=comment&&entry?'弹幕与进场已验证':comment?'弹幕已验证':entry?'进场已验证':'弹幕已连 · 待事件';
 const socket=connected?seen:dy.connection==='connecting'?'弹幕连接中':state==='offline'?'等待开播':'弹幕未连接';
 signal('douyin-status',room,state==='live'?'good':'');
 const checked=dy.checked_at?new Date(dy.checked_at*1000).toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai'}):'—';
 $('douyin-status').title=dy.checked_at?`最近检查 ${checked}`:'尚未收到检查回报';
 signal('source-open',connected?socket:dy.auth==='host_verified'?(state==='live'?socket:auth):auth,connected?'good':'');
 for(const [id,txt] of [['host-auth',auth],['host-room',room],['host-connection',socket],['host-checked',checked]])$(id).textContent=txt;
 $('host-hint').textContent=({vault_missing:'监听器未读到主播授权，请确认扫码窗口是否提示已保存。',vault_invalid:'已保存授权不可用，请重新运行主播扫码登录。',identity_failed:'暂时无法核验账号，本次不接收或发送弹幕。',room_failed:'登录检查与房间查询是两步。房间状态本次未确认。',wrong_host:'请用当前房间的开播账号扫码，不会用其他账号发弹幕。'})[dy.probe]||'';
 for(const id of ['douyin-check','dialog-douyin-check'])$(id).hidden=!s.douyin_check_supported;
 signal('gateway',s.busy?'AI 处理中':s.gateway==='已回复'?'AI 可用':s.gateway==='尚未调用'?'AI 待命':'AI 未就绪',s.gateway==='已回复'?'good':s.gateway.includes('HTTP')?'bad':'');$('gateway').title=s.gateway;
 $('connection').textContent=`${s.listener} · 评论${s.live.comment?'已收到':'未验证'} / 进场${s.live.entry?'已收到':'未验证'}`;$('model').textContent=`${s.model} · ${s.gateway}`;$('turns').textContent=s.messages;const c=s.compaction;$('compaction-status').textContent=c?`${c.tokens==null?'用量待回传':c.tokens.toLocaleString('zh-CN')+' tokens'} · 已压缩 ${c.count} 次${c.status==='running'?' · 正在压缩':c.status==='failed'?' · 压缩失败，保留原历史':''}`:'';$('busy').textContent=s.busy?'调度中':'待命';
 $('barrage-setting').hidden=!Object.hasOwn(s.tools,'barrage');
 $('request-count').textContent=s.requests.filter(x=>!x.queued).length;for(const n of document.querySelectorAll('[data-toggle]'))n.checked=Boolean(s.tools[n.dataset.toggle]);
 $('debug').textContent=s.logs.filter(r=>['tool','error','warn'].includes(r.kind)).slice(-25).map(r=>r.label+' · '+r.info).join('\n');list(s);events(s);
}
function setMode(next){mode=next;for(const b of document.querySelectorAll('[data-kind]'))b.setAttribute('aria-pressed',String(b.dataset.kind===mode));const searching=['dance','music'].includes(mode);$('insert-form').hidden=searching;$('find-form').hidden=!searching;$('jobs').hidden=!searching;$('results').replaceChildren();$('query').placeholder=mode==='music'?'歌曲或歌手':'歌名或舞谱编号';$('script').value='';$('script').maxLength=mode==='hold'?60:180;$('script').placeholder=mode==='hold'?'例：与观众互动':'例：欢迎来到大肥鱼的直播间！';$('script-hint').textContent=mode==='hold'?'播到这里会等待，点「继续节目单」才往下。':'加入时先生成语音，按节目单顺序播出。';if(mode==='dance')loadJobs();}
async function loadJobs(){if(!$('add-dialog').open)return;try{const x=await get('jobs');$('jobs').replaceChildren(...x.jobs.map(j=>resultRow(`${j.title||j.track_id} · ${j.status==='ready'?'新编完成':j.message||j.status}`,j.status==='ready'?[['排入',b=>show('dance',j.job_id,b)]]:[])))}catch{}}
function showResults(r){if(!r)return;const rows=[];for(const t of r.takes||[])rows.push(resultRow(`${t.title} · ${fmt(t.duration)} · ${t.take_id.slice(-6)}`,[['排入',b=>show('dance',t.take_id,b)]]));for(const k of r.tracks||[])rows.push(resultRow(`${k.title} · 原曲`,[['新编',b=>{if(confirm('提交给 18790 编舞？可能消耗模型额度，不会自动播出。'))tool('generate_dance',{track_id:k.id},b).then(loadJobs)}]]));for(const k of r.candidates||[])rows.push(resultRow(`${k.title} · ${k.artist||k.source} · ${k.lyric_detail||'未确认歌词'}`, [['获取原曲和歌词',async b=>{if(!confirm('请确认有权使用音源。只有完整原曲和同步歌词都可用时才入库。'))return;const result=await tool('fetch_music',{candidate_id:k.candidate_id},b);if(result?.track_id)$('results').prepend(resultRow(`${result.title} · 原曲和同步歌词已入曲库`,[['新编',btn=>{if(confirm('另行提交编舞？可能消耗模型额度。'))tool('generate_dance',{track_id:result.track_id},btn).then(loadJobs)}]]));}]]));$('results').replaceChildren(...(rows.length?rows:[element('p',r.message||labels[r.status]||r.status,'dim')]));}
$('date').textContent=new Intl.DateTimeFormat('zh-CN',{month:'long',day:'numeric',weekday:'short',timeZone:'Asia/Shanghai'}).format(new Date());
$('add').onclick=()=>{$('add-dialog').showModal();setMode('dance');clearInterval(jobsTimer);jobsTimer=setInterval(loadJobs,4000)};$('add-dialog').onclose=()=>clearInterval(jobsTimer);
for(const b of document.querySelectorAll('.close'))b.onclick=()=>b.closest('dialog').close();for(const b of document.querySelectorAll('[data-kind]'))b.onclick=()=>setMode(b.dataset.kind);
async function checkDouyin(){
 if(douyinChecking)return;
 douyinChecking=true;
 const buttons=['douyin-check','dialog-douyin-check'].map($);
 for(const b of buttons){b.disabled=true;b.textContent='检查中…';}
 try{
  const {check_id}=await post('douyin/check',{});
  const end=Date.now()+27000;
  while(Date.now()<end){
   const s=await refresh();
   if(s?.douyin?.check_id===check_id){notice('检测完成 · '+$('host-auth').textContent+' · '+$('host-room').textContent+' · '+$('host-connection').textContent);return;}
   await new Promise(r=>setTimeout(r,700));
  }
  notice('监听器尚未回报本次检测，检查监听进程或稍后重试');
 }catch(e){notice(e.message)}finally{
  douyinChecking=false;for(const b of buttons){b.disabled=false;b.textContent='立即检查';}
 }
}
$('douyin-check').onclick=checkDouyin;$('dialog-douyin-check').onclick=checkDouyin;
$('source-open').onclick=()=>{$('source-dialog').showModal();refresh()};$('source-path').onchange=()=>{const m=$('source-path').value.match(/live\.\d+\.(\d+)\.json$/i);if(m)$('source-room').value=m[1]};$('source-form').onsubmit=async e=>{e.preventDefault();const r=await act('source',{path:$('source-path').value.trim(),room:$('source-room').value.trim()},e.submitter);if(r){$('source-dialog').close();notice('已配置监听。等待真实评论或进场。')}};
$('find-form').onsubmit=async e=>{e.preventDefault();showResults(await tool(mode==='music'?'search_music':'search_dances',{query:$('query').value},e.submitter))};
$('insert-form').onsubmit=async e=>{e.preventDefault();const r=await show(mode,$('script').value,e.submitter);if(r?.status==='ok')$('add-dialog').close()};
$('rename').onclick=()=>{const name=prompt('节目单名称',current?.show.name||'今晚节目单');if(name?.trim())show('rename',name)};
$('save').onclick=async()=>{if((await show('save'))?.status==='ok')notice('节目单已保存到本机')};$('go').onclick=()=>show('go');$('auto-next').onchange=()=>show('auto_next',$('auto-next').checked);
for(const [id,action] of Object.entries({up:'up',down:'down','next-button':'next',remove:'delete',replay:'replay'}))$(id).onclick=()=>{if(selected)show(action,selected)};
$('stop').onclick=()=>control('stop');$('resume').onclick=()=>control('resume');$('mute').onclick=()=>control('mute',!current?.mute);$('auto').onclick=()=>control('automation',!current?.automation);$('reset').onclick=()=>{if(confirm('重置 AI 对话上下文？不会清空节目单。'))control('reset')};
for(const n of document.querySelectorAll('[data-toggle]'))n.onchange=()=>control('tool',n.checked,n.dataset.toggle);
const interactionTabs=['comments','requests'];
for(const name of interactionTabs)$('tab-'+name).onclick=()=>{
 tab=name;for(const other of interactionTabs)$('tab-'+other).setAttribute('aria-pressed',String(tab===other));
 if(current)events(current);
};
function selectOperations(name){
 for(const option of ['agent','dance'])$('tab-'+option).setAttribute('aria-pressed',String(option===name));
 if(typeof LiveActivity!=='undefined')LiveActivity.select(name,session,()=>act('control',{action:'reset'},null,false));
}
for(const name of ['agent','dance'])$('tab-'+name).onclick=()=>selectOperations(name);

function resizeRundown(){
 const board=$('workspace'),card=$('rundown-card'),grip=$('rundown-grip');
 const key='dafeiyu-rundown-width-v1',media=matchMedia('(min-width:1001px)');
 let ratio=null, drag=null;
 try{const saved=localStorage.getItem(key);if(saved!==null&&Number.isFinite(Number(saved)))ratio=Number(saved)}catch{}
 const range=()=>[300,Math.min(680,board.clientWidth-493)];
 function draw(){
  const [min,max]=range();
  const width=Math.round(Math.max(min,Math.min(max,ratio==null?board.clientWidth*.33:min+(max-min)*ratio)));
  board.style.setProperty('--rundown-width',width+'px');
  grip.setAttribute('aria-valuenow',String(Math.round(100*(width-min)/Math.max(1,max-min))));
  grip.setAttribute('aria-valuetext',width+' 像素');
 }
 function setWidth(width){const [min,max]=range();ratio=Math.max(0,Math.min(1,(width-min)/Math.max(1,max-min)));draw()}
 function save(){try{if(ratio==null)localStorage.removeItem(key);else localStorage.setItem(key,String(ratio))}catch{}}
 grip.addEventListener('pointerdown',e=>{
  if(!media.matches||e.button!==0||!e.isPrimary)return;
  drag={id:e.pointerId,x:e.clientX,width:card.getBoundingClientRect().width};
  grip.setPointerCapture(e.pointerId);grip.focus();e.preventDefault();
 });
 grip.addEventListener('pointermove',e=>{if(drag?.id===e.pointerId)setWidth(drag.width+e.clientX-drag.x)});
 grip.addEventListener('lostpointercapture',()=>{drag=null;save()});
 grip.addEventListener('dblclick',()=>{ratio=null;draw();save()});
 grip.addEventListener('keydown',e=>{
  const [min,max]=range(),w=card.getBoundingClientRect().width;
  const size={ArrowLeft:w-24,ArrowRight:w+24,Home:min,End:max}[e.key];
  if(size!==undefined){e.preventDefault();setWidth(size);save()}
 });
 new ResizeObserver(draw).observe(board);draw();
}
resizeRundown();
$('kind').onchange=()=>{$('text').disabled=$('kind').value==='entry'};
$('event-form').onsubmit=async e=>{e.preventDefault();const x=await act('event',{kind:$('kind').value,nick:$('nick').value,text:$('text').value,id:crypto.randomUUID().replaceAll('-','')},e.submitter);if(x?.status==='accepted')$('text').value=''};
async function loop(){await refresh();setTimeout(loop,450)}loop();
