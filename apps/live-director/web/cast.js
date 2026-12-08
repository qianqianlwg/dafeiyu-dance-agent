'use strict';
window.LiveCast=(()=>{
  const scripts=new Map(), takes=new Map();
  function script(url){
    if(!scripts.has(url))scripts.set(url,new Promise((resolve,reject)=>{
      const s=document.createElement('script');s.src=url;s.onload=()=>{s.remove();resolve()};
      s.onerror=()=>{s.remove();reject(Error('无法加载本机角色渲染资源'))};document.head.append(s);
    }).catch(e=>{scripts.delete(url);throw e}));
    return scripts.get(url);
  }
  const chars=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer;
  function robot(raw){
    if(!raw||!Number.isInteger(raw.n)||raw.n<1||raw.n>10000)return null;
    const r={...raw,q:new Int16Array(chars(raw.q)),p:new Int32Array(chars(raw.root))};
    if(r.q.length!==r.n*68||r.p.length!==r.n*3)throw Error('机体舞谱尺寸无效');
    return r;
  }
  function take(id){
    if(!/^\d{8}T\d{6}Z-[a-f0-9]{10}$/.test(id))return Promise.reject(Error('舞谱编号无效'));
    if(!takes.has(id)){
      if(takes.size>=8)takes.delete(takes.keys().next().value);
      takes.set(id,new Promise((resolve,reject)=>{
        const s=document.createElement('script');s.src=`/media/dance/${id}/replay.js`;
        s.onload=()=>{try{
          const raw=window.STUDIO_TAKES?.[id];if(!raw)throw Error('舞谱未返回');
          delete window.STUDIO_TAKES[id];const t=LiveFish.unpack(raw);t.r=robot(raw.robot);resolve(t);
        }catch(e){reject(e)}finally{s.remove()}};
        s.onerror=()=>{s.remove();reject(Error('舞谱读取失败'))};document.head.append(s);
      }).catch(e=>{takes.delete(id);throw e}));
    }
    return takes.get(id);
  }
  function frameAtEnd(t){
    const sample=(a,joints)=>a?{...a,n:1,q:a.q.slice(-4*joints),p:a.p.slice(-3)}:null;
    const h=sample(t.h,22);h.follow=[[h.p[0]/1000,h.p[2]/1000]];
    return {h,r:sample(t.r,17)};
  }
  async function make(host,entry,rehearsal){
    if(entry.renderer==='vrm')return LiveFish.make(host,entry.asset);
    const stand=frameAtEnd(await take(rehearsal));
    let rig;
    if(entry.renderer==='mmd'){
      const {makeMmdAvatar}=await import('/cast-render/mmd-avatars.bundle.js');
      rig=await makeMmdAvatar(host,entry.asset);
    }else{
      await script('/cast-render/views.bundle.js');
      if(entry.asset==='human')await script('/cast-render/avatar.js');
      rig=await Deck3D.make(host,entry.asset,{});
    }
    return {draw(t,at){rig.draw(t,at);return rig.ready?.(t)!==false},
      idle(){rig.draw(stand,0);return rig.ready?.(stand)!==false},
      canRender:rig.ready?(t=stand)=>{
        if(rig.ready(t))return true;
        if(rig.physics?.().state==='failed')throw Error('角色物理计算失败');
        return false;
      }:undefined,
      view:rig.view,dispose:rig.dispose};
  }
  return {make,take};
})();
