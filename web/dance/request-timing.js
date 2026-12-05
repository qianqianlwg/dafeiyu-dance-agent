const RequestTiming = (() => {
 const phases=[['准备并序列化','attachmentsReady','jsonReady'],['建立连接','connectStart','connected'],['写入请求','connected','bodySent'],['等待响应头','bodySent','headers'],['等待开流（从请求发完）','bodySent','firstData'],['开流后等待可见正文','firstData','firstVisible'],['历史未开流超时（从请求发完）','bodySent','streamOpenTimeout'],['首段可见正文超时（从请求发完）','bodySent','firstVisibleTimeout'],['接收剩余正文','firstVisible','lastVisible'],['流结束与解析','lastVisible','parsed']];
 const box=document.getElementById('requestClock');let seq=0;
 const node=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
 const sec=ms=>(ms/1000).toFixed(3)+' 秒';
 async function archive(r){
  const n=++seq;box.textContent='读取请求回执…';
  try {
   const res=await fetch('/api/request-billing/'+encodeURIComponent(r.id),{cache:'no-store'});if(!res.ok)throw Error(res.status);
   const j=await res.json();if(n!==seq)return;box.replaceChildren();
   if(!j.requests.length){box.textContent='暂无模型请求回执。';return}
   if(j.requests.length>1)box.append(node('p',(r.strategy==='dance-one-call/1'?'本次调度':'历史记录')+' · '+j.requests.length+' 次独立请求'));
   for(const x of j.requests){
    const a=x.timing?.atMs||{},d=node('details',''),sum=a.end??(Date.parse(x.ended)-Date.parse(x.submitted));
    d.append(node('summary',x.stage+' · '+x.model+' · '+(Number.isFinite(sum)?sec(sum):'未记录总耗时')));
    const table=document.createElement('table');
    for(const [label,f,t] of phases)if(Number.isFinite(a[f])&&Number.isFinite(a[t])){
     table.insertRow().append(node('th',label),node('td',sec(a[t]-a[f])));
    }
    if(!Number.isFinite(a.firstData)&&Number.isFinite(a.headers)&&Number.isFinite(a.firstVisible)){
     table.insertRow().append(node('th','从响应头到可见正文'),node('td',sec(a.firstVisible-a.headers)));
    }
    if(Number.isFinite(a.bodySent)&&Number.isFinite(a.firstVisible))d.append(node('p','首段可见正文（从请求发完）：'+sec(a.firstVisible-a.bodySent)));
    else if(Number.isFinite(a.firstVisible))d.append(node('p','首段可见正文：'+sec(a.firstVisible)));
    if(x.errorDetail)d.append(node('p',x.errorDetail));
    d.append(table);box.append(d);
   }
  }catch{if(n===seq)box.textContent='请求回执读取失败。'}
 }
 const stage=(s,r)=>s==='choreographing'&&r.strategy==='agent-v1'?'历史编舞请求':(stages[s]||s);
 return {archive,stage};
})();
