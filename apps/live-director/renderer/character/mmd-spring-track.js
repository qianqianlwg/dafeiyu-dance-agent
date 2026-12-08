let worker,active,nextKey=0;
const queue=[],tracks=new WeakMap(),resident=new Map();
let bytes=0;
const byteBudget=144*1024*1024;
function notify(entry){for(const view of entry.views)view.changed?.()}
function trim(){
 for(const [e,n] of resident){
  if(bytes<=byteBudget)break;
  if(e.views.size)continue;
  resident.delete(e);bytes-=n;e.roles.delete(e.id);
 }
}
function done(entry,result,error){
 active=null;entry.result=result;entry.error=error;entry.input=null;
 if(result){resident.set(entry,result.data.byteLength);bytes+=result.data.byteLength;trim()}
 notify(entry);queueMicrotask(pump);
}
function pump(){
 if(active)return;
 while(queue.length){
  const entry=queue.shift();if(!entry.views.size)continue;
  active=entry;
  try{
   if(!worker){
    worker=new Worker('/mmd-spring-worker.bundle.js');
    worker.onmessage=({data:{key,result,error}})=>{if(active?.key===key)done(active,result,error)};
    worker.onerror=event=>{
     worker.terminate();worker=null;
     if(active)done(active,null,event.message||'SpringBone worker failed to load');
    };
   }
   worker.postMessage({key:entry.key,...entry.input});
  }catch(e){done(entry,null,e.message)}
  return;
 }
}

export function makeSpringTrack(id,plan,getSnapshot,changed){
 let entry,take;
 const view={changed};
 const modes=Object.fromEntries([...new Set(plan.joints.map(j=>j.mode))].map(mode=>[mode,plan.joints.filter(j=>j.mode===mode).length]));
 function detach(){
  if(!entry)return;
  entry.views.delete(view);
  if(!entry.views.size&&!entry.result){
   if(entry===active){worker?.postMessage({cancel:entry.key});active=null}
   const index=queue.indexOf(entry);if(index!==-1)queue.splice(index,1);
   entry.roles.delete(id);entry.input=null;
   queueMicrotask(pump);
  }
  entry=null;trim();
 }
 return {
  get(next){
   if(take!==next){
    detach();take=next;
    if(!take)return null;
    let roles=tracks.get(take);if(!roles)tracks.set(take,roles=new Map());
    entry=roles.get(id);
    if(!entry){
     const {n,fps=30,q,p}=take.h;
     roles.set(id,entry={id,key:++nextKey,roles,views:new Set(),input:{id,plan,snapshot:getSnapshot(),h:{n,fps,q,p}}});
     queue.push(entry);
    }
    entry.views.add(view);
    if(resident.has(entry)){const n=resident.get(entry);resident.delete(entry);resident.set(entry,n)}
    pump();
   }
   return entry?.result??null;
  },
  status(){return {mode:'springbone',state:entry?.error?'failed':entry?.result?'ready':'preparing',error:entry?.error,
    track:entry?.key,frames:entry?.result?.frameCount,joints:plan.joints.length,colliders:plan.colliders.length,parts:modes}},
  dispose(){detach();take=null;},
 };
}

export function applySpringFrame(track,bones,t,v,q){
 const {data,fps,frameCount}=track,f=Math.min(frameCount-1,Math.max(0,t*fps)),a=Math.floor(f),b=Math.min(a+1,frameCount-1),u=f-a;
 for(let k=0;k<bones.length;k++){
  const bone=bones[k],from=(a*bones.length+k)*7,to=(b*bones.length+k)*7;
  bone.position.fromArray(data,from).lerp(v.fromArray(data,to),u);
  bone.quaternion.fromArray(data,from+3).normalize().slerp(q.fromArray(data,to+3).normalize(),u);
 }
}
