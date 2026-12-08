import * as T from 'three';
import spec from './avatar-audit/fish-rig.json';

const vec=()=>new T.Vector3(),quat=()=>new T.Quaternion();
const sourceRestInv=spec.canonicalInv.map(v=>quat().fromArray(v));
const offsets=spec.offsets.map(v=>vec().fromArray(v));
const feet=[7,8,10,11];
const jointNames=[
 ['腰'],
 // Drive the weighted deform bones, not the unweighted MMD IK control chain.
 ['左足D'],['右足D'],['上半身'],['左ひざD'],['右ひざD'],
 ['上半身1','上半身3'],['左足首D'],['右足首D'],['上半身2'],['左足先EX'],['右足先EX'],
 ['首'],['左肩'],['右肩'],['頭'],['左腕'],['右腕'],['左ひじ'],['右ひじ'],['左手首'],['右手首'],
];

// PMX variants with no independently weighted mid-spine or toe segment.
// Keep source pose propagation for those joints; drive only the real target bones.
const unmappedJoints={
 'genshin-raiden':[10,11],
 'genshin-zhongli':[6],
 'genshin-keqing':[6],
 'genshin-venti':[6],
 'genshin-neuvillette':[6],
 'zzz-astra':[6],
 'zzz-harumasa':[6],
};

// Use the extremal skinned sole vertices, not the ankle-bone origin, for floor contact.
function shoeContact(mesh,footBones){
 const {position,skinIndex,skinWeight}=mesh.geometry.attributes,groups=new Map(),v=vec();
 const dirs=[[0,-1,0],[0,-1,1],[0,-1,-1],[1,-1,0],[-1,-1,0]];
 for(let i=0;i<position.count;i++){
  let lead=0;for(let k=1;k<4;k++)if(skinWeight.getComponent(i,k)>skinWeight.getComponent(i,lead))lead=k;
  const bone=mesh.skeleton.bones[skinIndex.getComponent(i,lead)];if(!footBones.has(bone))continue;
  if(!groups.has(bone))groups.set(bone,dirs.map(()=>[-Infinity,0]));
  v.fromBufferAttribute(position,i);
  const group=groups.get(bone);
  for(const [k,[x,y,z]] of dirs.entries()){
   const score=x*v.x+y*v.y+z*v.z;if(score>group[k][0])group[k]=[score,i];
  }
 }
 return [...new Set([...groups.values()].flat().map(([,i])=>i))];
}

