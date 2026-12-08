'use strict';
const LiveLLMChat = (() => {
  const panel = document.getElementById('activity');
  const clock = new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
  const date = new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'});
  const fmt = t => Number.isFinite(t) ? clock.format(t*1000) : '';
  const day = t => Number.isFinite(t) ? date.format(t*1000) : '';
  const num = v => Number.isFinite(v) ? v.toLocaleString('zh-CN') : '—';
  const statuses = {running:'处理中',done:'已完成',cancelled:'已取消',failed:'失败',interrupted:'已中断'};
  const sources = {spider:'抖音直播',mock:'本机模拟',operator:'主播手动'};
  function el(tag,cls,text) {const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  function btn(label,action,cls='llm-button') {const b=el('button',cls,label);b.type='button';b.onclick=action;return b;}
  const raw = v => el('pre','llm-json',typeof v==='string'?v:JSON.stringify(v,null,2));
  const hint = t => el('p','llm-hint',t);
  function fold(title,body) {
    const d=el('details','llm-fold');d.append(el('summary',null,title));
    if(typeof body!=='function')d.append(body);
    else d.addEventListener('toggle',()=>{if(d.open&&d.childElementCount===1)d.append(body());});
    return d;
  }
  let scope=0,timer,enabled=false,auth,reset,ctx,usage,list,history,stream,inspector,loadOld,jump,message,heading;
  let sid=null,active=null,sessions=new Map(),legacy=false,nextSession=null,olderCursor=null,loadedSessions=false;
  let rows=new Map(),topKey='',listKey='',failure='',refreshing=false,loadingOlder=false;
  let selected=null,snapshot=null,inspectTab='input',inspectTicket=0,drawnInspector='';
  function context(v){ctx=v;if(enabled&&usage)usage.textContent=`最近用量 ${num(ctx?.tokens)} tokens · 压缩 ${ctx?.count??0} 次${ctx?.status==='running'?'（进行中）':ctx?.status==='failed'?'（失败，保留原文）':''}`;}
  async function get(path) {
    const {token}=await auth;
    const r=await fetch('/api/agent-sessions'+path,{headers:{'X-Live-Key':token},cache:'no-store',signal:AbortSignal.timeout(6500)});
    if(r.status===404)return null;
    if(!r.ok)throw Error('会话服务暂时不可用');
    return r.json();
  }
  function closeInspector(){ selected=null;snapshot=null;inspectTicket++;drawnInspector='';inspector.hidden=true;inspector.replaceChildren();panel.classList.remove('llm-inspecting');highlightCall(); }
  function stop(){if(!enabled)return;enabled=false;scope++;inspectTicket++;clearTimeout(timer);panel.classList.remove('llm-inspecting');}
  function open(promise,onReset){
    if(enabled)return;
    enabled=true;auth=promise;reset=onReset;refreshing=false;loadingOlder=false;listKey='';topKey='';rows=new Map();olderCursor=null;failure='';
    panel.setAttribute('data-view','llm');panel.classList.remove('llm-inspecting');
    const head=el('header','llm-head'), title=el('div','llm-title');
    title.append(el('span','llm-eyebrow','导演台 / 会话记录'),el('h3',null,'LLM 对话'));
    usage=el('span','llm-usage');
    const create=btn('+ 新开会话',async()=>{
      if(!confirm('新开会话？旧对话保留，但不再发给模型。节目单和角色不变。'))return;
      const ticket=scope;create.disabled=true;
      try{const r=await reset();if(r?.session&&enabled&&ticket===scope){active=r.session;selectSession(r.session);}}
      finally{create.disabled=false;}
    },'llm-button llm-create');head.append(title,usage,create);context(ctx);
    const grid=el('div','llm-grid'),side=el('aside','llm-sidebar'),sideLabel=el('h4',null,'会话');
    list=el('nav','llm-sessions');list.setAttribute('aria-label','LLM 会话列表');side.append(sideLabel,list);
    history=el('section','llm-history');heading=el('h4','llm-session-head','读取会话…');
    stream=el('div','llm-stream');stream.setAttribute('aria-label','聊天记录');stream.tabIndex=0;
    loadOld=btn('加载更早消息',loadPrevious,'llm-button llm-earlier');loadOld.hidden=true;
    message=el('div','llm-stream-message');
    const items=el('div','llm-messages');stream.append(loadOld,message,items);
    jump=btn('回到最新 ↓',()=>{stream.scrollTop=stream.scrollHeight;updateJump();},'llm-button llm-jump');jump.hidden=true;
    stream.addEventListener('scroll',updateJump);history.append(heading,stream,jump);
    inspector=el('aside','llm-inspector');inspector.setAttribute('aria-label','调用详情');inspector.hidden=true;
    grid.append(side,history,inspector);panel.replaceChildren(head,grid);
    selected=null;snapshot=null;drawnInspector='';refresh(++scope,true);
  }
  function updateJump(){jump.hidden=stream.scrollHeight-stream.scrollTop-stream.clientHeight < 90;}
  function selectSession(id){
    if(!enabled)return;
    sid=id;rows=new Map();olderCursor=null;topKey='';failure='';loadingOlder=false;refreshing=false;
    closeInspector();stream.lastElementChild.replaceChildren();message.replaceChildren(hint('正在读取消息…'));loadOld.hidden=true;
    stream.scrollTop=0;drawSessions();clearTimeout(timer);refresh(++scope,true);
  }
  function sessionTitle(r){return (r.reason==='startup'?'服务启动':'新开会话')+' · '+day(r.started)+' '+fmt(r.started);}
  function drawSessions(){
    const all=[...sessions.values()].sort((a,b)=>Number(b.id===active)-Number(a.id===active)||b.seq-a.seq);
    const k=JSON.stringify([sid,active,all.map(r=>[r.id,r.ended]),legacy,nextSession]);
    if(k!==listKey){
      listKey=k;
      const entries=all.map(r=>{
        const current=r.id===active, b=btn('',()=>selectSession(r.id),'llm-session');
        b.setAttribute('aria-pressed',String(sid===r.id));
        b.append(el('strong',null,current?'当前会话':r.reason==='startup'?'服务启动':'手动新开'),el('small',null,day(r.started)+' · '+fmt(r.started)));return b;
      });
      if(nextSession!=null)entries.push(btn('更多会话',loadSessions));
      if(legacy){const b=btn('旧版记录',()=>selectSession('legacy'),'llm-session');b.setAttribute('aria-pressed',String(sid==='legacy'));entries.push(b);}
      list.replaceChildren(...entries);
    }
    heading.textContent=sid===active?'当前会话':sid==='legacy'?'旧版记录 · 未记录会话边界':sessions.has(sid)?sessionTitle(sessions.get(sid)):'会话记录';
  }
  async function loadSessions(){
    const ticket=scope;
    try{const r=await get('?before='+nextSession);if(ticket!==scope||!r)return;
      for(const entry of r.items)sessions.set(entry.id,entry);nextSession=r.next;loadedSessions=true;drawSessions();
    }catch(e){if(ticket===scope)message.replaceChildren(hint(e.message));}
  }
  async function refresh(ticket,initial=false){
    if(!enabled||ticket!==scope||refreshing)return;refreshing=true;
    try{
      const index=await get('');if(ticket!==scope)return;if(!index)throw Error('未找到会话服务');
      if(!loadedSessions)nextSession=index.next;
      const follow=sid==null||sid===active;
      active=index.active;legacy=index.legacy;
      for(const r of index.items)sessions.set(r.id,r);
      if(follow&&sid!==active){sid=active;rows=new Map();olderCursor=null;topKey='';stream.lastElementChild.replaceChildren();closeInspector();initial=true;}
      drawSessions();
      if(!sid)return;
      const data=await get('/'+sid);if(ticket!==scope)return;
      if(!data)throw Error('该会话未找到');
      const latest=data.items.at(-1)?.dispatch.seq;
      const previous=rows.size?[...rows.values()].reduce((seq,r)=>Math.max(seq,r.dispatch.seq),0):null;
      if(data.next!=null&&previous!=null&&latest>previous&&!data.items.some(r=>rows.has(r.dispatch.id))){
        // After a long disconnect, reopen a contiguous recent page and allow earlier pages on demand.
        rows=new Map();stream.lastElementChild.replaceChildren();olderCursor=data.next;topKey='';initial=true;closeInspector();
      }else if(!rows.size){olderCursor=data.next;}
      for(const item of data.items)rows.set(item.dispatch.id,item);
      failure='';drawStream(initial);if(selected){drawInspector();if(snapshot?.pending&&!callInfo().running)void fetchSnapshot();}
    }catch(e){if(ticket===scope){failure=e.message;drawStream();}}
    finally{if(ticket===scope&&enabled){refreshing=false;timer=setTimeout(()=>refresh(ticket),2500);}}
  }
  async function loadPrevious(){
    if(olderCursor==null||loadingOlder)return;
    const ticket=scope;loadingOlder=true;loadOld.disabled=true;
    try{const data=await get('/'+sid+'?before='+olderCursor);if(ticket!==scope||!data)return;
      const h=stream.scrollHeight,t=stream.scrollTop;
      for(const item of data.items)rows.set(item.dispatch.id,item);
      olderCursor=data.next;drawStream();stream.scrollTop=t+stream.scrollHeight-h;
    }catch(e){if(ticket===scope){failure=e.message;drawStream();}}
    finally{if(ticket===scope){loadingOlder=false;loadOld.disabled=false;}}
  }
  function bubble(side,who,text,at,mark){
    const row=el('div',`llm-row llm-${side}`),avatar=el('span','llm-avatar',side==='incoming'?'鱼':(Array.from(who||'观')[0]||'观'));
    avatar.setAttribute('aria-hidden','true');
    const content=el('div','llm-balloon-wrap'),meta=el('div','llm-meta');meta.append(el('strong',null,who),el('time',null,fmt(at)));
    content.append(meta,el('p','llm-balloon',text));if(mark)content.append(el('small','llm-marker',mark));row.append(avatar,content);return row;
  }
  const callLabel = n=>n===0?'压缩摘要请求':`模型调用 ${n}`;
  function callButton(item,n,at,extra=''){
    const b=btn(`${callLabel(n)}${extra?' · '+extra:''} ›`,()=>inspect(item.dispatch.id,n),'llm-call');
    b.dataset.call=item.dispatch.id+':'+n;b.title=fmt(at);return b;
  }
  function renderTurn(item){
    const d=item.dispatch, stack=el('article','llm-turn'),bar=el('div','llm-turn-tools'),byRound=new Map();
    let lastReply=null;
    stack.dataset.turn=d.id;
    for(const s of item.steps){const v=s.data||{};
      if(s.kind==='input')for(const e of v.events||[])stack.append(bubble('outgoing',e.nick||'观众',e.text||(v.kind==='entry'?'进入直播间':'（无文本）'),e.at||s.at,(sources[d.source]||'观众')+(v.kind==='entry'?' · 进场':' · 弹幕')));
      if(s.kind==='llm_start')byRound.set(v.step,s);
      if(s.kind==='llm_reply')for(const t of v.text||[])if(typeof t==='string'&&t.trim()){lastReply=bubble('incoming','大肥鱼',t,s.at,`模型输出 · 第 ${v.step} 次调用`);stack.append(lastReply);}
      if(s.kind==='delivery'){
        const label=v.channel==='speech'?(v.status==='queued'?'导演输出 · 已交口播，未确认播放':'导演输出 · 未提交口播'):(v.status==='barrage_queued'?'导演输出 · 已入公屏队列，未确认送达':'导演输出 · 仅本机显示');
        const comparable=v.channel==='speech'&&lastReply?.querySelector('.llm-balloon').textContent.trim().replace(/[。.!！?？]+$/,'')===v.text;
        if(comparable)lastReply.querySelector('.llm-balloon-wrap').append(el('small','llm-marker',label));
        else stack.append(bubble('incoming','大肥鱼',v.text,s.at,label));
      }
      if(s.kind==='compact_start')byRound.set(0,s);
      if(s.kind==='compact_done')stack.append(fold('上下文已压缩 · 查看摘要',raw(v.summary||'')));
      if(s.kind==='compact_error')stack.append(el('p','llm-system llm-error','压缩失败 · 保留原历史：'+(v.error||'未知错误')));
      if(s.kind==='compact_cancelled')stack.append(el('p','llm-system','压缩取消 · 摘要未写入上下文'));
      if(s.kind==='limit')stack.append(el('p','llm-system llm-error',v.message||'工具轮次达到上限'));
    }
    if(d.source==='operator')bar.append(btn(`主播手动 · ${d.label} · 未调用模型 ›`,()=>inspect(d.id,null),'llm-call'));
    for(const [n,s] of byRound)bar.append(callButton(item,n,s.at));
    // Older trace data intentionally has no payload snapshots, but the recorded events remain inspectable.
    if(!byRound.size&&d.source!=='operator'&&!stack.childElementCount)stack.append(hint(d.label||'直播事件'));
    if(bar.childElementCount)stack.append(bar);
    if(d.status!=='done'){const error=item.steps.findLast(s=>['error','llm_error'].includes(s.kind));
      stack.append(el('p',`llm-system${d.status==='failed'?' llm-error':''}`,`${fmt(d.started)} · ${statuses[d.status]||d.status}${error?.data?.message?'：'+error.data.message:''}`));}
    return stack;
  }
  function drawStream(initial=false){
    const snapshot=[...rows.values()].sort((a,b)=>a.dispatch.seq-b.dispatch.seq);
    const key=JSON.stringify([snapshot.map(r=>[r.dispatch.id,r.dispatch.status,r.steps.at(-1)?.seq]),failure,olderCursor]);
    if(key===topKey)return;topKey=key;
    const follow=initial||stream.scrollHeight-stream.scrollTop-stream.clientHeight<90, t=stream.scrollTop;
    // Replace only changed turns, preserving open summaries and the keyboard focus of other rows.
    const root=stream.lastElementChild, existing=new Map(Array.from(root.children,r=>[r.dataset.turn,r]));
    for(const [i,item] of snapshot.entries()){
      const saved=item.dispatch.id, rev=`${item.dispatch.status}:${item.steps.at(-1)?.seq}`, old=existing.get(saved);
      if(old?._revision===rev)continue;
      const row=renderTurn(item);row._revision=rev;
      if(old){const open=Array.from(old.querySelectorAll('details'),d=>d.open);row.querySelectorAll('details').forEach((d,i)=>d.open=!!open[i]);old.replaceWith(row);}
      else root.insertBefore(row,root.children[i]||null);
    }
    let label=failure;
    if(!label&&!snapshot.length)label='这段会话还没有消息。弹幕或模拟事件进入导演后，会显示在这里。';
    message.replaceChildren(...(label?[hint(label)]:[]));loadOld.hidden=olderCursor==null;loadOld.disabled=loadingOlder;
    stream.scrollTop=follow?stream.scrollHeight:t;updateJump();highlightCall();
  }
  function highlightCall(){
    const key=selected?selected.id+':'+selected.n:null;
    for(const b of stream.querySelectorAll('[data-call]'))b.setAttribute('aria-expanded',String(b.dataset.call===key));
  }
  function callInfo(){
    const item=rows.get(selected?.id);if(!item)return {steps:[]};
    const n=selected.n, steps=item.steps.filter(s=>n==null||s.data?.step===n||(n===0&&s.kind.startsWith('compact_')));
    const running=item.dispatch.status==='running'&&!steps.some(s=>['llm_reply','llm_error','compact_done','compact_error','compact_cancelled'].includes(s.kind));
    return {item,n,steps,running};
  }
  function inspect(id,n){
    selected={id,n};inspectTab=n==null?'steps':'input';snapshot=null;drawnInspector='';
    inspector.hidden=false;panel.classList.add('llm-inspecting');highlightCall();drawInspector();
    if(n!=null)void fetchSnapshot();
    if(matchMedia('(max-width: 960px)').matches)inspector.scrollIntoView({block:'nearest'});
  }
  async function fetchSnapshot(){
    const id=selected?.id,n=selected?.n;
    if(n==null)return;
    const ticket=++inspectTicket, pending=callInfo().running;
    try{const r=await get(`/calls/${id}/${n}`);if(ticket!==inspectTicket||!enabled)return;
      snapshot={value:r,pending};drawInspector();
    }catch(e){if(ticket===inspectTicket&&enabled){snapshot={error:e.message};drawInspector();}}
  }
  function inputDetails(input,body){
    const {messages,system,tools,...params}=input;
    body.append(fold('系统提示词',()=>raw(system)),fold('模型参数',()=>raw(params)));
    if(tools)body.append(fold('提供给模型的工具定义',()=>raw(tools)));
    const last=(messages||[]).findLastIndex(m=>m.role==='user'&&typeof m.content==='string');
    const add=(name,entries)=>{
      if(!entries.length)return;
      body.append(fold(name,()=>{const content=el('div','llm-input-list');
      entries.forEach(m=>{
        let type=m.role==='assistant'?'模型输出':m.role==='user'?'事件输入':m.role;
        if(Array.isArray(m.content)&&m.content.some(b=>b.type==='tool_result'))type='工具回传 → 模型';
        if(typeof m.content==='string'){try{const x=JSON.parse(m.content);if(x.summary)type='压缩后的上下文摘要';}catch{}}
        content.append(fold(type,()=>raw(m.content)));
      });return content;}));
    };
    add(`实际历史 / 摘要 · ${Math.max(last,0)} 条`,messages?.slice(0,Math.max(last,0))||[]);
    add('本轮消息与实际工具回传',messages?.slice(Math.max(last,0))||[]);
    body.append(fold('完整请求（脱敏 JSON）',()=>raw(input)));
  }
  function drawInspector(){
    if(!selected)return;
    const {item,n,steps,running}=callInfo();if(!item)return;
    const key=JSON.stringify([selected,inspectTab,snapshot,steps,running]);if(key===drawnInspector)return;drawnInspector=key;
    const existing=[...inspector.querySelectorAll('details')].filter(d=>d.open).map(d=>d.firstElementChild?.textContent);
    const scroll=inspector.scrollTop;
    const top=el('header','llm-inspect-head');top.append(el('h4',null,n==null?'主播手动操作':callLabel(n)),btn('关闭 ×',closeInspector));
    const nav=el('nav','llm-inspect-tabs');
    for(const [k,text] of n==null?[['steps','工具回执']]:[['input','模型输入'],['output','模型输出'],['steps','工具与用量']]){
      const b=btn(text,()=>{inspectTab=k;drawInspector();inspector.scrollTop=0;},'llm-button');b.setAttribute('aria-pressed',String(inspectTab===k));nav.append(b);
    }
    const body=el('div','llm-inspect-body');
    const rec=snapshot?.value;
    if(n!=null&&inspectTab==='input'){
      if(rec?.input)inputDetails(rec.input,body);
      else body.append(hint(snapshot?.error||(!snapshot?'读取实际请求…':running?'还未记录实际请求':'该次请求快照未记录，不从聊天记录拼造。')));
    }
    if(n!=null&&inspectTab==='output'){
      if(rec?.output){
        const {content,...rest}=rec.output;
        if(!Array.isArray(content)||!content.every(b=>b&&typeof b==='object'))body.append(fold('网关返回的异常内容',raw(content??null)));
        for(const b of Array.isArray(content)?content.filter(b=>b&&typeof b==='object'):[]){const label={text:'原始正文',thinking:'API 可见思考',tool_use:'模型发起工具调用',redacted_thinking:'不可见思考 · 已省略'}[b.type]||b.type||'返回块';body.append(fold(label,raw(b.type==='text'?b.text:b.type==='thinking'?b.thinking:b)));}
        body.append(fold('响应元数据和用量',raw(rest)));
      }else{
        const reply=steps.find(s=>s.kind==='llm_reply'),err=steps.find(s=>s.kind==='llm_error');
        const text=reply?.data?.text?.join('\n');
        body.append(hint(snapshot?.error||(!snapshot?'读取实际响应…':err?`未取得完整响应：${err.data.message}`:running?'等待模型响应…':'原始响应未记录。')));
        if(text)body.append(fold('旧日志 / 摘录 · 不是原始响应',raw(text)));
      }
    }
    if(inspectTab==='steps'){
      const use=steps.find(s=>['llm_reply','llm_error','compact_done'].includes(s.kind));
      if(use)body.append(fold(`API 用量与耗时 · ${num(use.data?.tokens??use.data?.usage?.total_tokens)} tokens`,raw(use.data)));
      for(const s of steps.filter(s=>['tool_call','tool_result','delivery','thinking','error','compact_start','compact_done','compact_error'].includes(s.kind))){
        const label={tool_call:'工具入参',tool_result:'工具回执',delivery:'导演输出状态',thinking:'API 可见思考',error:'执行失败',compact_start:'压缩触发',compact_done:'压缩结果',compact_error:'压缩失败'}[s.kind];
        body.append(fold(`${label}${s.data?.tool?' · '+s.data.tool:''}`,raw(s.data)));
      }
      if(!body.childElementCount)body.append(hint(running?'等待本次调用…':'本次没有工具或已记录的用量。'));
    }
    inspector.replaceChildren(top,nav,body);inspector.querySelectorAll('details').forEach(d=>d.open=existing.includes(d.firstElementChild?.textContent));inspector.scrollTop=scroll;
  }
  return {open,stop,context};
})();
