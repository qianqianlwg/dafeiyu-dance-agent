import * as T from 'three';
import { MMDLoader } from 'three-stdlib';
import spec from './avatar-audit/fish-rig.json';
import {mmdPose} from './mmd-pose.js';
import {planMmdSpring} from './mmd-spring-plan.js';
import {makeSpringTrack,applySpringFrame} from './mmd-spring-track.js';
import {bindMmdSecondary,mmdSecondaryProfiles} from './mmd-secondary.js';

export const modelPaths={
 'genshin-mitia':'genshin-mitia/米提亚.pmx',
 'genshin-furina':'genshin-furina/【芙宁娜】/【芙宁娜】.pmx',
 'genshin-furina-ousia':'genshin-furina/【芙宁娜】/【芙宁娜_荒】.pmx',
 'genshin-linnea':'genshin-linnea/莉奈娅.pmx',
 'genshin-valeri':'genshin-valeri/瓦列里.pmx',
 'genshin-zibai':'genshin-zibai/兹白.pmx',
 'aha-mmd':'aha-mmd/星穹铁道-阿哈2.pmx',
 'aha-skin-mmd':'aha-skin-mmd/星穹铁道-阿哈2.pmx',
 'genshin-hutao':'genshin-hutao/胡桃.pmx',
 'genshin-raiden':'genshin-raiden/雷电将军.pmx',
 'genshin-zhongli':'genshin-zhongli/钟离.pmx',
 'genshin-ganyu':'genshin-ganyu/甘雨.pmx',
 'genshin-xiao':'genshin-xiao/魈.pmx',
 'genshin-keqing':'genshin-keqing/刻晴.pmx',
 'genshin-venti':'genshin-venti/温迪.pmx',
 'genshin-kazuha':'genshin-kazuha/万叶.pmx',
 'genshin-neuvillette':'genshin-neuvillette/那维莱特.pmx',
 'genshin-arlecchino':'genshin-arlecchino/仆人.pmx',
 'genshin-wanderer':'genshin-wanderer/流浪者.pmx',
 'zzz-miyabi':'zzz-miyabi/星见雅.pmx',
 'zzz-ellen':'zzz-ellen/艾莲.pmx',
 'zzz-ellen-alt':'zzz-ellen-alt/艾莲.pmx',
 'zzz-nicole':'zzz-nicole/妮可.pmx',
 'zzz-astra':'zzz-astra/耀嘉音.pmx',
 'zzz-evelyn':'zzz-evelyn/伊芙琳.pmx',
 'zzz-burnice':'zzz-burnice/柏妮思.pmx',
 'zzz-caesar':'zzz-caesar/凯撒.pmx',
 'zzz-harumasa':'zzz-harumasa/浅羽悠真.pmx',
};
const assetRoot='/dance/game-models/';
const vec=()=>new T.Vector3(),quat=()=>new T.Quaternion();
const secondaryDelays=[[.055,.56],[.125,.34],[.225,.17]];
function sourceChain(joint){const chain=[];for(let i=joint;i>=0;i=spec.parent[i])chain.unshift(i);return chain}
const secondaryChains=new Map([6,9,15,18,19].map(joint=>[joint,sourceChain(joint)]));
// PMX albedo is sRGB; the loader leaves it untagged. Tint the PMX ambient
// contribution by albedo instead of adding a flat gray to every texel.
function restoreMaterialColor(materials){
 const seen=new Set();
 for(const material of materials){
  const map=material.map;
  if(!map)continue;
  if(!seen.has(map)){
   seen.add(map);map.colorSpace=T.SRGBColorSpace;map.needsUpdate=true;
  }
  material.emissiveMap=map;
 }
}

function disposeScene(scene){
 const textures=new Set(),materials=new Set(),geometries=new Set(),skeletons=new Set();
 scene.traverse(o=>{
  if(o.skeleton)skeletons.add(o.skeleton);if(o.geometry)geometries.add(o.geometry);
  for(const m of [].concat(o.material||[])){
   materials.add(m);for(const v of Object.values(m))if(v?.isTexture)textures.add(v);
  }
 });
 for(const t of textures)t.dispose();for(const m of materials)m.dispose();
 for(const g of geometries)g.dispose();for(const s of skeletons)s.dispose();
}

