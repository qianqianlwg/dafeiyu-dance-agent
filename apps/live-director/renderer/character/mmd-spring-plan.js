import {Vector3} from 'three';

const hair=/hair|bangs?|suifa|劉海|刘海|髪|髮|发|辫|辮|アホ毛|呆毛/i;
const hard=/hair.?pin|hair.?band|hair.?string|髪飾|髮飾|发饰|髮結|发结|发带|发髻|帽|胸|Breast/i;
const tip=/[錘锤]|先端|(?:^|[_ -])(?:tip|end)(?:$|[_ -])/i;
const namedCloth=/^(?:[左右])?(?:(?:手袖|袖|飄帶|飘带|披风|披風|前摆|后摆|後擺|衣摆|小擺)[_\d]|外套[-_\d袖])/i;
const variants={
 'genshin-furina':{hair:/^(?:[左右]CF_|DM_|F_)/,cloth:/^HB\d/,ribbon:/^(?:[左右])?SZY/},
 'genshin-furina-ousia':{hair:/^(?:[左右]CF_|DM_)/,cloth:/^HB\d/,ribbon:/^(?:[左右])?SZY/},
 'genshin-arlecchino':{hair:/^(?:(?:[左右])?CF\d|HF_|QF_)/,sleeve:/^[左右](?:X_|XK\d|XS\d)/},
 'genshin-neuvillette':{hair:/^(?:[左右](?:F_|HF\d)|HF_|CF_)/,sleeve:/^[左右]PJ(?:_|\d)/},
 'genshin-venti':{hair:/^(?:zb|yb)_/i,cape:/^pf_/i,sleeve:/^(?:js_|yjs_)/i},
 'genshin-xiao':{ribbon:/^(?:左)?带\d?_/},
 'genshin-valeri':{cape:/^(?:[左右]pj_|pf_|pfd\d)/i},
 'genshin-mitia':{cape:/^(?:[前後后]pf_|pj_)/i},
 'genshin-wanderer':{hair:/^QF\d/,ribbon:/^(?:[左右]MD_|[左右]YS_|HD_|YD_|JD_)/,sleeve:/^[左右]X_/},
 'zzz-miyabi':{hair:/^(?:[左右]F_|B_)/,sleeve:/^Furisode_/,cape:/^MaJia\d/i},
 'zzz-ellen':{tail:/^W_/,ribbon:/^D_/},
 'zzz-ellen-alt':{tail:/^尾_/},
 'zzz-astra':{ribbon:/^Skn_[LR]_Tape_/},
 'zzz-evelyn':{ribbon:/^发带|^发穗/},
 'zzz-caesar':{cape:/^Ctr_[RML]_Cappa_/i,sleeve:/^XiuZi_/i},
 'zzz-burnice':{cape:/^WT_/},
 'zzz-nicole':{ribbon:/^(?:Bn_Ribbon|BO_RIBBON)/i},
 'zzz-harumasa':{ribbon:/^Ctr_Ribbon_/},
 'aha-mmd':{ribbon:/^裙帶\d/},
 'aha-skin-mmd':{ribbon:/^袖帶/},
};
const tuning={
 hair:[1.25,6,.46,.11],sleeve:[3.9,6,.48,.17],ribbon:[2.6,5.2,.45,.13],
 cape:[3.5,6.2,.49,.17],tail:[2.3,7.5,.42,.20],cloth:[3.4,6.4,.49,.15],
};

