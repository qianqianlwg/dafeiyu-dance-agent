import {Quaternion,Vector3} from 'three';

const hairName=/hair|bangs?|劉海|刘海|[髪髮发辫辮]|アホ毛/i;
const endMarker=/錘|锤|先端|(?:^|[_ -])(?:tip|end)(?:$|[_ -])/i;
const decoration=/hairpin|hair.?band|髪飾|髮飾|发饰|髮結|发结/i;
const smooth=(lo,hi,v)=>{const n=Math.max(0,Math.min(1,(v-lo)/(hi-lo)));return n*n*(3-2*n)};

// Apply only to identified flexible chains. Anchor joints, hard accessories,
// and meshes without weighted, dynamic PMX bones retain their original poses.
export function mmdSecondaryProfiles(id){
 if(id==='genshin-zibai')return [
  {joint:15,mode:'hair',longHair:true},
  {joint:9,mode:'ribbon',pattern:/^D_\d+_1$/},
  {joint:18,mode:'sleeve',pattern:/^左x_\d+$/,side:1},
  {joint:19,mode:'sleeve',pattern:/^右x_\d+$/,side:-1},
 ];
 // Ellen's long attachment is her shark tail. The two costumes use different names.
 if(id==='zzz-ellen')return [{joint:15},{joint:6,mode:'tail',pattern:/^W_\d+_1$/}];
 if(id==='zzz-ellen-alt')return [{joint:15},{joint:6,mode:'tail',pattern:/^尾_\d+_1$/}];
 return [{joint:15}];
}