export async function loadMmd(id){
 if(!Object.hasOwn(modelPaths,id))throw Error('未知的本机角色：'+id);
 const path=modelPaths[id],slash=path.lastIndexOf('/'),base=assetRoot+path.slice(0,slash+1);
 const manager=new T.LoadingManager(),failed=[];
 const texturesReady=new Promise(ok=>{manager.onLoad=ok});
 manager.onError=url=>failed.push(url);
 manager.setURLModifier(url=>url.startsWith(assetRoot)?url.replaceAll('\\','/').split('/').map(encodeURIComponent).join('/'):url);
 const loader=new MMDLoader(manager).setPath(base);
 let mesh,spring;
 try{
  mesh=await loader.loadAsync(path.slice(slash+1));
  await texturesReady;
  if(failed.length)throw Error('角色贴图读取失败：'+failed.map(decodeURI).join('、'));
  restoreMaterialColor(mesh.material);
  mesh.frustumCulled=false;
  const pose=mmdPose(mesh,id),{bones,boneMap,joints,rotations,basis,baseGroup,rigRoot}=pose;
  const q=quat(),v=vec();
  const hip=joints[0].getWorldPosition(vec()),head=joints[15].getWorldPosition(vec());
  const stageHeight=head.y, motionUnit=1;
  const springPlan=planMmdSpring(mesh,joints,id);
  const snapshot=springPlan?.joints.length?pose.snapshot():null;
  spring=snapshot?makeSpringTrack(id,springPlan,()=>snapshot):null;
  const protectedBones=new Set(joints),secondary=[];
  for(const profile of (spring?[]:mmdSecondaryProfiles(id))){
   const {joint,mode}=profile,apply=bindMmdSecondary(mesh,joints[joint],protectedBones,profile);
   if(apply)secondary.push({joint,chain:secondaryChains.get(joint),apply,cloth:mode==='sleeve'||mode==='ribbon'});
  }
  const pastPose=quat(),anchorPose=quat(),laggedPose=quat(),sample=quat(),next=quat(),bodyPose=quat();
  let secondaryTake,secondaryTime;
  function applySecondary(take,t){
   if(!secondary.length||(secondaryTake===take&&secondaryTime===t))return;
   secondaryTake=take;secondaryTime=t;
   const {h}=take;
   for(const {joint,chain,apply,cloth} of secondary){
    anchorPose.multiplyQuaternions(rotations[joint],basis[joint]).normalize();
    laggedPose.copy(anchorPose);
    // Low-pass the recent anchor poses in score time, independent of render FPS.
    for(const [delay,weight] of secondaryDelays){
     const frame=Math.min(h.n-1,Math.max(0,(t-delay)*(h.fps||30))),i=Math.floor(frame),j=Math.min(h.n-1,i+1),u=frame-i;
     pastPose.identity();
     for(const n of chain){
      sample.fromArray(h.q,4*(22*i+n)).normalize().slerp(next.fromArray(h.q,4*(22*j+n)).normalize(),u);
      pastPose.multiply(sample);
     }
     laggedPose.slerp(pastPose.multiply(basis[joint]).normalize(),weight);
    }
    apply(anchorPose,laggedPose,cloth?bodyPose.multiplyQuaternions(rotations[9],basis[9]).normalize():undefined);
   }
  }
  const springBones=springPlan?.joints.map(j=>bones[j.index]);
  function poseAt(take,t){
   const track=spring?.get(take);
   if(spring&&!track)return false;
   const {clearance}=pose.body(take.h,t,()=>{if(!track)applySecondary(take,t)});
   if(track){applySpringFrame(track,springBones,t,v,q);baseGroup.updateMatrixWorld(true);}
   return {x:baseGroup.position.x+hip.x,z:baseGroup.position.z+hip.z,clearance};
  }
  return {root:baseGroup,stageHeight,motionUnit,clearanceUnit:pose.hipRatio,poseAt,
   canRender(take){
    if(!spring||spring.get(take))return true;
    if(spring.status().state==='failed')throw Error('角色物理计算失败');
    return false;
   },
   dispose(){spring?.dispose();disposeScene(baseGroup);}
  };
 }catch(error){spring?.dispose();if(mesh)disposeScene(mesh);throw error;}
}
