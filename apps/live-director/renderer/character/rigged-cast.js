import * as T from 'three';

const mixamo=['Hips','LeftUpLeg','RightUpLeg','Spine','LeftLeg','RightLeg','Spine1','LeftFoot','RightFoot','Spine2','LeftToeBase','RightToeBase','Neck','LeftShoulder','RightShoulder','Head','LeftArm','RightArm','LeftForeArm','RightForeArm','LeftHand','RightHand'];
const sotai=['Hips','Upper_leg.L','Upper_leg.R','Spine','Lower_leg.L','Lower_leg.R','Chest','Foot.L','Foot.R',null,'Toe.L','Toe.R','Neck','Shoulder.L','Shoulder.R','Head','Upper_arm.L','Upper_arm.R','Lower_arm.L','Lower_arm.R','Hand.L','Hand.R'];
export const ensembleCast=new Set(['claude-v3','gpt-v2','gemini-v2','glm-v1','grok-v1','qwen-v1','kimi-v1','minimax-v2','doubao-v2']);
export const regularCast=new Set(['dsv7','ts-sotai',...ensembleCast]);
const vec=()=>new T.Vector3(),quat=()=>new T.Quaternion();

export function standardRig(gl,id){
  const body=gl.scene,nodes=new Map();
  body.traverse(o=>{const i=gl.parser.associations.get(o)?.nodes;if(i!==undefined)nodes.set(gl.parser.json.nodes[i].name,o)});
  const keys=id==='ts-sotai'?sotai:mixamo.map(n=>'mixamorig:'+n);
  const joints=keys.map(n=>n?nodes.get(n):null);
  if(keys.some((n,i)=>n&&!joints[i]))throw Error('角色缺少舞谱关节：'+keys.filter((n,i)=>n&&!joints[i]).join('、'));
  body.updateMatrixWorld(true);
  // V7 was built facing sideways; infer its anatomical left from the shoulders.
  const left=joints[13].getWorldPosition(vec()).sub(joints[14].getWorldPosition(vec()));
  body.rotateY(Math.atan2(left.z,left.x));body.updateMatrixWorld(true);
  const hip=joints[0].getWorldPosition(vec()),feet=[7,8,10,11].map(i=>joints[i].getWorldPosition(vec()).y);
  const naturalHeight=hip.y-Math.min(...feet);
  if(!(naturalHeight>.001))throw Error('角色站姿尺寸无效');
  body.scale.multiplyScalar(.49/naturalHeight);body.updateMatrixWorld(true);
  body.position.y+=.51-joints[0].getWorldPosition(vec()).y;body.updateMatrixWorld(true);
  // TS has one chest joint. A weightless upper-chest pivot preserves the motion
  // of the source's second chest joint for the neck and shoulders.
  if(!joints[9]){
    const pivot=new T.Bone();pivot.name='StageUpperChest';joints[6].add(pivot);
    pivot.position.copy(joints[6].worldToLocal(joints[12].getWorldPosition(vec()))).multiplyScalar(.45);
    pivot.updateWorldMatrix(true,false);
    for(const i of [12,13,14])pivot.attach(joints[i]);
    joints[9]=pivot;
  }
  body.updateMatrixWorld(true);
  let follow=null;
  if(id==='dsv7'){
    // Follow the nearer thigh with each skirt panel. Express the delta in
    // its parent's space; this is a pose function and is safe to seek/rewind.
    const skirt=[];
    for(const [name,b] of nodes)if(/^Skirt_\d+_01$/.test(name)){
      const tip=b.children.find(o=>o.isBone)||b,x=tip.getWorldPosition(vec()).x-joints[0].getWorldPosition(vec()).x;
      skirt.push({b,q:b.quaternion.clone(),p:b.parent.getWorldQuaternion(quat()),i:x>0?1:2});
    }
    const rest=joints.map(j=>j.getWorldQuaternion(quat())),d=quat(),p=quat(),blend=quat(),other=quat();
    follow=(world)=>{
      for(const s of skirt){
        // Relative to the spine, to avoid turning the skirt a second time with the hips.
        const spineDelta=p.copy(world[3]).multiply(other.copy(rest[3]).invert());
        d.copy(spineDelta).invert().multiply(world[s.i]).multiply(other.copy(rest[s.i]).invert());
        d.premultiply(other.copy(s.p).invert()).multiply(s.p);
        s.b.quaternion.copy(blend.identity().slerp(d,.40)).multiply(s.q);
      }
    };
  }
  if(ensembleCast.has(id)){
    const panels=Array.from({length:8},(_,i)=>({bone:nodes.get('DanceSkirt'+String(i).padStart(2,'0')),x:Math.cos(i*Math.PI/4),z:Math.sin(i*Math.PI/4)}));
    if(panels.some(p=>!p.bone))throw Error('缺少裙摆绑定');
    const invRest=joints.map(b=>b.getWorldQuaternion(quat()).invert()),pRest=joints[0].getWorldQuaternion(quat());
    const invP=quat(),a=quat(),b=quat(),rot=quat(),idle=quat();
    const cuffs=['StageSleeveL','StageSleeveR'].map(n=>nodes.get(n)),armRest=[18,19].map(i=>joints[i].getWorldQuaternion(quat()));
    const tail=Array.from({length:5},(_,i)=>nodes.get('StageTail'+i)).filter(Boolean);
    const bend=[18,19,4,5].map((i,k)=>({joint:joints[i],helper:nodes.get('StageBend'+k)})).filter(p=>p.helper);
    const past=quat(),next=quat(),local=quat(),basis=quat(),pelvisInv=quat(),delta=quat();
    const ld=vec(),rd=vec(),longGown=['claude-v3','gpt-v2','glm-v1','grok-v1','qwen-v1','kimi-v1'].includes(id);
    follow=(world,motion,t)=>{
      invP.copy(world[0]).invert();
      a.copy(invP).multiply(world[1]).multiply(invRest[1]).multiply(pRest).normalize();
      b.copy(invP).multiply(world[2]).multiply(invRest[2]).multiply(pRest).normalize();
      ld.set(0,-1,0).applyQuaternion(a);rd.set(0,-1,0).applyQuaternion(b);
      for(const p of panels){
        const push=(ld.x-rd.x)*p.x+(ld.z-rd.z)*p.z;
        // Front and rear panels should part for opposing legs in a split jump:
        // simply averaging both thighs keeps the skirt still as knees go through it.
        const mix=T.MathUtils.clamp(.5+.34*p.x+.72*push,0,1);
        const lift=longGown?.68+.17*Math.min(1,Math.abs(push)):.61;
        p.bone.quaternion.copy(idle).slerp(rot.copy(b).slerp(a,mix),lift);
      }
      cuffs.forEach((c,s)=>{if(c)c.quaternion.copy(idle).slerp(rot.copy(world[18+s]).invert().multiply(world[9]).multiply(invRest[9]).multiply(armRest[s]),.78)});
      for(const {joint,helper} of bend)helper.quaternion.copy(idle).slerp(joint.quaternion,.5);
      if(tail.length){
        // Read the pelvis at short offsets in the same score. A seek or rewind
        // gives exactly the same tail pose as playing through this frame.
        const sample=(time,out)=>{const f=Math.max(0,Math.min(motion.n-1,time*(motion.fps||30))),i=Math.floor(f);
          return out.fromArray(motion.q,i*88).normalize().slerp(next.fromArray(motion.q,Math.min(i+1,motion.n-1)*88).normalize(),f-i)};
        pelvisInv.copy(world[0]).invert();basis.copy(sample(t,past)).invert().multiply(world[0]);
        tail.forEach((bone,i)=>{
          delta.copy(pelvisInv).multiply(sample(t-.055*(i+1),past)).multiply(basis).normalize();
          // Bound the accumulated turn; the tip may trail, but not pass through its root.
          bone.quaternion.copy(local.identity().slerp(delta,Math.min(.23,.14/Math.max(.001,idle.angleTo(delta)))));
        });
      }
    };
  }
  return {body,joints,follow};
}
