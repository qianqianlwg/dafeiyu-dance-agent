import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import spec from './fish-rig.json';
import {regularCast,standardRig} from './character/rigged-cast.js';

const assets=new Map(), vec=()=>new T.Vector3(), quat=()=>new T.Quaternion();
const sourceRestInv=spec.canonicalInv.map(v=>quat().fromArray(v)),offsets=spec.offsets.map(v=>vec().fromArray(v));
function getBytes(id,packed){
  const key=(packed?'deck:':'vrm:')+id;
  if(!assets.has(key)){
    const read=packed?new Promise((resolve,reject)=>{
      const script=document.createElement('script');script.src='/avatars/'+id+'.js';
      script.onload=()=>{try{const value=window.DanceAvatarFiles?.[id];if(!value)throw Error('模型资源无效');
        delete window.DanceAvatarFiles[id];resolve(Uint8Array.from(atob(value),c=>c.charCodeAt(0)).buffer);}
        catch(e){reject(e)}finally{script.remove()}};
      script.onerror=()=>{script.remove();reject(Error('人物模型读取失败'))};document.head.append(script);
    }):fetch('/avatars/'+id+'.vrm').then(r=>{if(!r.ok)throw Error('无法读取带表情的本机 VRM');return r.arrayBuffer()});
    assets.set(key,read.catch(e=>{assets.delete(key);throw e}));
    if(assets.size>3)assets.delete(assets.keys().next().value);
  }
  return assets.get(key);
}
// Playback uses the authored feet and jumping clearance from the same source take.
// Sample just the extremal shoe vertices to avoid skinning a full mesh on the CPU.
function shoeContact(mesh,footBones){
  if(!mesh.isSkinnedMesh||(!footBones&&![].concat(mesh.material).some(m=>m?.name?.includes('Shoes'))))return [];
  const g=mesh.geometry,p=g.attributes.position,w=g.attributes.skinWeight,bi=g.attributes.skinIndex;
  const groups=new Map(),v=vec(),dirs=[[0,-1,0],[0,-1,1],[0,-1,-1],[1,-1,0],[-1,-1,0]];
  // A GLTF primitive can use a subset of a shared vertex buffer.
  const range=g.index?new Set(g.index.array):Array.from({length:p.count},(_,i)=>i);
  for(const i of range){let lead=0;for(let k=1;k<4;k++)if(w.getComponent(i,k)>w.getComponent(i,lead))lead=k;
    const bone=mesh.skeleton.bones[bi.getComponent(i,lead)],name=bone.name;
    if(footBones?!footBones.has(bone):!/_(Foot|ToeBase)$/.test(name))continue;
    if(!groups.has(name))groups.set(name,dirs.map(()=>[-Infinity,0]));v.fromBufferAttribute(p,i);
    dirs.forEach(([x,y,z],k)=>{const n=v.x*x+v.y*y+v.z*z,s=groups.get(name)[k];if(n>s[0]){s[0]=n;s[1]=i}});
  }
  return [...new Set([...groups.values()].flat().map(x=>x[1]))];
}
export async function loadFish(id,{packed=false}={}){
  if(packed&&!regularCast.has(id))throw Error('直播角色不支持此模型资源');
  const loader=new GLTFLoader();
  if(!packed)loader.register(p=>new VRMLoaderPlugin(p,{autoUpdateHumanBones:false}));
  const gl=await loader.parseAsync(await getBytes(id,packed),''),vrm=gl.userData.vrm;
  if(!packed){if(!vrm)throw Error('未找到 VRM 骨架');VRMUtils.rotateVRM0(vrm);}
  const rig=packed?standardRig(gl,id):null,body=rig?.body??vrm.scene,base=new T.Group();base.add(body);body.updateWorldMatrix(true,true);
  const bounds=new T.Box3().setFromObject(body,true),height=bounds.getSize(vec()).y;
  const hasLip=Boolean(vrm?.expressionManager?.getExpression('aa'));
  const joints=rig?.joints??spec.joints.map(n=>body.getObjectByName(n));
  if(joints.some(j=>!j))throw Error('缺少舞谱所需关节');
  const rest=joints.map(j=>j.getWorldPosition(vec())),canonical=joints.map(j=>j.getWorldQuaternion(quat()));
  for(const [j,c] of [[1,4],[2,5],[4,7],[5,8],[16,18],[17,19],[18,20],[19,21]]){
    const direction=rest[c].clone().sub(rest[j]).normalize(),axis=j<16?vec().set(0,-1,0):vec().set(j%2?-1:1,0,0);
    const q=quat().setFromUnitVectors(direction,axis);canonical[j].premultiply(q);if(c>=20)canonical[c].premultiply(q)
  }
  const basis=canonical.map((q,i)=>sourceRestInv[i].clone().multiply(q)),scale=rest[0].y/spec.hipsHeight;
  const sp=joints.map(quat),sw=joints.map(quat),pos=joints.map(vec),q=quat(),q2=quat(),v=vec();
  const contacts=[],probes=new Float64Array(spec.probeCount),parentMap=new Map(joints.map((j,i)=>[j,i]));
  const parents=joints.map(j=>parentMap.get(j.parent)??-1),external=joints.map((j,i)=>parents[i]<0?j.parent.getWorldQuaternion(quat()).invert():null);
  const footBones=new Set([7,8,10,11].map(i=>joints[i]));
  body.traverse(o=>{if(!o.isSkinnedMesh)return;o.frustumCulled=false;const ids=shoeContact(o,footBones);if(ids.length)contacts.push([o,ids])});
  let last=null,lastTake=null;
  const bind=joints.map(j=>j.quaternion.clone());
  const relaxed=bind.map(q=>q.clone());
  for(const [i,c,sign] of [[16,18,1],[17,19,-1]]){
    const p=joints[i].parent.getWorldQuaternion(quat());
    const direction=rest[c].clone().sub(rest[i]).normalize();
    const lower=quat().setFromUnitVectors(direction,vec().set(sign*.22,-1,.08).normalize());
    relaxed[i].copy(p.clone().invert().multiply(lower).multiply(p).multiply(bind[i]));
  }
  let lastIdle=null;
  function idle(t,mouth=0){
    joints.forEach((j,i)=>j.quaternion.copy(relaxed[i]));
    joints[3].quaternion.multiply(quat().setFromAxisAngle(vec().set(0,0,1),.018*Math.sin(t*1.6)));
    base.position.set(0,-bounds.min.y,0);base.updateMatrixWorld(true);
    const lip=Math.max(0,Math.min(1,mouth));
    vrm?.expressionManager?.setValue('aa',lip);
    if(!hasLip)joints[14].quaternion.multiply(quat().setFromAxisAngle(vec().set(1,0,0),lip*.055));
    const phase=t%4.6;vrm?.expressionManager?.setValue('blink',phase<.15?Math.sin(phase/.15*Math.PI)*.92:0);
    if(vrm){if(lastIdle===null){vrm.springBoneManager?.reset();vrm.update(0)}else vrm.update(Math.min(.035,Math.max(0,t-lastIdle)));}
    lastIdle=t;last=null;lastTake=null;
    return {x:rest[0].x,z:rest[0].z,clearance:0,lip};
  }
  function draw(take,t){
    lastIdle=null;vrm?.expressionManager?.setValue('aa',0);vrm?.expressionManager?.setValue('blink',0);

    const h=take.h,frame=Math.min(h.n-1,Math.max(0,t*(h.fps||30))),i=Math.floor(frame),j=Math.min(h.n-1,i+1),u=frame-i;
    const root=c=>(h.p[3*i+c]+(h.p[3*j+c]-h.p[3*i+c])*u)/1000;
    for(const n of spec.order){
      const a=4*(22*i+n),b=4*(22*j+n);q.fromArray(h.q,a).normalize().slerp(q2.fromArray(h.q,b).normalize(),u);
      const parent=spec.parent[n];if(parent<0){sp[n].copy(q);pos[n].set(root(0),root(1),root(2))}else{
        sp[n].multiplyQuaternions(sp[parent],q);pos[n].copy(offsets[n]).applyQuaternion(sp[parent]).add(pos[parent])}
      sw[n].multiplyQuaternions(sp[n],basis[n]).normalize();
      const p=parents[n];if(p<0)joints[n].quaternion.multiplyQuaternions(external[n],sw[n]);else joints[n].quaternion.copy(sw[p]).invert().multiply(sw[n]);
    }
    rig?.follow?.(sw,h,t);probes.fill(0);
    for(const [n,idx,pts,weights] of spec.supports){const {x,y,z,w}=sp[n],yx=2*(x*y+w*z),yy=1-2*(x*x+z*z),yz=2*(y*z-w*x);
      for(let k=0;k<idx.length;k++){const pt=pts[k];probes[idx[k]]+=(pos[n].y+yx*pt[0]+yy*pt[1]+yz*pt[2])*weights[k]}}
    const clearance=Math.max(0,Math.min(...probes))*scale;
    base.position.set(root(0)*scale-rest[0].x,0,root(2)*scale-rest[0].z);base.updateMatrixWorld(true);
    let low=Infinity;for(const [o,ids] of contacts)for(const k of ids)low=Math.min(low,o.getVertexPosition(k,v).applyMatrix4(o.matrixWorld).y);
    if(!Number.isFinite(low))low=Math.min(...[7,8,10,11].map(k=>joints[k].getWorldPosition(v).y))-.018;
    base.position.y=clearance-low+.001;base.updateMatrixWorld(true);
    const dt=last===null?0:t-last;if(vrm){if(lastTake!==take||dt<0||dt>.16||last===null){vrm.springBoneManager?.reset();vrm.update(0)}
    else if(dt>0){const steps=Math.min(5,Math.ceil(dt*60));for(let s=0;s<steps;s++)vrm.update(dt/steps)}}
    last=t;lastTake=take;
    return {x:root(0)*scale,z:root(2)*scale,clearance};
  }
  const stageHeight=rest[15].y-bounds.min.y;
  return {root:base,stageHeight,motionUnit:scale,height,originX:rest[0].x,originZ:rest[0].z,hasLip,idle,poseAt:draw,dispose(){
    const textures=new Set(),materials=new Set(),geos=new Set(),skels=new Set();base.traverse(o=>{
      if(o.skeleton)skels.add(o.skeleton);if(o.geometry)geos.add(o.geometry);for(const m of [].concat(o.material||[])){materials.add(m);for(const t of Object.values(m))if(t?.isTexture)textures.add(t)}});
    for(const t of textures){t.source?.data?.close?.();t.dispose()}for(const m of materials)m.dispose();for(const g of geos)g.dispose();for(const s of skels)s.dispose();
  }};
}
