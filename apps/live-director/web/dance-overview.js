'use strict';
const LiveDanceOverview = (() => {
  const HOUR=3600, DAY=24*HOUR, CN=8*HOUR, P95_MIN=20;
  const issues={timeout:'模型超时',limit:'限流',gateway:'连接／网关异常',validation:'舞谱未过／需修正',refusal:'上游拒绝',local:'本地生成／资源失败',unknown:'无法归因'};
  const stateNames={pass:'舞谱通过',repair:'模型已响应，未通过',error:'API 请求失败',unknown:'回执无法判断',running:'进行中',response:'已响应，未记录验收结果'};
  const colors={api:'#80e2a8',first:'#89baff',final:'#d0b2fb',http:'#80e2a8',sdk:'#eec081',total:'#89baff',p95:'#d0b2fb',
    timeout:'#ff9589',limit:'#f8ad77',gateway:'#ee767d',validation:'#e9c56f',refusal:'#bda3ed',local:'#78a9e1',unknown:'#8793a6'};
  const date=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit'});
  const clock=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hour12:false});
  const full=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
  const time=(t,fmt=full)=>Number.isFinite(t)?fmt.format(t*1000):'—';
  const group=q=>JSON.stringify([q.provider||null,q.model||null]);
  const ANY='*';
  const parts=k=>k?JSON.parse(k):[ANY,ANY];
  const selector=(provider,model)=>provider===ANY&&model===ANY?'':JSON.stringify([provider,model]);
  const match=(g,filter)=>{const key=parts(g);return parts(filter).every((p,i)=>p===ANY||p===key[i]);};
  const groupName=(g)=>{const [p,m]=parts(g);return `${p||'通道未记录'} / ${m||'请求模型未记录'}`;};
  const pct=(r)=>r.n?`${(100*r.ok/r.n).toFixed(1)}%`:'—';
  const ratio=(r)=>`${pct(r)}${r.n?` · ${r.ok}/${r.n}`:''}`;
  const seconds=v=>Number.isFinite(v)?`${v.toFixed(v>=100?0:1)} 秒`:'—';
  const present=v=>Number.isFinite(v);
  const inRange=(v,span)=>present(v)&&v>=span.from&&v<span.to;
  function range(mode,now){
    const unit=mode==='24h'?HOUR:DAY;
    const align=t=>Math.floor((t+CN)/unit)*unit-CN;
    const from=mode==='24h'?now-DAY:align(now)-(parseInt(mode)-1)*DAY;
    return {unit,from,to:now+0.001,align};
  }
  function rate(values){ const known=values.filter(v=>typeof v==='boolean');return {ok:known.filter(Boolean).length,n:known.length}; }
  function quantile(values,q,min=1){ const v=values.filter(present).sort((a,b)=>a-b);return v.length>=min?v[Math.ceil(v.length*q)-1]:null; }
  function statistics(callRows, taskRows){
    const first=callRows.filter(({q,r})=>q.order===r.first);
    const statuses=taskRows.map(r=>r.status==='ready'?r.playable!==false:r.status==='failed'?false:null);
    const allTimes=callRows.map(x=>x.q.elapsed);
    const f=first.map(x=>x.q.state==='pass'?true:['repair','error'].includes(x.q.state)?false:null);
    const sample=(metric,q=.5,n=1)=>quantile(callRows.map(x=>x.q[metric]),q,n);
    return {api:rate(callRows.map(x=>x.q.api)),first:rate(f),final:rate(statuses),
      http:sample('firstHttp'),sdk:sample('firstSdk'),total:quantile(allTimes,.5),p95:quantile(allTimes,.95,P95_MIN),
      http95:sample('firstHttp',.95,P95_MIN), sdk95:sample('firstSdk',.95,P95_MIN),
      httpN:callRows.filter(x=>present(x.q.firstHttp)).length,sdkN:callRows.filter(x=>present(x.q.firstSdk)).length,totalN:allTimes.filter(present).length};
  }
  function project(data, mode, selectedGroup='',focus=null, onlyIssues=false, result=''){
    const span=range(mode,data.observed);
    const rows=data.records.filter(r=>inRange(r.created,span)||r.calls.some(q=>inRange(q.started,span)));
    const calls=rows.flatMap(r=>r.calls.filter(q=>q.stage!=='全曲选段')
      .map(q=>({q,r,at:q.started??r.created,g:group(q)})).filter(c=>inRange(c.at,span)));
    const showFocus=t=>!focus||focus.at==null||(t>=focus.at&&t<focus.at+span.unit);
    const groups=new Map();
    if(data.active)groups.set(group(data.active),[]);
    for(const c of calls){if(!groups.has(c.g))groups.set(c.g,[]);groups.get(c.g).push(c);}
    const matching=selectedGroup?calls.filter(c=>match(c.g,selectedGroup)):calls;
    const attributed=r=>!selectedGroup||r.calls.some(q=>q.order===r.first&&match(group(q),selectedGroup));
    const tasks=rows.filter(r=>r.calls.some(q=>q.stage!=='全曲选段')&&inRange(r.created,span)&&attributed(r));
    const slots=[];
    for(let at=span.align(span.from);at<span.to;at+=span.unit){
      const slot=slots.length;
      slots.push({at,req:[],tasks:[],issues:{},slot});
    }
    const bucket=t=>present(t)?slots[Math.round((span.align(t)-slots[0].at)/span.unit)]:null;
    const pushIssue=(bin,type)=>{if(bin)bin.issues[type]=(bin.issues[type]||0)+1;};
    for(const c of matching){const bin=bucket(c.at);if(bin){bin.req.push(c);if(c.q.issue)pushIssue(bin,c.q.issue);}}
    for(const r of tasks){const bin=bucket(r.created);if(bin){bin.tasks.push(r);if(r.localFailed)pushIssue(bin,'local');}}
    for(const r of rows){if(r.partial&&!r.calls.some(q=>q.issue==='unknown')&&attributed(r))pushIssue(bucket(r.created),'unknown');}
    const metric=statistics(matching,tasks);
    const byJob=new Map();for(const c of matching){if(!byJob.has(c.r.id))byJob.set(c.r.id,[]);byJob.get(c.r.id).push(c);}
    const list=rows.filter(r=>{
      const seen=byJob.get(r.id)||[];
      const status=r.status==='ready'&&r.playable===false?'failed':r.status;
      const incomplete=['unknown','interrupted','paused'].includes(status);
      if((result==='active'&&['ready','failed'].includes(status))||(result==='active'&&incomplete)
        ||(result==='unknown'&&!incomplete)||(result&&result!=='active'&&result!=='unknown'&&status!==result))return false;
      if(selectedGroup&&!seen.length)return false;
      const flagged=incomplete||r.partial||status==='failed';
      const local=r.localFailed&&attributed(r)&&showFocus(r.created);
      const missing=r.partial&&attributed(r)&&showFocus(r.created);
      if(focus?.issue==='local')return local;
      if(focus?.issue==='unknown')return missing||seen.some(c=>c.q.issue==='unknown'&&showFocus(c.at));
      if(focus?.issue)return seen.some(c=>c.q.issue===focus.issue&&showFocus(c.at));
      if(focus&&!showFocus(r.created)&&!seen.some(c=>showFocus(c.at)))return false;
      return !onlyIssues||flagged||seen.some(c=>c.q.issue);
    });
    return {span,groups,slots,metric,list};
  }

  const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;};
  const btn=(label,run,cls='ov-button')=>{const b=el('button',cls,label);b.type='button';b.onclick=run;return b;};
  const flag=(node,value)=>{node.setAttribute('aria-pressed',String(!!value));return node;};
  const NS='http://www.w3.org/2000/svg';
  function svg(tag,attrs={},text){const n=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text!=null)n.textContent=text;return n;}
  function accessibleSvg(node,label,select,peek){
    node.setAttribute('tabindex','0');node.setAttribute('role','button');node.setAttribute('aria-label',label);node.append(svg('title',{},label));
    node.addEventListener('pointerenter',peek);node.addEventListener('focus',peek);node.addEventListener('click',select);
    node.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}});
    return node;
  }
  const State={mode:'7d',group:'',issues:false,focus:null,result:'',all:false,expanded:false};
  let lastData=null, handle=null;
  function mount(root,read,handlers){
    dispose();const h={root,read,handlers,timer:null,updated:null,view:null};handle=h;
    draw(h);refresh(h);
  }
  function dispose(){if(handle){clearTimeout(handle.timer);handle=null;}}
  async function refresh(h){
    try{
      const result=await h.read('dance-flow/overview');if(handle!==h)return;
      if(!Array.isArray(result.records)||!present(result.observed))throw Error('看板数据格式异常');
      const key=`${result.observed}/${result.stale}`;
      if(lastData?.observed!==result.observed||lastData?.stale!==result.stale)lastData=result;
      if(h.updated!==key||h.error){h.updated=key;h.error=null;draw(h);}
    }catch(e){if(handle===h&&h.error!==e.message){h.error=e.message;draw(h);}}
    finally{if(handle===h)h.timer=setTimeout(()=>refresh(h),22000);}
  }
  function change(h,options){if(handle!==h)return;Object.assign(State,options);draw(h);}
  function draw(h){
    const oldFocus=document.activeElement?.dataset.ovFocus;
    const head=el('header','ov-head'), heading=el('div','ov-heading'), controls=el('div','ov-controls');
    heading.append(el('span','ov-eyebrow','编舞调度 / 只读监看'),el('h3',null,'近期可用性'));
    const observed=lastData?.observed, stale=lastData?.stale||h.error;
    const note=stale?(lastData?`读取中断 · 保留 ${time(observed)} 的快照`:`暂未读到编舞历史 · ${h.error||'等待 18790'}`):
      lastData?`截至 ${time(observed)}（北京时间） · 无主动探测`:'正在读取真实请求回执…';
    const updated=el('small',stale?'ov-stale':'ov-muted',note);heading.append(updated);
    const periods=el('div','ov-periods');periods.setAttribute('aria-label','观察窗口');
    for(const [mode,title] of [['24h','24 小时'],['7d','7 天'],['30d','30 天']]){const b=flag(btn(title,()=>change(h,{mode,focus:null,all:false})),State.mode===mode);b.dataset.ovFocus=mode;periods.append(b);}
    if(!lastData){head.append(heading,periods);h.root.replaceChildren(head);return;}
    const names=project(lastData,State.mode);
    if(State.group&&![...names.groups.keys()].some(g=>match(g,State.group)))State.group='';
    const view=project(lastData,State.mode,State.group,State.focus,State.issues,State.result);h.view=view;
    const opt=(v,text)=>{const e=el('option',null,text);e.value=v;return e;};
    const makeFilter=(aria,key,options,value,onChange)=>{
      const scope=el('select','ov-filter');scope.setAttribute('aria-label',aria);scope.dataset.ovFocus=key;
      for(const [v,t] of options)scope.append(opt(v,t));scope.value=value;scope.onchange=()=>onChange(scope.value);return scope;
    };
    const selected=parts(State.group), known=[...names.groups.keys()].map(parts);
    const filters=[['通道',0],['模型',1]].map(([name,i])=>{
      const choices=[...new Set(known.map(k=>k[i]))];
      return makeFilter(`筛选${name}`,`filter${i}`,[[JSON.stringify(ANY),'全部'+name],...choices.map(v=>[JSON.stringify(v),v||'未记录'+name])],JSON.stringify(selected[i]),v=>{
        const next=selected.slice();next[i]=JSON.parse(v);if(next.every(x=>x!==ANY)&&!known.some(k=>k.every((x,j)=>x===next[j])))next[1-i]=ANY;
        change(h,{group:selector(...next),focus:null,all:false});
      });
    });
    const resultFilter=makeFilter('筛选任务结果','result',[['','全部结果'],['ready','可回放'],['failed','失败'],['active','处理中'],['unknown','中断／未知']],State.result,v=>change(h,{result:v,all:false}));
    const issue=flag(btn('只看异常',()=>change(h,{issues:!State.issues,all:false})),State.issues&&!State.all);issue.dataset.ovFocus='issues';
    controls.append(periods,...filters,resultFilter,issue);head.append(heading,controls);
    const cards=el('div','ov-cards');
    const active=lastData.active&&group(lastData.active);
    const groupOrder=[...names.groups].sort((a,b)=>Number(b[0]===active)-Number(a[0]===active)||
      (b[1].reduce((n,c)=>Math.max(n,c.at),0)-a[1].reduce((n,c)=>Math.max(n,c.at),0)));
    for(const [g,cs] of groupOrder.slice(0,State.expanded?groupOrder.length:4))cards.append(card(h,g,cs,active===g));
    if(!groupOrder.length)cards.append(el('p','ov-muted','这个时间范围没有已记录的编舞请求。'));
    const strip=el('div','ov-strip');
    const legend=el('div','ov-code-legend');
    for(const [k,text] of [['pass','通过'],['repair','需修正／拒绝'],['error','API 异常'],['unknown','无法判断'],['response','已响应／未记验收'],['running','进行中']]){const e=el('span');e.append(el('i',`ov-${k}`),document.createTextNode(text));legend.append(e);}
    strip.append(legend);
    if(groupOrder.length>4){const more=btn(State.expanded?'收起通道':`查看全部 ${groupOrder.length} 个通道／模型`,()=>change(h,{expanded:!State.expanded}));more.dataset.ovFocus='groups';strip.append(more);}
    const charts=el('div','ov-charts');
    charts.append(lines(h,view,'rate'),lines(h,view,'latency'));
    const failures=bars(h,view);
    const foot=el('footer','ov-foot');
    const clear=State.focus?btn('清除图表筛选 ×',()=>change(h,{focus:null})):null;
    const all=flag(btn(State.all?'回到当前窗口':'全部历史',()=>change(h,{all:!State.all,focus:null})),State.all);all.dataset.ovFocus='all';
    const f=State.focus?` · ${State.focus.at==null?'全部时段':time(State.focus.at,view.span.unit===HOUR?full:date)}${State.focus.issue?' / '+issues[State.focus.issue]:''}`:'';
    const incomplete=view.list.filter(r=>r.partial).length;
    foot.append(el('span',null,State.all?'下方：全部历史（不应用图表筛选）':`下方：${view.list.length} 条任务${f}${incomplete?` · ${incomplete} 条回执不全`:''}`));
    if(clear)foot.append(clear);foot.append(all);
    const limits=lastData.coverage||{};
    const expl=el('p','ov-note',`只统计编舞请求，选段不混入通道指标。跨通道任务的最终结果归到首轮通道；灰色记录不当作成功或失败。${limits.omitted?` 30 天扫描上限：另有 ${limits.omitted} 条未纳入。`:''}${limits.excludedTrials?` 已排除 ${limits.excludedTrials} 条试验任务（30 天内）。`:''}`);
    h.root.replaceChildren(head,cards,strip,charts,failures,expl,foot);
    if(oldFocus)h.root.querySelector(`[data-ov-focus="${oldFocus}"]`)?.focus({preventScroll:true});
    h.handlers.showList(State.all?null:view.list,JSON.stringify([State.mode,State.group,State.issues,State.focus,State.result,State.all]));
  }
  function card(h,g,cs,current){
    const [provider,model]=JSON.parse(g), box=el('article',`ov-card${State.group===g?' is-selected':''}`);
    const cap=el('header','ov-card-cap'), name=btn(provider||'通道未记录',()=>change(h,{group:State.group===g?'':g,focus:null,all:false}),'ov-channel');
    name.setAttribute('aria-label',`筛选 ${groupName(g)}`);flag(name,State.group===g);
    const tag=el('span',current?'ov-tag is-current':'ov-tag',current?(lastData.active.configured?'当前路由':'当前未配置'):
      cs.some(c=>c.q.stage.startsWith('兜底'))?'曾执行兜底':'历史通道');
    cap.append(name,tag);box.append(cap,el('div','ov-model',model||'请求模型未记录'));
    const shown=[...cs].sort((a,b)=>a.at-b.at||a.q.order-b.q.order).slice(-60), stats=statistics(cs,[]);
    const numbers=el('div','ov-card-numbers');
    for(const [name,m,c] of [['API 响应率',stats.api,'api'],['首轮通过率',stats.first,'first']]){
      const v=el('div','ov-card-metric');v.append(el('small',null,name),el('b',`ov-${c}`,pct(m)),el('small',null,m.n?`${m.ok} / ${m.n} 个可判定样本`:'无可判定样本'));numbers.append(v);
    }
    box.append(numbers);
    const marks=el('div','ov-marks');marks.setAttribute('aria-label','最近请求（旧到新）');
    for(const c of shown){const b=btn('',()=>{h.handlers.open(c.r,c.q);},`ov-mark ov-${c.q.state}`);
      const label=`${time(c.at)} · ${c.r.title} · ${c.q.stage} · ${stateNames[c.q.state]}${c.q.http?' · HTTP '+c.q.http:''}`;
      b.title=label;b.setAttribute('aria-label',label);marks.append(b);}
    if(!shown.length)marks.append(el('span','ov-muted','此窗口无请求记录'));
    else marks.style.gridTemplateColumns=`repeat(${shown.length}, minmax(0, 1fr))`;
    box.append(marks);
    const recent=shown.findLast(c=>c.q.api===true);
    const passed=lastData.records.reduce((last,r)=>r.calls.reduce((v,q)=>q.state==='pass'&&group(q)===g?Math.max(v,q.started??r.created??0):v,last),0);
    const repairs=cs.filter(c=>c.q.state==='repair').length, failures=cs.filter(c=>c.q.state==='error').length;
    const desc=shown.length?`近期 ${shown.length} / ${cs.length} 轮 · ${failures} 次 API 异常 · ${repairs} 次未过／修正`:'不以无样本推断健康';
    box.append(el('small','ov-muted',desc),el('small','ov-muted',`最后响应 ${recent?time(recent.at):'—'} · ${stats.httpN?'首可见 P50 '+seconds(stats.http):stats.sdkN?'SDK 首事件 P50 '+seconds(stats.sdk):'首输出无实测'}`));
    if(passed)box.append(el('small','ov-muted',`最近通过 ${time(passed)}（30 天内）`));
    if(shown.length&&shown.at(-1).q.state==='error')box.append(el('small','ov-stale','最新一轮 API 异常'));
    return box;
  }
  const SIZE={w:620,h:194,l:51,r:15,t:15,b:32};
  function graph(view,max,steps,format){
    const {w,h,l,r,t,b}=SIZE, drawWidth=w-l-r, plotH=h-t-b;
    const x=(i)=>l+(i+.5)*drawWidth/view.slots.length, y=(v)=>t+(1-v/max)*plotH;
    const graph=svg('svg',{viewBox:`0 0 ${w} ${h}`,class:'ov-svg'});
    for(let i=0;i<=steps;i++){const n=max*i/steps,yy=y(n);graph.append(svg('line',{x1:l,x2:w-r,y1:yy,y2:yy,class:'ov-gridline'}),svg('text',{x:l-7,y:yy+4,'text-anchor':'end'},format(n)));}
    const step=Math.max(1,Math.ceil((view.slots.length-1)/5));
    for(const [i,s] of view.slots.entries()){if(i%step!==0&&i!==view.slots.length-1)continue;
      if(i===view.slots.length-1&&i%step===1&&view.slots.length>7)continue;
      graph.append(svg('text',{x:x(i),y:h-9,'text-anchor':'middle'},time(s.at,view.span.unit===HOUR?clock:date)));}
    return {graph,x,y,drawWidth,plotH};
  }
  function chart(title,sub){const elmt=el('section','ov-chart');const head=el('header','ov-chart-cap');head.append(el('h4',null,title),el('small',null,sub));elmt.append(head);return elmt;}
  function lineLegend(series){const n=el('div','ov-chart-legend');for(const [key,txt] of series){const s=el('span');s.append(el('i'),document.createTextNode(txt));s.firstElementChild.style.backgroundColor=colors[key];n.append(s);}return n;}
  function lines(h,view,kind){
    const isRate=kind==='rate', s=view.slots.map(b=>statistics(b.req,b.tasks));
    const series=isRate?[['api','API 响应率'],['first','首轮通过率'],['final','最终可回放率']]:
      [['http','HTTP 首可见 P50'],['sdk','SDK 首事件 P50'],['total','整轮 P50'],['p95','整轮 P95（≥20）']];
    const measure=(v,k)=>isRate?(v[k].n?100*v[k].ok/v[k].n:null):v[k];
    const m=Math.max(1,...s.flatMap(v=>series.map(([k])=>measure(v,k)??0)));
    const max=isRate?100:Math.ceil(m/10)*10;
    const {graph:g,x,y,drawWidth,plotH}=graph(view,max,4,n=>isRate?`${n}%`:`${Math.round(n)}s`);
    const title=isRate?'成功趋势':'响应与请求延迟';
    g.setAttribute('aria-label',title);
    const pane=chart(title,isRate?'可判定样本为分母 · 无样本留空':'首可见输出与 SDK 事件分开 · 不包含排队和渲染');
    const summary=el('div','ov-chart-summary');
    if(isRate){for(const [k,text] of series){const e=el('span');e.append(el('small',null,text),el('strong',null,ratio(view.metric[k])));summary.append(e);}}
    else for(const [k,text] of series){if(k==='p95'&&!present(view.metric[k]))continue;const e=el('span');e.append(el('small',null,text),el('strong',null,seconds(view.metric[k])));summary.append(e);}
    pane.append(summary);
    for(const [k] of series){
      let prev=null;
      for(const [i,v] of s.entries()){
        const n=measure(v,k);if(n==null){prev=null;continue;}
        const xx=x(i),yy=y(n);
        if(prev)g.append(svg('line',{x1:prev[0],y1:prev[1],x2:xx,y2:yy,stroke:colors[k],'stroke-width':2,'stroke-dasharray':k==='p95'?'5 4':'none','pointer-events':'none'}));
        g.append(svg('circle',{cx:xx,cy:yy,r:2.6,fill:colors[k],'pointer-events':'none'}));prev=[xx,yy];
      }
    }
    const foot=el('p','ov-chart-foot',s.some(v=>series.some(([k])=>measure(v,k)!=null))?'悬停或聚焦查看数值 · 点击下钻任务':'当前窗口没有符合该口径的样本');
    for(const [i,b] of view.slots.entries()){
      const v=s[i];if(!series.some(([k])=>measure(v,k)!=null))continue;
      const msg=isRate?series.map(([k,t])=>`${t} ${ratio(v[k])}`):
        [`HTTP 首可见 ${seconds(v.http)} / ${seconds(v.http95)}（P50 / P95，n=${v.httpN}）`,
         `SDK 首事件 ${seconds(v.sdk)} / ${seconds(v.sdk95)}（n=${v.sdkN}）`,
         `整轮 ${seconds(v.total)} / ${seconds(v.p95)}（n=${v.totalN}）`];
      const details=`${time(b.at,view.span.unit===HOUR?full:date)} · ${msg.join('　')}`;
      const pick=State.focus?.at===b.at&&!State.focus.issue;
      const width=drawWidth/view.slots.length;
      g.append(accessibleSvg(svg('rect',{x:x(i)-width/2,y:SIZE.t,width,height:plotH,class:`ov-hit${pick?' is-picked':''}`}),details,
        ()=>change(h,{focus:{at:b.at},all:false}),()=>{foot.textContent=details;}));
    }
    pane.append(g,lineLegend(series),foot);return pane;
  }
  function bars(h,view){
    const sums=view.slots.map(b=>Object.values(b.issues).reduce((a,n)=>a+n,0));
    const peak=Math.max(1,...sums), max=peak<=4?peak:Math.ceil(peak/4)*4;
    const {graph:g,x,y,drawWidth}=graph(view,max,Math.min(4,max),n=>String(Math.floor(n)));
    const pane=chart('异常与修正分布','按请求或明确的本地失败计数 · 同一任务可出现多类');
    const foot=el('p','ov-chart-foot',sums.some(Boolean)?'点击颜色段可筛选该时段与异常分类':'当前窗口无已记录异常');
    g.setAttribute('aria-label','按时间堆叠的失败分类');
    g.setAttribute('preserveAspectRatio','xMinYMid meet');
    const width=Math.min(40,0.66*drawWidth/view.slots.length);
    for(const b of view.slots){let bottom=0;
      for(const [key,name] of Object.entries(issues)){
        const n=b.issues[key];if(!n)continue;
        const yy=y(bottom+n), tall=y(bottom)-yy, msg=`${time(b.at,view.span.unit===HOUR?full:date)} · ${name} ${n} 条`;
        g.append(accessibleSvg(svg('rect',{x:x(b.slot)-width/2,y:yy,width,height:tall,fill:colors[key],class:'ov-bar'}),msg,
          ()=>change(h,{focus:{at:b.at,issue:key},all:false}),()=>{foot.textContent=msg;}));bottom+=n;
      }
    }
    const categories=el('div','ov-issue-sums');
    for(const [key,name] of Object.entries(issues)){
      const n=view.slots.reduce((sum,b)=>sum+(b.issues[key]||0),0);
      const b=btn('',()=>change(h,{focus:{at:null,issue:key},all:false}),'ov-button ov-issue-total');
      b.setAttribute('aria-label',`筛选 ${name} ${n} 条`);b.disabled=!n;
      flag(b,State.focus?.at==null&&State.focus?.issue===key);
      const swatch=el('i');swatch.style.backgroundColor=colors[key];b.append(swatch,el('span',null,name),el('b',null,n));categories.append(b);
    }
    pane.classList.add('ov-failure-chart');pane.append(g,categories,foot);return pane;
  }
  return {mount,dispose,project,statistics,groupName};
})();
if(typeof module==='object'&&module.exports)module.exports=LiveDanceOverview;
