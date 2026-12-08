// Deterministic DOM regression: no browser, network, model, audio or live data writes.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=process.env.LIVE_ACTIVITY_ROOT||path.resolve(__dirname,'..');
const script=process.env.LIVE_ACTIVITY_SCRIPT||path.join(root,'web/activity.js');
const cssPath=process.env.LIVE_ACTIVITY_CSS||path.join(root,'web/activity.css');
class Element {
  constructor(tag){this.tagName=tag.toLowerCase();this.children=[];this.dataset={};this.attrs={};this.className='';this._text='';this.scrollTop=0;this.hidden=false;this.open=false;this.disabled=false;this.parentElement=null;this.classList={add:(...names)=>{this.className=[...new Set([...this.className.split(' '),...names])].filter(Boolean).join(' ')}}}
  set textContent(v){this._text=String(v);this.children=[]}get textContent(){return this._text+this.children.map(e=>e.textContent).join(' ')}
  append(...nodes){for(const e of nodes){e.parentElement=this;this.children.push(e)}}
  prepend(...nodes){for(const e of nodes)e.parentElement=this;this.children.unshift(...nodes)}
  replaceChildren(...nodes){this._text='';this.children=[];this.append(...nodes)}
  setAttribute(k,v){this.attrs[k]=String(v)}getAttribute(k){return this.attrs[k]??null}
  matches(q){if(q==='details[data-key]')return this.tagName==='details'&&this.dataset.key!=null;if(q.startsWith('.'))return this.className.split(' ').includes(q.slice(1));return this.tagName===q}
  querySelectorAll(q){const result=[];for(const child of this.children){if(child.matches(q))result.push(child);result.push(...child.querySelectorAll(q))}return result}
  querySelector(q){return this.querySelectorAll(q)[0]||null}
  remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(e=>e!==this)}
  click(){if(!this.disabled)this.onclick?.()}
}
const panel=new Element('div'),danceTab=new Element('button');
const document={createElement:t=>new Element(t),getElementById:id=>id==='activity'?panel:id==='tab-dance'?danceTab:null};
const now=1796639770;
const agentRows={items:[{id:'a',label:'暂 · 换模 999',source:'spider',status:'done',started:now,ended:now+3},{id:'b',label:'request_avatar',source:'operator',status:'failed',started:now-10,ended:now-9}],next:25};
const details={a:{dispatch:agentRows.items[0],steps:[
 {seq:1,at:now,kind:'input',data:{events:[{nick:'暂',text:'换模 999 <script>alert(1)</script>'}]}},
 {seq:2,at:now,kind:'llm_start',data:{step:1,model:'fixture-model',tools:['request_avatar']}},
 {seq:3,at:now+1,kind:'llm_reply',data:{step:1,text:[],tokens:1500,seconds:1}},
 {seq:4,at:now+1,kind:'thinking',data:{step:1,text:'仅展示 API 实际返回的测试思考'}},
 {seq:5,at:now+1,kind:'tool_call',data:{tool:'request_avatar',input:{avatar_no:'999'}}},
 {seq:6,at:now+2,kind:'tool_result',data:{tool:'request_avatar',status:'invalid_avatar',seconds:.2,result:{status:'invalid_avatar',message:'不存在的模型'}}},
 {seq:7,at:now+2,kind:'llm_start',data:{step:2,model:'fixture-model',tools:['request_avatar']}},
 {seq:8,at:now+3,kind:'llm_reply',data:{step:2,text:['没有 999 号哦','可以看看角色库'],tokens:1900,seconds:1}}
]},b:{dispatch:agentRows.items[1],steps:[{seq:9,at:now-10,kind:'tool_call',data:{tool:'request_avatar',input:{avatar_no:'101'}}},{seq:10,at:now-9,kind:'error',data:{message:'模型预加载失败'}}]}};
const job='20261207T180000Z-abcdef1234',linked='20261207T180001Z-abcdef1234';
const danceRows={items:[{id:job,title:'演员 · Live',status:'choreographing',created:'2026-12-07T10:00:00Z',model:'fixture-dance'}],next:null};
const danceDetail={record:{...danceRows.items[0],requestAttempts:1,strategy:'dance-one-call/1',events:[{at:'2026-12-07T10:00:00Z',stage:'queued'}]},phase:'waiting',elapsed:24,requests:[{model:'fixture-dance',provider:'fixture',submitted:'2026-12-07T10:00:00Z',stage:'编舞',timing:{atMs:{bodySent:20}},usage:{promptTokenCount:120},httpStatus:200}],observed_at:1796637624,receipt_error:null,partial:false};
const calls=[],timers=new Map(),holds=new Map();let timeoutId=0,detailFail=false;
const clone=value=>JSON.parse(JSON.stringify(value));
async function fetch(url,options){
  calls.push({url,options});assert(!options.method||options.method==='GET');assert.equal(options.headers['X-Live-Key'],'fixture-token');
  if(holds.has(url))await holds.get(url);
  if(url==='/api/agent-traces')return {ok:true,json:async()=>clone(agentRows)};
  if(url==='/api/agent-traces?before=25')return {ok:true,json:async()=>({items:[],next:null})};
  if(url.startsWith('/api/agent-traces/')){const id=url.split('/').at(-1);if(detailFail)return {ok:false,json:async()=>({message:'fixture unavailable'})};return {ok:true,json:async()=>clone(details[id])}}
  if(url==='/api/dance-flow')return {ok:true,json:async()=>clone(danceRows)};
  if(url==='/api/dance-flow/'+job||url==='/api/dance-flow/'+linked)return {ok:true,json:async()=>clone(danceDetail)};
  throw Error('Unexpected API call '+url);
}
const sandbox={document,fetch,AbortSignal,console,setTimeout:fn=>{const id=++timeoutId;timers.set(id,fn);return id},clearTimeout:id=>timers.delete(id)};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync(script,'utf8')+'\nglobalThis.activity=LiveActivity;',sandbox);
const ui=sandbox.activity,auth=Promise.resolve({token:'fixture-token'});danceTab.onclick=()=>ui.select('dance',auth);
const flush=async()=>{for(let i=0;i<12;i++)await new Promise(resolve=>setImmediate(resolve))};
const tick=async()=>{const first=timers.entries().next().value;assert(first,'Polling timer missing');timers.delete(first[0]);first[1]();await flush()};
const selected=()=>panel.querySelectorAll('.flow-row').find(e=>e.getAttribute('aria-current')==='true');
const detail=()=>panel.querySelector('.flow-detail');
(async()=>{
  ui.context({tokens:5234,count:1});ui.select('agent',auth);await flush();
  assert.equal(selected().dataset.id,'a');assert.equal(panel.querySelector('.flow-workspace').children.length,2);
  assert(panel.textContent.includes('5,234 tokens'));assert.equal(panel.querySelectorAll('.flow-message').length,2);
  assert.equal(panel.getAttribute('data-view'),'agent');assert.equal(panel.querySelectorAll('.flow-assistant-turn').length,1);assert.equal(panel.querySelectorAll('.flow-chat-author').length,1);
  assert.equal(panel.querySelectorAll('.flow-process').length,1);assert.equal(panel.querySelector('.flow-process').open,false);
  const reply=panel.querySelectorAll('.flow-message').find(e=>e.className.includes('is-assistant'));assert(reply);assert.equal(reply.querySelector('.flow-message-author'),null);
  assert(panel.querySelector('.flow-chat-footer').textContent.includes('只读回放'));
  assert.equal(panel.querySelectorAll('script').length,0);assert(detail().textContent.includes('<script>alert(1)</script>'));
  assert(detail().textContent.includes('没有 999 号哦\n可以看看角色库'));
  assert.equal(panel.querySelectorAll('.flow-tool-call').length,1);assert.equal(panel.querySelectorAll('.flow-tool-result').length,1);
  const outer=panel.querySelector('.flow-process');outer.open=true;
  const thinking=panel.querySelector('.flow-thinking');assert.equal(thinking.open,false);thinking.open=true;
  details.a.steps.push({seq:11,at:now+4,kind:'compact_done',data:{summary:'测试压缩摘要',chars:6,seconds:.3}});await tick();
  assert.equal(panel.querySelector('.flow-thinking').open,true,'Polling collapsed an open disclosure');assert.equal(panel.querySelector('.flow-process').open,true,'Polling collapsed grouped process');
  const oldText=details.a.steps[7].data.text;details.a.steps[7].data.text='单段正文也能显示';await tick();assert(detail().textContent.includes('单段正文也能显示'));details.a.steps[7].data.text=oldText;await tick();
  panel.querySelectorAll('.flow-row')[1].click();await flush();assert.equal(selected().dataset.id,'b');assert(detail().textContent.includes('主播手动执行'));assert.equal(detail().querySelector('.flow-process').open,true,'Errors should open the process');
  details.new={dispatch:{id:'new',label:'新评论',source:'spider',started:now+5,status:'running'},steps:[]};agentRows.items.unshift({id:'new',label:'新评论',source:'spider',started:now+5,status:'running'});await tick();assert.equal(selected().dataset.id,'b','New arrivals stole selection');
  detailFail=true;await tick();assert(detail().querySelector('.flow-issue-live'));assert(detail().textContent.includes('模型预加载失败'));
  detailFail=false;await tick();assert.equal(detail().querySelector('.flow-issue-live'),null);
  ui.select('dance',auth);await flush();assert(detail().textContent.includes('等待 API 响应'));assert(detail().textContent.includes('仍在等'));assert(detail().textContent.includes('参考价不是实际扣费'));
  ui.select('agent',auth);await flush();assert.equal(selected().dataset.id,'b','Tab switch lost selection');
  // A late result from a previously selected row must not replace the current one.
  panel.querySelectorAll('.flow-row').find(e=>e.dataset.id==='a').click();await flush();let release;holds.set('/api/agent-traces/b',new Promise(r=>release=r));
  panel.querySelectorAll('.flow-row').find(e=>e.dataset.id==='b').click();await flush();panel.querySelectorAll('.flow-row').find(e=>e.dataset.id==='a').click();await flush();release();holds.clear();await flush();assert.equal(selected().dataset.id,'a');assert(detail().textContent.includes('没有 999 号哦'));
  details.a.steps[5].data.result.job_id=linked;await tick();panel.querySelector('.flow-link').click();await flush();assert(calls.some(c=>c.url==='/api/dance-flow/'+linked),'Linked dance detail was not opened');
  ui.select('agent',auth);await flush();panel.querySelector('.flow-pager').children[2].click();await flush();assert(panel.textContent.includes('暂无调度记录'));assert(panel.textContent.includes('还没有调度记录'));
  panel.querySelector('.flow-pager').children[0].click();await flush();assert.equal(selected().dataset.id,'new');
  const css=fs.readFileSync(cssPath,'utf8');assert(css.includes('.flow-workspace'));assert(!css.includes('.flow-index'));assert(!css.includes('position:fixed'));
  const html=fs.readFileSync(path.join(root,'web/index.html'),'utf8');
  const start=html.indexOf('<section class="card operations"');assert(start>html.indexOf('<section class="card interaction"'));assert(start>html.indexOf('</section></div>'));
  assert(!html.slice(html.indexOf('<section class="card interaction"'),start).includes('id="activity"'),'Diagnostics moved into upper audience panel');
  console.log('PASS: LLM-style assistant lane, plain reply, grouped process, nested disclosure state, visible errors, string replies, sidebar list, default selection, chat messages, safe text, tools/thinking, polling preservation, tab memory, stale-result guard, API errors, dance timing, linked jobs, pagination/empty state, bottom placement; GET only');
})().catch(error=>{console.error(error);process.exitCode=1});