// Rigid-body flags alone also match eyes, hard ornaments, and deform joints.
// Require a known flexible family and actual skin influence for every driven branch.
export function planMmdSpring(mesh,score,id){
 const {bones}=mesh.skeleton;
 const lookup=new Map(bones.map((b,i)=>[b,i]));
 const isZ=id==='genshin-zibai',config=variants[id]||{};
 const kind=b=>{
  const n=b.name;
  if(isZ)return /hair/i.test(n)?'hair':/^[左右]x_\d+$/.test(n)?'sleeve':/^D_\d+_1$/.test(n)?'ribbon':null;
  for(const k of ['tail','ribbon','cape','sleeve','hair','cloth'])if(config[k]?.test(n))return k;
  if(hard.test(n))return null;
  if(hair.test(n))return 'hair';
  if(/(?:_Sleeve_|Furisode|^[左右]?(?:手袖|袖)[_\d])/i.test(n))return 'sleeve';
  if(namedCloth.test(n))return 'cloth';
  return null;
 };
 const protectedBones=new Set();
 for(const joint of score)for(let n=joint;n?.isBone;n=n.parent)protectedBones.add(n);
 const {skinIndex,skinWeight}=mesh.geometry.attributes,weighted=new Set();
 if(!isZ)for(let i=0;i<skinIndex.count;i++)for(let j=0;j<4;j++)if(skinWeight.getComponent(i,j)>.01)weighted.add(bones[skinIndex.getComponent(i,j)]);
 const visibleBranch=b=>weighted.has(b)||b.children.some(c=>c.isBone&&kind(c)&&visibleBranch(c));
 const isTip=b=>isZ?/[錘锤]/.test(b.name):tip.test(b.name);
 function reach(b){let max=0;for(const c of b.children)if(c.isBone&&kind(c))max=Math.max(max,c.position.length()+reach(c));return max}
 const rigid=mesh.geometry.userData.MMD?.rigidBodies??[];
 const colliders=rigid.filter(r=>r.type===0&&bones[r.boneIndex]&&(r.shapeType===0||r.shapeType===2)&&r.width>0);
 const joints=[];
 const movers=new Set(rigid.filter(r=>r.type>0&&bones[r.boneIndex]).map(r=>r.boneIndex));
 const root=new Vector3(),offset=new Vector3(),end=new Vector3();
 for(const index of movers){
  const b=bones[index],mode=kind(b);
  if(!mode||protectedBones.has(b)||isTip(b)||(!isZ&&!visibleBranch(b)))continue;
  const children=b.children.filter(c=>c.isBone&&kind(c)===mode&&(!isZ||!isTip(c))&&c.position.lengthSq()>1e-8);
  const child=children.sort((a,b)=>reach(b)+b.position.length()-reach(a)-a.position.length())[0];
  if(!child)continue;
  const nearHead=mode==='hair'&&b.parent===score[15],nearRibbon=mode==='ribbon'&&/D_[012]_/.test(b.name);
  const sleeve=mode==='sleeve',left=b.name[0]==='左';
  // Check distances in unscaled PMX units; discard proxies whose surface would
  // trap a root that already starts inside it. The approved Zibai rig is unchanged.
  if(!isZ){mesh.worldToLocal(b.getWorldPosition(root));mesh.worldToLocal(child.getWorldPosition(end));}
  const hits=[];
  colliders.forEach((rb,i)=>{
   const parent=bones[rb.boneIndex];
   if(isZ){
    if((nearHead&&parent===score[15])||(nearRibbon&&parent===score[9]))return;
    if(sleeve&&[score[left?18:19],score[left?20:21]].includes(parent)&&/_([1-3])$/.test(b.name))return;
   }else{
    if(mode==='hair'&&(parent===score[15]||parent===score[12]))return;
    if(!protectedBones.has(parent)||/(?:指|toe|足先)/i.test(parent.name))return;
    mesh.worldToLocal(parent.localToWorld(offset.fromArray(rb.position)));
    const h=rb.shapeType===2?rb.height/2:0;
    if(rb.width+h+5<root.distanceTo(offset))return;
    // Ignore colliders on the attaching limb when this short joint starts there.
    if(h&&(parent===b.parent||parent===b.parent?.parent))return;
    if(!h&&end.distanceTo(offset)<rb.width*.84)return;
   }
   hits.push(i);
  });
  joints.push({index,child:lookup.get(child),mode,hits,params:isZ?(sleeve?[4.8,5,.44,.2]:[3.5,4,.44,.2]):tuning[mode]});
 }
 return {joints,colliders};
}
