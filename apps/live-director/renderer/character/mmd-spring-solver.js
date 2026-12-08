import {Vector3} from 'three';
import {VRMSpringBoneJoint,VRMSpringBoneManager,VRMSpringBoneCollider,VRMSpringBoneColliderShapeCapsule,VRMSpringBoneColliderShapeSphere} from '@pixiv/three-vrm-springbone';
import {restoreMmdPose} from './mmd-pose.js';

const fps=60,dt=1/fps;
export function createSpringBake(id,snapshot,plan,h,{stopAt=Infinity}={}){
 const pose=restoreMmdPose(snapshot,id),{bones,baseGroup}=pose;
 const manager=new VRMSpringBoneManager();
 const colliders=plan.colliders.map(rb=>{
  const shape=rb.shapeType===2?new VRMSpringBoneColliderShapeCapsule({radius:rb.width,offset:new Vector3(0,-rb.height/2,0),tail:new Vector3(0,rb.height/2,0)}):new VRMSpringBoneColliderShapeSphere({radius:rb.width});
  const collider=new VRMSpringBoneCollider(shape);collider.position.fromArray(rb.position);collider.rotation.set(...rb.rotation);bones[rb.boneIndex].add(collider);return collider;
 });
 const driven=plan.joints.map(({index,child,hits,params:[gravityPower,stiffness,dragForce,hitRadius]})=>{
  const b=bones[index];manager.addJoint(new VRMSpringBoneJoint(b,bones[child],{gravityPower,stiffness,dragForce,hitRadius,gravityDir:new Vector3(0,-1,0)},[{colliders:hits.map(i=>colliders[i])}]));return b;
 });
 if(!Number.isSafeInteger(h.n)||h.n<1||!Number.isFinite(h.fps)||h.fps<=0||h.q.length!==h.n*88||h.p.length!==h.n*3)throw Error('Invalid SpringBone score');
 const frameCount=1+Math.floor((h.n-1)*fps/h.fps+1e-8),size=frameCount*driven.length*7;
 if(size>32*1024*1024)throw Error('SpringBone track exceeds the memory limit');
 const data=new Float32Array(size);
 baseGroup.updateMatrixWorld(true);manager.setInitState();pose.body(h,0);manager.reset();
 for(let i=0;i<90;i++)manager.update(dt);
 let f=0,offset=0;
 return {
  driven,pose,
  step(count){
   for(let n=0;n<count&&f<frameCount;n++,f++){
    pose.body(h,Math.min(stopAt,f/fps));manager.update(dt);
    for(const b of driven){
     b.position.toArray(data,offset);b.quaternion.toArray(data,offset+3);
     for(let k=offset;k<offset+7;k++)if(!Number.isFinite(data[k]))throw Error('Non-finite SpringBone transform: '+b.name);
     offset+=7;
    }
   }
   return f===frameCount?{fps,frameCount,data}:null;
  },
 };
}
