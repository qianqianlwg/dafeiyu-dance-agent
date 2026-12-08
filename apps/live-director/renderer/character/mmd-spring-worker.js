import {createSpringBake} from './mmd-spring-solver.js';

let current;
self.onmessage=({data:msg})=>{
 if(msg.cancel){if(current?.key===msg.cancel)current=null;return;}
 const job=current={key:msg.key};
 try{
  const bake=createSpringBake(msg.id,msg.snapshot,msg.plan,msg.h);
  const tick=()=>{
   if(current!==job)return;
   try{
    const result=bake.step(45);
    if(result){current=null;self.postMessage({key:job.key,result},[result.data.buffer]);}
    else setTimeout(tick,0);
   }catch(error){current=null;self.postMessage({key:job.key,error:String(error.message||error)});}
  };
  tick();
 }catch(error){current=null;self.postMessage({key:job.key,error:String(error.message||error)});}
};