export function mmdPose(mesh,id,{raw=false,probeIds}={}){
 const bones=mesh.skeleton.bones;
 const boneMap=new Map();for(const b of bones)if(!boneMap.has(b.name))boneMap.set(b.name,b);
 const unmapped=unmappedJoints[id]||[];
 const joints=jointNames.map((names,i)=>unmapped.includes(i)?null:names.map(n=>boneMap.get(n)).find(Boolean));
 const missing=jointNames.filter((_,i)=>!joints[i]&&!unmapped.includes(i));
 if(missing.length)throw Error('Missing MMD pose bones: '+missing.map(names=>names.join('/')).join(', '));
 const baseGroup=new T.Group(),rigRoot=new T.Group();baseGroup.add(rigRoot);rigRoot.add(mesh);baseGroup.updateMatrixWorld(true);
 const footJoints=feet.map(i=>joints[i]).filter(Boolean);
 const toeY=Math.min(...footJoints.map(b=>b.getWorldPosition(vec()).y));
 const height=joints[15].getWorldPosition(vec()).y-toeY;
 if(!(height>.001))throw Error('Invalid MMD rest height');
 const scale=1.42/height,factor=raw?1:scale,units=factor/scale;
 const rest=joints.map(j=>j?.getWorldPosition(vec())),canonical=joints.map(j=>j?.getWorldQuaternion(quat()));
 const hipRatio=(rest[0].y-toeY)*factor/spec.hipsHeight;
 rigRoot.scale.setScalar(factor);rigRoot.position.y=raw?0:-toeY*factor;baseGroup.updateMatrixWorld(true);
  for(const [j,c] of [[1,4],[2,5],[4,7],[5,8],[16,18],[17,19],[18,20],[19,21]]){
   const direction=rest[c].clone().sub(rest[j]).normalize(),axis=j<16?vec().set(0,-1,0):vec().set(j%2?-1:1,0,0);
   const q=quat().setFromUnitVectors(direction,axis);canonical[j].premultiply(q);if(c>=20)canonical[c].premultiply(q);
  }
  const basis=canonical.map((q,i)=>q&&sourceRestInv[i].clone().multiply(q));
  const rotations=joints.map(quat),positions=joints.map(vec),q=quat(),q2=quat(),v=vec(),parentQ=quat();
 const soles=probeIds??shoeContact(mesh,new Set(footJoints));
 const probes=new Float32Array(1+Math.max(...spec.supports.flatMap(([,idx])=>idx)));
 const frameOut={i:0,j:0,u:0,rx:0,rz:0,clearance:0};
 function body(h,t,afterJoints){
   const frame=Math.min(h.n-1,Math.max(0,t*(h.fps||30))),i=Math.floor(frame),j=Math.min(h.n-1,i+1),u=frame-i;
   const root=c=>(h.p[3*i+c]+(h.p[3*j+c]-h.p[3*i+c])*u)/1000;
   for(const n of spec.order){
    const a=4*(22*i+n),b=4*(22*j+n),parent=spec.parent[n];
    q.fromArray(h.q,a).normalize().slerp(q2.fromArray(h.q,b).normalize(),u);
    if(parent<0){rotations[n].copy(q);positions[n].set(root(0),root(1),root(2))}
    else{rotations[n].multiplyQuaternions(rotations[parent],q);positions[n].copy(offsets[n]).applyQuaternion(rotations[parent]).add(positions[parent])}
    if(!joints[n])continue;
    q.multiplyQuaternions(rotations[n],basis[n]).normalize();
    joints[n].quaternion.copy(joints[n].parent.getWorldQuaternion(parentQ).invert().multiply(q));
   }
   afterJoints?.();
   probes.fill(0);
   for(const [n,idx,points,weights] of spec.supports){
    const {x,y,z,w}=rotations[n],yx=2*(x*y+w*z),yy=1-2*(x*x+z*z),yz=2*(y*z-w*x);
    for(let k=0;k<idx.length;k++){
     const p=points[k];probes[idx[k]]+=(positions[n].y+yx*p[0]+yy*p[1]+yz*p[2])*weights[k];
    }
   }
   const clearance=Math.max(0,Math.min(...probes))*hipRatio;
   const rx=root(0),rz=root(2);baseGroup.position.set(rx*units,0,rz*units);baseGroup.updateMatrixWorld(true);
   let low=Infinity;
   for(const k of soles)low=Math.min(low,mesh.getVertexPosition(k,v).applyMatrix4(mesh.matrixWorld).y);
   if(!Number.isFinite(low))low=Math.min(...footJoints.map(b=>b.getWorldPosition(v).y))-.018*units;
   baseGroup.position.y=clearance-low+.001*units;baseGroup.updateMatrixWorld(true);
   return Object.assign(frameOut,{i,j,u,rx,rz,clearance});
 }
 // Only the sole probe vertices are needed by the worker, never textures or full PMX meshes.
 function snapshot(){
  const index=new Map(bones.map((b,i)=>[b,i]));
  const attrs=mesh.geometry.attributes;
  return {bones:bones.map(b=>[b.name,index.get(b.parent)??-1,b.position.toArray(),b.quaternion.toArray(),b.scale.toArray()]),
   inv:mesh.skeleton.boneInverses.map(m=>m.toArray()),bind:mesh.bindMatrix.toArray(),
   sole:soles.map(i=>['position','skinIndex','skinWeight'].map(k=>Array.from({length:attrs[k].itemSize},(_,j)=>attrs[k].getComponent(i,j))))};
 }
 return {body,snapshot,baseGroup,rigRoot,bones,boneMap,joints,rotations,basis,hipRatio};
}

export function restoreMmdPose(data,id){
 const g=new T.BufferGeometry();
 for(const [i,k,size] of [[0,'position',3],[1,'skinIndex',4],[2,'skinWeight',4]])g.setAttribute(k,new T.Float32BufferAttribute(data.sole.flatMap(v=>v[i]),size));
 const mesh=new T.SkinnedMesh(g,null);
 const bones=data.bones.map(([name,,p,q,s])=>{const b=new T.Bone();b.name=name;b.position.fromArray(p);b.quaternion.fromArray(q);b.scale.fromArray(s);return b});
 data.bones.forEach(([,p],i)=>(bones[p]??mesh).add(bones[i]));
 mesh.bind(new T.Skeleton(bones,data.inv.map(m=>new T.Matrix4().fromArray(m))),new T.Matrix4().fromArray(data.bind));
 return mmdPose(mesh,id,{raw:true,probeIds:data.sole.map((_,i)=>i)});
}