// Stateless in score time: repeatable after seeking, looping, changing views or exporting.
export function bindMmdSecondary(mesh,anchor,protectedBones,{mode='hair',pattern,side=0,longHair=false}={}){
 const tail=mode==='tail',ribbon=mode==='ribbon',cloth=mode==='sleeve'||ribbon;
 const bodies=mesh.geometry.userData.MMD?.rigidBodies||[],bones=mesh.skeleton.bones;
 const eligible=b=>b&&(pattern?pattern.test(b.name):hairName.test(b.name)&&!decoration.test(b.name));
 const drivers=new Set(bodies.filter(b=>b.type>0).map(b=>bones[b.boneIndex]).filter(b=>{
  if(!eligible(b)||endMarker.test(b.name)||protectedBones.has(b))return false;
  for(let p=b.parent;p?.isBone;p=p.parent){if(p===anchor)return true;if(protectedBones.has(p))break}
  return false;
 }));
 if(!drivers.size)return null;
 const roots=[...drivers].filter(b=>{for(let p=b.parent;p!==anchor;p=p.parent)if(drivers.has(p))return false;return true});
 const {skinIndex,skinWeight}=mesh.geometry.attributes,weighted=new Uint8Array(bones.length);
 for(let i=0;i<skinIndex.count;i++)for(let j=0;j<4;j++)if(skinWeight.getComponent(i,j)>.025)weighted[skinIndex.getComponent(i,j)]=1;
 const weightedBones=new Set(bones.filter((_,i)=>weighted[i]));
 const restAnchor=anchor.getWorldQuaternion(new Quaternion()),restAnchorInv=restAnchor.clone().invert();
 const strands=[];
 for(const root of roots){
  const origin=root.getWorldPosition(new Vector3());
  let target=null,span=0,guide=null,guideSpan=0;
  function findTip(b){
   if(b!==root&&(!b.isBone||!eligible(b)||protectedBones.has(b)))return;
   const length=origin.distanceTo(b.getWorldPosition(new Vector3()));
   if(weightedBones.has(b)&&!endMarker.test(b.name)&&length>span){span=length;target=b}
   if(length>guideSpan){guideSpan=length;guide=b}
   for(const child of b.children)findTip(child);
  }
  findTip(root);
  // Short locks can put all skin weights on the root, with only a physical tip.
  if(!target&&weightedBones.has(root)){target=guide;span=guideSpan}
  if(!target||span<.019)continue;
  const neutral=target.getWorldPosition(new Vector3()).sub(origin).normalize();
  if(mode==='hair'&&neutral.y>-.14)continue; // preserve deliberate tufts and standing ornaments
  const chain=[];
  for(let b=target;b!==root;b=b.parent)if(drivers.has(b))chain.unshift(b);
  const controls=[{bone:root,depth:0}];
  if(cloth){
   for(const bone of chain)if(bone!==target)controls.push({bone,depth:Math.min(1,origin.distanceTo(bone.getWorldPosition(new Vector3()))/span)});
  }else if(span>.16)for(const depth of [.31,.62]){
   const bone=chain.find(b=>origin.distanceTo(b.getWorldPosition(new Vector3()))>=span*depth);
   if(bone&&controls.every(c=>c.bone!==bone)&&bone!==target)controls.push({bone,depth});
  }
  const length=smooth(.055,.52,span),hang=smooth(.14,.6,-neutral.y);
  strands.push({neutral,axis:neutral.clone().applyQuaternion(restAnchorInv),length,hang,controls:controls.map(({bone,depth})=>{
   const frame=bone.parent.getWorldQuaternion(new Quaternion()).premultiply(restAnchorInv);
   return {bone,depth,rest:bone.quaternion.clone(),frame,frameInv:frame.clone().invert()};
  })});
 }
 if(!strands.length)return null;
 const pose=new Quaternion(),heading=new Quaternion(),bodyHeading=new Quaternion(),anchorInv=new Quaternion(),tilt=new Quaternion();
 const fall=new Quaternion(),lag=new Quaternion(),newLag=new Quaternion(),world=new Quaternion(),local=new Quaternion(),previous=new Quaternion(),increment=new Quaternion();
 const around=new Quaternion(),rigid=new Vector3(),down=new Vector3(),trail=new Vector3(),outside=new Vector3();
 const yaw=(q,out)=>{const n=Math.hypot(q.y,q.w);return n>.0001?out.set(0,q.y/n,0,q.w/n):out.identity()};
 return (anchorQ,laggedQ,bodyQ=anchorQ)=>{
  pose.multiplyQuaternions(anchorQ,restAnchorInv);anchorInv.copy(anchorQ).invert();
  // Y-axis twist keeps the original shape and forward/back direction while
  // removing anchor pitch and roll. It does not turn every strand straight down.
  yaw(pose,heading);
  tilt.copy(pose).invert().premultiply(heading);
  const tipped=longHair?smooth(.002,.12,1-Math.abs(heading.dot(pose))):0;
  if(cloth){yaw(bodyQ,bodyHeading);outside.set(side,0,side?0:-1).applyQuaternion(bodyHeading);}
  for(const {neutral,axis,length,hang,controls} of strands){
   rigid.copy(axis).applyQuaternion(anchorQ);
   if(cloth){
    // Cloth hangs in scene gravity, not anchor coordinates. Bias it away
    // from the torso and toward the back rather than folding into the body.
    down.set(.23*side,-1,ribbon?-.34:-.22).normalize().applyQuaternion(bodyHeading);
   }else{
    down.copy(neutral);if(tail||tipped){down.y-=tail ? .44 : .34*length*tipped;down.normalize()}
    down.applyQuaternion(heading);
   }
   trail.copy(axis).applyQuaternion(laggedQ);
   const lift=smooth(-.40,.42,rigid.y),need=smooth(-.88,.33,rigid.y);
   const hairGravity=(.11+length*(.56*need+.24*lift))*(.45+.55*hang);
   let gravity=hairGravity;
   if(cloth)gravity=.85+.12*lift;
   else if(tail)gravity=.34+.59*lift;
   else if(longHair)gravity=Math.max(gravity,length*(.24+.52*tipped+.12*lift));
   const oppose=1-smooth(-.999,-.94,rigid.dot(down));
   fall.setFromUnitVectors(rigid,down);
   if(oppose>0){
    if(cloth)around.setFromUnitVectors(outside,down).multiply(world.setFromUnitVectors(rigid,outside));
    else around.copy(tilt);
    fall.slerp(around,oppose);
   }
   lag.identity().slerp(newLag.setFromUnitVectors(rigid,trail),cloth ? .14 : .13+.09*length);
   previous.identity();
   for(const {bone,depth,rest,frame,frameInv} of controls){
    const flex=controls.length===1?1:(cloth ? .57+.67*depth+.20*lift : tail ? .42+.96*depth+.30*lift : .71+.46*depth+.18*lift);
    world.identity().slerp(fall,Math.min(.97,gravity*flex)).premultiply(lag);
    // Increment relative to the previous control, not another absolute bend.
    local.copy(world).multiply(anchorQ).premultiply(anchorInv);
    increment.copy(previous).invert().multiply(local);
    bone.quaternion.copy(frameInv).multiply(increment).multiply(frame).multiply(rest);
    previous.copy(local);
   }
  }
 };
}
