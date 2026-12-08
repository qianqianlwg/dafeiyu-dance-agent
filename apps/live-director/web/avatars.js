'use strict';
(()=>{
 const $=id=>document.getElementById(id), scene=$('cast-scene'), msg=$('cast-loading'), onair=$('cast-on-air'), play=$('cast-play');
 const els=(tag,txt)=>{const e=document.createElement(tag);if(txt!=null)e.textContent=txt;return e};
 const get=path=>fetch(path,{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('角色库未响应');return r.json()});
 const session=Promise.all([get('/api/session'),get('/api/avatars')]).then(([a,b])=>({...a,...b}));
 let info, selected='001', showing, serial=0, firstLoading=true, motion=null, drawnAt=0;
 function list(){
   const q=$('cast-search').value.trim().toLowerCase(), groups=new Map();
   for(const [no,r] of Object.entries(info.avatars)){
     if(!`${no} ${r.name} ${r.group}`.toLowerCase().includes(q))continue;
     if(!groups.has(r.group))groups.set(r.group,[]);
     groups.get(r.group).push([no,r]);
   }
   $('cast-groups').replaceChildren(...(!groups.size?[els('p','没有匹配的角色。')]:[...groups].map(([name,rows])=>{
     const sec=els('section'), h=els('h2',`${name} · ${rows.length}`), grid=els('div');grid.className='cast-options';
     for(const [no,r] of rows){
       const b=els('button');b.className='cast-choice';b.dataset.number=no;b.dataset.sel=String(no===selected);b.dataset.live=String(r.live);
       b.setAttribute('aria-pressed',String(no===selected));b.append(els('code',no),els('span',r.name),els('small',r.live?(r.renderer==='mmd'?'可上台 · 按素材规则':'可上台 · 非商业'):'仅本机试演'));
       b.onclick=()=>choose(no);grid.append(b);
     }
     sec.append(h,grid);return sec;
   })));
 }
 function dispose(r){if(r){r.rig.dispose();r.host.remove();}}
 async function choose(no){
   const version=++serial,entry=info.avatars[no];selected=no;list();motion=null;
   $('cast-code').textContent=no;$('cast-name').textContent=entry.name;$('cast-credit').textContent=entry.credit;
   $('cast-note').textContent='';play.textContent='试跳一段';play.disabled=true;onair.hidden=!entry.live;onair.disabled=true;
   msg.hidden=false;msg.textContent='正在加载本机角色…';firstLoading=true;
   // Drop the previous scene before loading another, so fast selections do not keep WebGL contexts alive.
   dispose(showing);showing=null;scene.removeAttribute('data-role');
   const host=els('div');host.hidden=true;scene.append(host);
   try{
     const rig=await LiveCast.make(host,entry,info.rehearsal_take);
     if(version!==serial){dispose({host,rig});return;}
     host.hidden=false;showing={host,rig,no};scene.dataset.role=no;scene.dataset.state='loading';drawnAt=0;
   }catch(e){host.remove();if(version===serial){scene.dataset.state='failed';msg.textContent=`角色加载失败：${e.message}`;}}
 }
 play.onclick=async()=>{
   if(!showing)return;
   if(motion){motion=null;play.textContent='试跳一段';return;}
   const version=serial;play.disabled=true;
   try{
     const take=await LiveCast.take(info.rehearsal_take);
     if(version!==serial)return;motion={take,at:null};play.textContent='结束试跳';
   }catch(e){if(version===serial)$('cast-note').textContent=e.message}
   finally{if(version===serial)play.disabled=false;}
 };
 onair.onclick=async()=>{
   const no=selected;
   if(showing?.no!==no||!info.avatars[no]?.live||firstLoading)return;
   onair.disabled=true;
   try{
     const r=await fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json','X-Live-Key':info.token},
       body:JSON.stringify({name:'request_avatar',input:{avatar_no:no}})}),data=await r.json();
     if(no!==selected)return;
     $('cast-note').textContent=({pending_preload:'已申请上台。观众输出页预加载通过后，会在节目边界切换。',already_active:'这个角色已在观众画面。'})[data.status]||data.message||'暂未切换';
   }catch{if(no===selected)$('cast-note').textContent='直播台未响应。';}
   finally{if(no===selected)onair.disabled=false;}
 };
 function paint(now){
   requestAnimationFrame(paint);
   if(!showing||now-drawnAt<29)return;drawnAt=now;
   try{
     let ready;
     if(motion){
       const t=motion.at===null?0:(now-motion.at)/1000;
       if(t>=Math.min(12,motion.take.h.n/(motion.take.h.fps||30))){motion=null;play.textContent='试跳一段';return;}
       ready=showing.rig.draw(motion.take,t)!==false;
       scene.dataset.mode=ready?'dance':'preparing';
       if(ready&&motion.at===null)motion.at=now;
     }else{
       ready=showing.rig.idle(now/1000)!==false;
       scene.dataset.mode='idle';
     }
     if(firstLoading&&ready){firstLoading=false;msg.hidden=true;scene.dataset.state='ready';
       play.disabled=false;onair.disabled=!info.avatars[showing.no].live;}
   }catch(e){dispose(showing);showing=null;scene.dataset.state='failed';msg.hidden=false;msg.textContent=`试演失败：${e.message}`;play.disabled=true;onair.disabled=true;}
 }
 session.then(data=>{info=data;$('cast-count').textContent=Object.keys(data.avatars).length;$('cast-search').oninput=list;
   const requested=new URLSearchParams(location.search).get('role');
   choose(requested&&Object.hasOwn(data.avatars,requested)?requested:'001');})
   .catch(e=>{msg.textContent=e.message;});
 requestAnimationFrame(paint);
})();
