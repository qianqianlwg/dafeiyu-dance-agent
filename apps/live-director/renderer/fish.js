import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import spec from './fish-rig.json';

const assets=new Map(), vec=()=>new T.Vector3(), quat=()=>new T.Quaternion();
const sourceRestInv=spec.canonicalInv.map(v=>quat().fromArray(v)),offsets=spec.offsets.map(v=>vec().fromArray(v));
function getBytes(id){
  if(!assets.has(id))assets.set(id,fetch('/avatars/'+id+'.vrm').then(r=>{
    if(!r.ok)throw Error('无法读取带表情的本机 VRM');return r.arrayBuffer();
  }).catch(e=>{assets.delete(id);throw e}));
  return assets.get(id);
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
export async function blueFish(host,id,{transparent=false}={}){
  const loader=new GLTFLoader();
  loader.register(p=>new VRMLoaderPlugin(p,{autoUpdateHumanBones:false}));
  const gl=await loader.parseAsync(await getBytes(id),''),vrm=gl.userData.vrm;
  if(!vrm)throw Error('未找到 VRM 骨架');
  VRMUtils.rotateVRM0(vrm);
  const body=vrm.scene,scene=new T.Scene(),base=new T.Group();base.add(body);scene.add(base);body.updateWorldMatrix(true,true);
  const bounds=new T.Box3().setFromObject(body,true),height=bounds.getSize(vec()).y;
  const hasLip=Boolean(vrm.expressionManager?.getExpression('aa')); host.dataset.lip=hasLip?'aa':'missing';
  const joints=spec.joints.map(n=>body.getObjectByName(n));if(joints.some(j=>!j))throw Error('缺少舞谱所需关节');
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
  const ren=new T.WebGLRenderer({alpha:transparent,antialias:true,powerPreference:'high-performance'});ren.setPixelRatio(Math.min(1.5,window.devicePixelRatio));ren.outputColorSpace=T.SRGBColorSpace;host.append(ren.domElement);
  if(!transparent){scene.background=new T.Color(0x12262c);scene.fog=new T.Fog(0x12262c,3.5,9);}
  scene.add(new T.HemisphereLight(0xfff8f2,0xe1e9f0,1));const lamp=new T.DirectionalLight(0xfffaf5,1.6);lamp.position.set(-2,3,4);scene.add(lamp);
  const floor=new T.Mesh(new T.PlaneGeometry(40,40),new T.MeshBasicMaterial({color:0x19373d}));floor.rotation.x=-Math.PI/2;floor.visible=!transparent;scene.add(floor);
  const grid=new T.GridHelper(30,100,0x306165,0x306165);grid.material.transparent=true;grid.material.opacity=.32;grid.position.y=.0001;grid.visible=!transparent;scene.add(grid);
  const disk=document.createElement('canvas');disk.width=disk.height=64;const ctx=disk.getContext('2d'),grad=ctx.createRadialGradient(32,32,1,32,32,32);
  grad.addColorStop(0,'rgba(55,71,80,.48)');grad.addColorStop(1,'rgba(55,71,80,0)');ctx.fillStyle=grad;ctx.fillRect(0,0,64,64);
  const shadow=new T.Mesh(new T.PlaneGeometry(.53,.31),new T.MeshBasicMaterial({map:new T.CanvasTexture(disk),transparent:true,depthWrite:false}));shadow.rotation.x=-Math.PI/2;scene.add(shadow);
  const camera=new T.OrthographicCamera(-1,1,1,-1,.01,24);let az=0,last=null,lastTake=null;
  const bind=joints.map(j=>j.quaternion.clone());
  const relaxed=bind.map(q=>q.clone());
  for(const [i,c,sign] of [[16,18,1],[17,19,-1]]){
    const p=joints[i].parent.getWorldQuaternion(quat());
    const direction=rest[c].clone().sub(rest[i]).normalize();
    const lower=quat().setFromUnitVectors(direction,vec().set(sign*.22,-1,.08).normalize());
    relaxed[i].copy(p.clone().invert().multiply(lower).multiply(p).multiply(bind[i]));
  }
  let lastIdle=null, width=0, heightPx=0;
  function shoot(x,z,aim,halfMin,divide,dy){
    const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight),aspect=w/h,half=Math.max(halfMin,divide/aspect);
    if(w!==width||h!==heightPx){ren.setSize(w,h,false);width=w;heightPx=h}
    camera.left=-aspect*half;camera.right=aspect*half;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();
    camera.position.set(x+3*Math.sin(az),aim+dy,z+3*Math.cos(az));camera.lookAt(x,aim,z);ren.render(scene,camera);
  }
  function idle(t,mouth=0){
    joints.forEach((j,i)=>j.quaternion.copy(relaxed[i]));
    joints[3].quaternion.multiply(quat().setFromAxisAngle(vec().set(0,0,1),.018*Math.sin(t*1.6)));
    base.position.set(0,-bounds.min.y,0);base.updateMatrixWorld(true);
    const lip=Math.max(0,Math.min(1,mouth));
    vrm.expressionManager?.setValue('aa',lip);
    if(!hasLip)joints[14].quaternion.multiply(quat().setFromAxisAngle(vec().set(1,0,0),lip*.055));
    const phase=t%4.6;vrm.expressionManager?.setValue('blink',phase<.15?Math.sin(phase/.15*Math.PI)*.92:0);
    if(lastIdle===null){vrm.springBoneManager?.reset();vrm.update(0)}else vrm.update(Math.min(.035,Math.max(0,t-lastIdle)));
    lastIdle=t;last=null;lastTake=null;shadow.position.set(0,.001,0);
    host.dataset.mouth=lip.toFixed(3);
    if(transparent)shoot(0,0,height*.48,height*.77,.57,.045);
    else shoot(0,0,rest[14].y-bounds.min.y+.14,height*.29,.29,.045);
  }
  function draw(take,t){
    lastIdle=null;vrm.expressionManager?.setValue('aa',0);vrm.expressionManager?.setValue('blink',0);

    const h=take.h,frame=Math.min(h.n-1,Math.max(0,t*(h.fps||30))),i=Math.floor(frame),j=Math.min(h.n-1,i+1),u=frame-i;
    const root=c=>(h.p[3*i+c]+(h.p[3*j+c]-h.p[3*i+c])*u)/1000;
    for(const n of spec.order){
      const a=4*(22*i+n),b=4*(22*j+n);q.fromArray(h.q,a).normalize().slerp(q2.fromArray(h.q,b).normalize(),u);
      const parent=spec.parent[n];if(parent<0){sp[n].copy(q);pos[n].set(root(0),root(1),root(2))}else{
        sp[n].multiplyQuaternions(sp[parent],q);pos[n].copy(offsets[n]).applyQuaternion(sp[parent]).add(pos[parent])}
      sw[n].multiplyQuaternions(sp[n],basis[n]).normalize();
      const p=parents[n];if(p<0)joints[n].quaternion.multiplyQuaternions(external[n],sw[n]);else joints[n].quaternion.copy(sw[p]).invert().multiply(sw[n]);
    }
    probes.fill(0);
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
    const l=joints[7].getWorldPosition(v),r=joints[8].getWorldPosition(pos[0]);shadow.position.set((l.x+r.x)/2,.001,(l.z+r.z)/2);
    const x=(h.follow[i][0]*(1-u)+h.follow[j][0]*u)*scale,z=(h.follow[i][1]*(1-u)+h.follow[j][1]*u)*scale;
    if(transparent){
      // The audience canvas now extends below the old 64%-high viewport.
      // Preserve the old dance framing as reference, then reduce projected size by 10%.
      const viewportRatio=.81/.64;
      shoot(x,z,.54+.37*clearance,.70*viewportRatio/.90,.48/.90,.23);
    }else shoot(x,z,.54+.37*clearance,.70,.61,.23);
  }
  return {draw,idle,view(angle){az=angle*Math.PI/180},dispose(){
    const textures=new Set(),materials=new Set(),geos=new Set(),skels=new Set();scene.traverse(o=>{
      if(o.skeleton)skels.add(o.skeleton);if(o.geometry)geos.add(o.geometry);for(const m of [].concat(o.material||[])){materials.add(m);for(const t of Object.values(m))if(t?.isTexture)textures.add(t)}});
    for(const t of textures){t.source?.data?.close?.();t.dispose()}for(const m of materials)m.dispose();for(const g of geos)g.dispose();for(const s of skels)s.dispose();
    ren.dispose();ren.forceContextLoss();ren.domElement.remove();
  }};
}

export function unpack(raw){
  if(raw?.format!=='stage-replay/1'||!raw.source)throw Error('舞谱版本不受支持');
  const m=raw.source,buf=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer;
  const h={...m,q:new Int16Array(buf(m.q)),p:new Int32Array(buf(m.root)),follow:[]};
  if(!Number.isInteger(h.n)||h.n<1||h.n>10000||h.q.length!==h.n*88||h.p.length!==h.n*3)throw Error('舞谱尺寸无效');
  for(let i=0;i<h.n;i++){
    let x=0,z=0,sum=0;
    for(let a=-15;a<=15;a++){const j=Math.max(0,Math.min(h.n-1,i+a)),w=Math.exp(-a*a/98);x+=h.p[3*j]*w;z+=h.p[3*j+2]*w;sum+=w}
    h.follow.push([x/sum/1000,z/sum/1000]);
  }
  return {h};
}
window.LiveFish={make:blueFish,unpack};
