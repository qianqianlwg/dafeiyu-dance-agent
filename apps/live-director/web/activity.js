'use strict';
const LiveActivity = (() => {
  const panel = document.getElementById('activity');
  const statuses = {running:'处理中',done:'已完成',cancelled:'已取消',failed:'失败',interrupted:'已中断',queued:'排队中',extracting:'处理原曲',choreographing:'编舞请求中',calling:'正在调用 API',waiting:'等待 API 响应',receiving:'已收到 API 数据',validating:'正在校验回执',between:'正在处理本轮回执',receipt_unavailable:'请求阶段待确认',solving:'正在生成回放',ready:'已完成 · 可播放',unknown:'结果未知',paused:'已暂停',ok:'成功',not_found:'未找到',submitted:'已提交',in_flight:'处理中',pending:'待处理',existing:'已有成品',barrage_queued:'已提交发送队列'};
  const outcomes = {accepted:'舞谱已通过',validation_failed:'校验失败',repair_requested:'请求同模型修正',structured_score_repair_requested:'请求结构化修正',text_score_repair_requested:'请求文本修正',tool_retry_requested:'重试工具提交',invalid_tool_output:'无有效工具结果',connection_failed:'连接失败',first_visible_timeout:'等待开流超时',first_token_timeout:'等待首个正文超时',unknown:'结果未知',configuration:'配置失败',failed:'失败'};
  const stageLabels = {attachmentsReady:'素材就绪',jsonReady:'请求 JSON 就绪',connectStart:'开始连接 API',connected:'已连接',bodySent:'请求体已发出',headers:'收到响应头',firstStreamLine:'收到首个流数据行',firstData:'收到首个有效数据',firstVisible:'收到首个可见输出',finishSeen:'上游报告结束',streamEnd:'流结束',parsed:'结果已解析',end:'请求处理结束',sdkStarting:'启动 SDK',sdkReady:'SDK 就绪',sdkTurnStarted:'交给 SDK 请求',firstSdkEvent:'收到首个 SDK 事件',structuredOutput:'收到结构化结果',firstVisibleTimeout:'首输出超时'};
  const terminal = new Set(['ready','failed','unknown','interrupted','paused']);
  const clock = new Intl.DateTimeFormat('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false,timeZone:'Asia/Shanghai'});
  const date = new Intl.DateTimeFormat('zh-CN',{month:'2-digit',day:'2-digit',timeZone:'Asia/Shanghai'});
  const instant = value => new Date(typeof value === 'string' ? value : value * 1000);
  const stamp = value => value == null || Number.isNaN(+instant(value)) ? '—' : clock.format(instant(value));
  const dated = value => value == null || Number.isNaN(+instant(value)) ? '—' : date.format(instant(value)) + ' ' + stamp(value);
  const num = n => Number.isFinite(n) ? n.toLocaleString('zh-CN') : '—';
  const sec = n => Number.isFinite(n) ? n.toLocaleString('zh-CN',{maximumFractionDigits:2}) + ' 秒' : '—';
  const source = value => ({operator:'主播手动',spider:'真实直播',mock:'模拟调试'})[value] || value || '直播事件';
  const node = (tag,text,cls) => { const e=document.createElement(tag); if(text!=null)e.textContent=text; if(cls)e.className=cls; return e; };
  const button = (text,run,cls) => { const e=node('button',text,cls); e.type='button'; e.onclick=run; return e; };
  const raw = value => node('pre',typeof value === 'string' ? value : JSON.stringify(value ?? null,null,2),'flow-code');
  const badge = value => node('span',statuses[value] || value || '未知','flow-badge ' + (value || 'unknown'));
  const kv = pairs => { const e=node('dl',null,'flow-kv'); for(const [k,v] of pairs)e.append(node('dt',k),node('dd',v ?? '—')); return e; };
  const copy = text => node('p',text,'flow-copy');
  function fold(title,body,key,{meta='',kind='',open=false}={}) {
    const e=node('details',null,'flow-step ' + kind); e.dataset.key=String(key); e.open=open;
    const summary=node('summary'); summary.append(node('span',title,'flow-step-title'));
    if(meta)summary.append(node('span',meta,'flow-step-meta'));
    const content=node('div',null,'flow-step-body'); content.append(body); e.append(summary,content); return e;
  }
  let mode=null,id=null,pages=[null],scope=0,timer,auth,ctx,sub,listHead,listBox,detail,pager,listKey='',detailKey='';
  const memory = new Map();
  let overviewRows=null,overviewFilter='',requestTarget=null;
  const summaryLabel = () => `${ctx?.tokens==null ? '用量待回传' : num(ctx.tokens)+' tokens'} · 压缩 ${ctx?.count??0} 次${ctx?.status==='running'?'（进行中）':ctx?.status==='failed'?'（失败，历史保留）':''}`;
  function context(value) { if(typeof LiveLLMChat!=='undefined')LiveLLMChat.context(value);ctx=value; if(sub&&mode==='agent')sub.textContent=summaryLabel(); }
  function select(next,promise,reset) {
    if(next!=='dance'&&typeof LiveDanceOverview!=='undefined')LiveDanceOverview.dispose();
    if(typeof LiveLLMChat!=='undefined'){
      if(next==='agent'){
        if(mode==='dance')memory.set(mode,{id,pages:[...pages]});
        clearTimeout(timer);++scope;mode='chat';LiveLLMChat.open(promise,reset);return;
      }
      if(mode==='chat'){LiveLLMChat.stop();mode=null;}
    }
    if(mode===next)return;
    if(mode)memory.set(mode,{id,pages:[...pages]});
    mode=next; auth=promise; const saved=memory.get(mode); id=saved?.id??null; pages=saved?.pages??[null]; reload();
  }
  function empty(text) { const e=node('div',null,'flow-empty'); e.append(node('span','↳','flow-empty-mark'),node('p',text)); return e; }
  function reload() {
    clearTimeout(timer); const ticket=++scope; listKey=''; detailKey='';
    panel.setAttribute('data-view',mode);
    const head=node('div',null,'flow-head');
    head.append(node('strong',mode==='agent'?'Agent 对话':'编舞任务记录'));
    sub=node('small',mode==='agent'?summaryLabel():'18790 · 只读监看，不会发起编舞'); head.append(sub);
    const work=node('div',null,'flow-workspace'), aside=node('aside',null,'flow-sidebar'); aside.setAttribute('aria-label',mode==='agent'?'调度历史':'编舞任务列表');
    const top=node('div',null,'flow-list-head'); top.append(node('strong',mode==='agent'?'历史对话':'最近任务')); listHead=node('span','读取中…'); top.append(listHead);
    listBox=node('div',null,'flow-list'); listBox.append(empty('正在读取记录…'));
    pager=node('nav',null,'flow-pager'); pager.setAttribute('aria-label','记录分页');
    aside.append(top,listBox,pager); detail=node('section',null,'flow-detail'); detail.setAttribute('aria-label',mode==='agent'?'对话详情':'编舞处理详情'); detail.append(empty('正在读取详情…'));
    work.append(aside,detail);
    if(mode==='dance'&&typeof LiveDanceOverview!=='undefined'){
      const overview=node('section',null,'dance-overview');panel.replaceChildren(overview,head,work);
      LiveDanceOverview.mount(overview,read,{showList:useOverview,open:openRequest});
    }else panel.replaceChildren(head,work);
    if(ticket===scope)poll(ticket);
  }
  function pick(next) {
    if(next===id)return;
    id=next; detailKey=''; detail.replaceChildren(empty('正在读取详情…')); markSelected();
    clearTimeout(timer); poll(++scope);
  }
  function useOverview(rows,filter){
    if(mode!=='dance')return;
    const changed=overviewFilter!==filter;
    overviewRows=rows;overviewFilter=filter;
    if(changed){pages=[null];listKey='';if(rows&&!rows.some(r=>r.id===id)){id=null;detailKey='';}}
    if(!rows&&!changed)return;
    clearTimeout(timer);poll(++scope);
  }
  function openRequest(row,call){
    requestTarget={id:row.id,order:call.order};
    if(id===row.id&&detail.querySelector('.flow-api-request')){revealRequest();return;}
    if(id===row.id){clearTimeout(timer);poll(++scope);}else pick(row.id);
  }
  function revealRequest(){
    if(!requestTarget||requestTarget.id!==id)return;
    const req=detail.querySelectorAll('.flow-api-request')[requestTarget.order];
    if(!req)return;
    requestTarget=null;req.classList.add('ov-target');req.scrollIntoView({block:'center'});req.tabIndex=-1;
    req.focus({preventScroll:true});
  }
  function pageControl(advance,value){
    if(advance)pages.push(value);else pages.pop();
    id=null;requestTarget=null;listKey='';detailKey='';clearTimeout(timer);poll(++scope);
  }
  function markSelected() { for(const row of listBox.querySelectorAll('.flow-row'))row.setAttribute('aria-current',String(row.dataset.id===id)); }
  const apiBase = () => mode==='agent'?'agent-traces':'dance-flow';
  async function read(path) {
    const {token}=await auth;
    const res=await fetch('/api/'+path,{headers:{'X-Live-Key':token},cache:'no-store',signal:AbortSignal.timeout(10000)});
    const data=await res.json(); if(!res.ok)throw Error(data.message||'本机服务暂不可用'); return data;
  }
  function alert(target,text) {
    let message=target.querySelector('.flow-issue-live');
    if(!message){message=node('p',null,'flow-issue-live');message.setAttribute('role','status');target.prepend(message)}
    message.textContent=text;
  }
  async function poll(ticket) {
    try {
      const page=pages.at(-1), query=page==null?'':`?${mode==='agent'?'before':'offset'}=${page}`;
      try {
        const start=page??0;
        const data=mode==='dance'&&overviewRows?{items:overviewRows.slice(start,start+25),next:overviewRows.length>start+25?start+25:null}:
          await read(apiBase()+query);
        if(ticket!==scope)return;
        if(!Array.isArray(data.items))throw Error('记录列表格式异常');
        if(!id&&data.items.length){id=data.items[0].id;detailKey=''}
        const key=JSON.stringify(data);
        if(key!==listKey){renderList(data);listKey=key} else markSelected();
        listBox.querySelector('.flow-issue-live')?.remove();
        if(!id){detail.replaceChildren(empty(mode==='agent'?'还没有调度记录。真实评论或手动工具执行后会显示在这里。':'还没有编舞任务。'));return}
      } catch(e) { if(ticket!==scope)return;alert(listBox,`列表读取失败：${e.message}，稍后自动重试`); }
      if(id){
        const data=await read(apiBase()+'/'+id); if(ticket!==scope)return;
        const snapshot=mode==='dance'&&terminal.has(data.record?.status)?{...data,observed_at:0}:data;
        const key=JSON.stringify(snapshot);
        if(key!==detailKey){
          const opened=new Map([...detail.querySelectorAll('details[data-key]')].map(e=>[e.dataset.key,e.open]));
          mode==='agent'?renderAgent(data):renderDance(data);
          for(const e of detail.querySelectorAll('details[data-key]'))if(opened.has(e.dataset.key))e.open=opened.get(e.dataset.key);
          detailKey=key;
        }
        detail.querySelector('.flow-issue-live')?.remove();
        if(mode==='dance')revealRequest();
      }
    } catch(e) { if(ticket!==scope)return;alert(detail,`详情读取失败：${e.message}，稍后自动重试`); }
    finally { if(ticket===scope)timer=setTimeout(()=>poll(ticket),2500); }
  }
  function renderList(data) {
    const top=listBox.scrollTop;
    listHead.textContent=`第 ${pages.length} 页 · ${data.items.length} 条`;
    const rows=data.items.map(r=>{
      const e=button(null,()=>{requestTarget=null;pick(r.id);},'flow-row'); e.dataset.id=r.id; e.setAttribute('aria-current',String(r.id===id));
      const title=node('span',null,'flow-row-title'); title.append(node('span',null,'flow-dot '+(r.status||'unknown')),node('strong',r.label||r.title||r.id),node('time',stamp(Number.isFinite(r.created)?r.created:(r.started??r.created)),'flow-time'));
      const meta=node('span',null,'flow-row-meta');
      const times=Array.isArray(r.calls)?r.calls.filter(q=>q.stage!=='全曲选段'):null;
      const routes=times?[...new Set(times.map(q=>q.provider).filter(Boolean))].join(' → '):'';
      meta.append(node('span',mode==='agent'?source(r.source):routes||r.model||'通道未记录'),node('span',r.status==='ready'&&r.playable===false?'回放资源缺失':statuses[r.status]||r.status||'未知','flow-row-status '+(r.playable===false?'failed':r.status)));
      e.title=dated(r.started??r.created)+' · '+(r.label||r.title||r.id);e.append(title,meta);
      if(times){
        const first=times[0], firstTiming=Number.isFinite(first?.firstHttp)?'首可见 '+sec(first.firstHttp):Number.isFinite(first?.firstSdk)?'SDK 首事件 '+sec(first.firstSdk):'首输出 —';
        e.append(node('small',`${times.length} 轮 · ${firstTiming} · 总耗时 ${sec(r.elapsed)}${r.partial?' · 回执不全':''}`,'ov-list-meta'));
      }
      return e;
    });
    listBox.replaceChildren(...(rows.length?rows:[empty(mode==='agent'?'暂无调度记录':'暂无编舞记录')]));listBox.scrollTop=top;
    const previous=button('← 上一页',()=>pageControl(false)),next=button('下一页 →',()=>pageControl(true,data.next));
    previous.disabled=pages.length===1;next.disabled=data.next==null;pager.replaceChildren(previous,node('span',String(pages.length)),next);pager.hidden=pages.length===1&&data.next==null;
  }
  function detailHeader(title,meta,state,counts) {
    const head=node('header',null,'flow-detail-head'), label=node('div',null,'flow-detail-label');label.append(node('small',meta),node('h3',title));
    const side=node('div',null,'flow-detail-status');side.append(badge(state));if(counts)side.append(node('small',counts));head.append(label,side);return head;
  }
  function message(who,text,at,{user=false,meta='',embedded=false}={}) {
    const e=node('article',null,'flow-message '+(user?'is-user':'is-assistant'));e.setAttribute('aria-label',(user?'用户输入':'AI 回复')+' · '+who);
    const author=node('header',null,'flow-message-author');author.append(node('span',user?'观众':'AI','flow-avatar'),node('strong',who),node('time',stamp(at)));
    const body=node('div',text,'flow-message-text');if(!embedded)e.append(author);e.append(body);if(meta)e.append(node('small',meta,'flow-message-meta'));return e;
  }
  function event(text,at,kind='') { const e=node('div',null,'flow-event '+kind);e.append(node('span',text));if(at!=null)e.append(node('time',stamp(at)));return e; }
  function renderAgent({dispatch:d,steps}) {
    const transcript=node('div',null,'flow-transcript flow-chat');
    transcript.setAttribute('aria-label','Agent 对话记录');
    const rounds=steps.filter(s=>s.kind==='llm_start').length,tools=steps.filter(s=>s.kind==='tool_call').length;
    const head=detailHeader(d.label,source(d.source)+' · '+dated(d.started),d.status,`${rounds} 轮模型 · ${tools} 次工具${d.ended?' · '+sec(d.ended-d.started):''}`);
    let assistant=null,body=null,process=null,processBody=null,processTools=0,processThinking=false;
    const manual=d.source==='operator'&&!steps.some(s=>s.kind==='input');
    function assistantBody(at) {
      if(!assistant){
        assistant=node('article',null,'flow-assistant-turn');
        const author=node('header',null,'flow-chat-author'),identity=node('div',null,'flow-chat-identity');
        identity.append(node('strong',manual?'主播手动执行':'大肥鱼'),node('small',manual?'工具记录':'导演 Agent'));
        author.append(node('span',manual?'↗':'AI','flow-avatar'),identity,node('time',stamp(at)));
        body=node('div',null,'flow-assistant-body');assistant.append(author,body);transcript.append(assistant);
      }
      return body;
    }
    function processing(e,seq,at,kind) {
      const lane=assistantBody(at);
      if(!process){
        processBody=node('div',null,'flow-process-content');
        process=fold('查看处理过程',processBody,'process-'+seq,{kind:'flow-process',meta:'模型与工具记录'});
        processTools=0;processThinking=false;lane.append(process);
      }
      if(kind==='tool_call')processTools++;
      if(kind==='thinking')processThinking=true;
      process.querySelector('.flow-step-title').textContent=(processThinking?'思考与处理过程':'查看处理过程')+(processTools?' · '+processTools+' 次工具调用':'');
      if(['error','llm_error','compact_error'].includes(kind))process.open=true;
      processBody.append(e);
    }
    if(manual)transcript.append(event('主播手动执行 · '+d.label,d.started,'flow-manual-note'));
    for(const {kind,data:v,seq,at} of steps){let e;
      switch(kind){
        case 'input':
          assistant=null;body=null;process=null;
          for(const input of v.events||[])transcript.append(message(input.nick||'观众',input.text||'进入直播间',at,{user:true}));
          break;
        case 'llm_start':
          e=fold('第 '+v.step+' 轮模型请求',kv([['模型',v.model],['可用工具',(v.tools||[]).join('、')||'无']]),seq,{meta:stamp(at),kind:'flow-request-note'});break;
        case 'llm_reply':{
          const text=Array.isArray(v.text)?v.text.join('\n'):v.text;
          if(text){assistantBody(at).append(message('大肥鱼',text,at,{embedded:true,meta:'第 '+v.step+' 轮 · '+sec(v.seconds)+' · '+num(v.tokens)+' tokens'}));process=null;}
          else e=event('第 '+v.step+' 轮返回 · 无正文（如仅工具调用） · '+sec(v.seconds)+' · '+num(v.tokens)+' tokens',at,'flow-quiet');
          break;
        }
        case 'thinking':
          e=fold('思考过程',copy(v.text||'上游未公开该思考块。'),seq,{meta:v.unavailable?'未公开':'API 返回 · #'+v.step,kind:'flow-thinking'});break;
        case 'tool_call':
          e=fold(v.tool||'未知工具',raw(v.input),seq,{meta:'工具调用 · 查看入参',kind:'flow-tool flow-tool-call'});break;
        case 'tool_result':{
          const content=node('div');content.append(raw(v.result));
          const jid=v.result?.job_id;
          if(typeof jid==='string'&&/^\d{8}T\d{6}Z-[a-f0-9]{10}$/.test(jid))content.append(button('查看编舞任务 →',()=>{document.getElementById('tab-dance').click();pick(jid)},'flow-link'));
          e=fold(v.tool||'未知工具',content,seq,{meta:'工具返回 · '+(statuses[v.status]||v.status||'未知')+(v.seconds!=null?' · '+sec(v.seconds):''),kind:'flow-tool flow-tool-result'});break;
        }
        case 'dance_snapshot':e=fold('编舞状态快照',raw(v.jobs),seq,{meta:'本轮已提供给模型',kind:'flow-system-note'});break;
        case 'compact_start':e=fold('开始压缩上下文',raw(v),seq,{meta:num(v.tokens)+' tokens',kind:'flow-system-note'});break;
        case 'compact_done':e=fold('上下文已压缩',copy(v.summary),seq,{meta:num(v.chars)+' 字 · '+sec(v.seconds),kind:'flow-system-note'});break;
        case 'llm_error':e=fold('模型请求失败 · #'+v.step,raw(v),seq,{meta:sec(v.seconds),kind:'flow-error',open:true});break;
        case 'compact_error':e=fold('压缩失败，保留原历史',raw(v),seq,{kind:'flow-error',open:true});break;
        default:e=fold(({compact_cancelled:'已取消压缩',error:'处理异常',limit:'达到工具轮次上限'})[kind]||kind,raw(v),seq,{kind:kind==='error'?'flow-error':'flow-system-note',open:kind==='error'});
      }
      if(e)processing(e,seq,at,kind);
    }
    if(!steps.length)transcript.append(empty(d.status==='running'?'调度已开始，等待第一条处理记录…':'该条调度没有处理明细。'));
    if(d.status==='running')transcript.append(node('p','Agent 正在处理…','flow-live-note'));
    if(rounds&&!steps.some(s=>s.kind==='thinking'))transcript.append(node('small','本次接口未返回可展示的思考内容','flow-footnote'));
    const footer=node('footer',null,'flow-chat-footer');
    footer.append(node('span','只读回放'),node('span','展开处理过程，可查看思考、工具入参与真实回执'));
    detail.replaceChildren(head,transcript,footer);
  }
  const yuan = n => '¥'+n.toFixed(6);
  function quote(r) {
    if(typeof ModelBilling==='undefined')return ['—','参考价目表暂不可用'];
    const c=ModelBilling.calculate(r);const ref=c.quotes.length?c.quotes.map(q=>`${q.name} ${yuan(q.amount)}`).join(' / '):c.reason||'—';
    return [c.base==null?'—':yuan(c.base)+(c.unpricedCache.length?'（仅已知项）':''),ref];
  }
  function waitInfo(r,observed) {
    const m=r.timing?.atMs||{},sdk=Number.isFinite(m.sdkTurnStarted),sent=sdk?m.sdkTurnStarted:m.bodySent,reply=sdk?m.firstSdkEvent:(m.firstData??m.firstVisible);
    const bound=reply??m.firstVisibleTimeout??m.end??(r.ended?null:(observed-Date.parse(r.submitted)/1000)*1000);
    return [sdk?'到首个 SDK 事件':'到首个 API 数据',Number.isFinite(sent)&&Number.isFinite(bound)?sec(Math.max(0,bound-sent)/1000)+(reply==null?(r.ended?'（未收到）':'（仍在等）'):''):'—'];
  }
  function renderDance({record:r,requests,phase,elapsed,receipt_error,partial,observed_at}) {
    const head=detailHeader(r.title||r.id,dated(r.created)+' · '+r.id,phase,r.requestedModel||r.model||'模型待回传');
    const body=node('div',null,'flow-dance-body'),counts=Math.max(r.requestAttempts??0,requests.length);
    const retry=r.strategy==='dance-one-call/1'?Math.max(0,counts-1):(requests.some(q=>q.stage==='全曲选段')?null:Math.max(0,counts-1));
    let fee='—';if(typeof ModelBilling!=='undefined'&&requests.length){const valid=requests.map(q=>ModelBilling.calculate(q)).filter(q=>q.base!=null);if(valid.length)fee=yuan(valid.reduce((n,q)=>n+q.base,0))+` · ${valid.length}/${counts} 轮可估`}
    const facts=kv([['任务耗时',sec(elapsed)],['请求轮次',counts],['重试 / 修正',retry??'旧版分阶段'],['基础参考小计',fee]]);facts.classList.add('flow-facts');body.append(facts);
    if(r.publicMessage)body.append(node('p',r.publicMessage,'flow-error-text'));
    if(r.error)body.append(node('p',r.error,'flow-error-text'));
    const stages=node('div');stages.append(kv([['模型',r.requestedModel||r.model],['原曲时长',sec(r.sourceSeconds)],['舞段',Number.isFinite(r.duration)?sec(r.start)+'起 · '+sec(r.duration):'—']]));
    const timeline=node('ol',null,'flow-timeline');for(const e of r.events||[]){const li=node('li');li.append(node('time',stamp(e.at)),node('span',statuses[e.stage]||e.stage));timeline.append(li)}stages.append(timeline);
    body.append(fold('任务处理时间线',stages,'stages',{meta:(r.events||[]).length+' 个阶段',open:true}));
    if(receipt_error)body.append(node('p',`请求回执暂不可读（${receipt_error}），不据此推断任务失败。`,'flow-error-text'));
    if(partial)body.append(node('p','目前只读取到部分回执，不计作完整任务费用。','flow-error-text'));
    for(const [i,q] of requests.entries()){
      const m=q.timing?.atMs||{},[baseFee,ref]=quote(q),u=q.usage||{};
      const elapsedReq=Number.isFinite(m.end)?m.end/1000:(q.ended?Date.parse(q.ended)-Date.parse(q.submitted):observed_at*1000-Date.parse(q.submitted))/1000;
      const request=node('section',null,'flow-api-request'),title=node('header');title.append(node('span',String(i+1).padStart(2,'0'),'flow-request-number'),node('strong',q.stage||'编舞请求'),node('span',outcomes[q.outcome]||q.outcome||'进行中','flow-request-outcome'));request.append(title);
      request.append(kv([['供应商 / 模型',[q.provider,q.model].filter(Boolean).join(' / ')||'—'],['请求开始',dated(q.submitted)],['请求结束',stamp(q.ended)],['本轮耗时',sec(Number.isFinite(elapsedReq)?Math.max(0,elapsedReq):null)],waitInfo(q,observed_at),['HTTP',q.httpStatus]]));
      if(q.errorDetail)request.append(copy(q.errorDetail));
      const usage=kv([['输入 / 输出',`${num(u.promptTokenCount)} / ${num(u.candidatesTokenCount)}`],['思考 / 缓存读',`${num(u.thoughtsTokenCount)} / ${num(u.cachedContentTokenCount)}`],['缓存写 / 总用量',`${num(u.cacheCreationTokenCount)} / ${num(u.totalTokenCount)}`],['基础参考',baseFee],['倍率后参考',ref]]);
      request.append(fold('用量与费用',usage,'usage-'+i,{meta:'参考价，非实际扣费'}));
      if(Object.keys(m).length){const milestones=node('ol',null,'flow-timeline');for(const [name,t] of Object.entries(m).sort((a,b)=>a[1]-b[1])){const li=node('li');li.append(node('time','+'+sec(t/1000)),node('span',stageLabels[name]||name));milestones.append(li)}request.append(fold('API 请求里程碑',milestones,'req-'+i,{meta:Object.keys(m).length+' 个节点',open:i===requests.length-1}))}
      body.append(request);
    }
    if(!requests.length&&!receipt_error)body.append(copy(phase==='ready'?'未找到模型回执（如本机生成记录）。':'等待出现第一条 API 请求回执…'));
    body.append(node('small','只读同步 18790 回执 · 等待时间取自请求里程碑 · 不推测 SDK 内部重试 · 参考价不是实际扣费','flow-footnote'));
    detail.replaceChildren(head,body);
  }
  return {select,context};
})();
