import * as T from 'three';

// The active role provides only a posed, foot-grounded object and its dimensions.
// Keep a single camera and canvas, calibrated once to the existing 001 audience view.
export function createLiveStage(host, {height:refHeight,stageHeight:refStageHeight,motionUnit:refMotionUnit,originX,originZ}){
  const scene=new T.Scene(), anchor=new T.Group(), camera=new T.OrthographicCamera(-1,1,1,-1,.01,24);
  const ren=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'high-performance'});
  ren.setPixelRatio(Math.min(1.5,window.devicePixelRatio));ren.outputColorSpace=T.SRGBColorSpace;
  scene.add(anchor,new T.HemisphereLight(0xfff8f2,0xe1e9f0,1));
  const lamp=new T.DirectionalLight(0xfffaf5,1.6);lamp.position.set(-2,3,4);scene.add(lamp);
  const disk=document.createElement('canvas');disk.width=disk.height=64;
  const ctx=disk.getContext('2d'),grad=ctx.createRadialGradient(32,32,1,32,32,32);
  grad.addColorStop(0,'rgba(55,71,80,.48)');grad.addColorStop(1,'rgba(55,71,80,0)');ctx.fillStyle=grad;ctx.fillRect(0,0,64,64);
  const shadow=new T.Mesh(new T.PlaneGeometry(.53,.31),new T.MeshBasicMaterial({map:new T.CanvasTexture(disk),transparent:true,depthWrite:false}));
  shadow.rotation.x=-Math.PI/2;scene.add(shadow);host.append(ren.domElement);
  let width=0,height=0,active;
  const viewportRatio=.81/.64;
  const idleScreenFraction=.60, calibrated=new WeakMap();
  // Sample once per role/framing, before the visible idle render. Alpha excludes the set and shadow.
  function idleScale(rig,baseFit,w,h,place){
    const framebuffer=ren.domElement, fw=framebuffer.width,fh=framebuffer.height;
    const frameHeight=host.parentElement?.clientHeight||h;
    const target=Math.round(idleScreenFraction*frameHeight*fh/h);
    const cached=calibrated.get(rig);
    if(cached?.fw===fw&&cached.fh===fh&&cached.target===target&&cached.w===w&&cached.h===h)return cached.fit;
    const gl=ren.getContext(), pixels=new Uint8Array(fw*fh*4);
    let fit=baseFit*1.20, best=fit, error=Infinity;
    shadow.visible=false;
    try{
      for(let attempt=0;attempt<5;attempt++){
        place(fit);ren.render(scene,camera);
        gl.readPixels(0,0,fw,fh,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
        function rowContainsModel(y){
          for(let i=(y*fw)*4+3,end=i+fw*4;i<end;i+=4)if(pixels[i]>220)return true;
          return false;
        }
        let low=0,high=fh-1;
        while(low<fh&&!rowContainsModel(low))low++;
        while(high>low&&!rowContainsModel(high))high--;
        if(high<=low)break;
        const visible=high-low+1,delta=Math.abs(target-visible);
        if(delta<error){error=delta;best=fit;}
        if(delta<=1||high===fh-1||low===0)break;
        const next=fit*target/visible;
        if(!Number.isFinite(next)||next<baseFit*.25||next>baseFit*4)break;
        fit=next;
      }
    }finally{shadow.visible=true;}
    calibrated.set(rig,{fw,fh,target,w,h,fit:best});
    return best;
  }
  function validate(rig){
    if(!Number.isFinite(rig.stageHeight)||rig.stageHeight<.01||!Number.isFinite(rig.motionUnit)||rig.motionUnit<.01)throw Error('无法确认角色站位尺寸');
  }
  function sample(h,i,j,u,axis){return (h.p[i*3+axis]*(1-u)+h.p[j*3+axis]*u)/1000;}
  function paint(rig,applyPose,take,t){
    if(active===rig){
      // Sample contacts and spring physics without the transform from the previous render.
      anchor.position.set(0,0,0);anchor.scale.setScalar(1);anchor.updateWorldMatrix(false,false);
    }
    const pose=applyPose();
    if(!pose)return false;
    if(active!==rig){validate(rig);anchor.clear();anchor.add(rig.root);active=rig;}
    const baseFit=refStageHeight/rig.stageHeight;
    let x=originX,z=originZ,followX=0,followZ=0,lift=0;
    if(take){
      const h=take.h,f=Math.min(h.n-1,Math.max(0,t*(h.fps||30))),i=Math.floor(f),j=Math.min(h.n-1,i+1),u=f-i;
      x=sample(h,i,j,u,0)*refMotionUnit; z=sample(h,i,j,u,2)*refMotionUnit;
      followX=(h.follow[i][0]*(1-u)+h.follow[j][0]*u)*refMotionUnit;
      followZ=(h.follow[i][1]*(1-u)+h.follow[j][1]*u)*refMotionUnit;
      lift=pose.clearance/(rig.clearanceUnit??rig.motionUnit)*refMotionUnit;
    }
    // Scale around the established floor mark. Only authored dance travel moves it.
    const place=fit=>{
      anchor.scale.setScalar(fit);
      anchor.position.set(x-pose.x*fit,take?lift-pose.clearance*fit:0,z-pose.z*fit);
    };
    shadow.position.set(x,.001,z);
    const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight),aspect=w/h;
    if(w!==width||h!==height){ren.setSize(w,h,false);width=w;height=h;}
    const aim=take ? .54+.37*lift : refHeight*.48;
    const half=Math.max(take ? .70*viewportRatio/.90 : refHeight*.77,(take ? .48/.90 : .57)/aspect);
    camera.left=-aspect*half;camera.right=aspect*half;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();
    camera.position.set(followX,aim+(take ? .23 : .045),followZ+3);camera.lookAt(followX,aim,followZ);
    place(take?baseFit:idleScale(rig,baseFit,w,h,place));
    ren.render(scene,camera);
    return true;
  }
  return {validate,paint,dispose(){anchor.clear();shadow.material.map.dispose();shadow.material.dispose();shadow.geometry.dispose();ren.dispose();ren.forceContextLoss();ren.domElement.remove();}};
}
