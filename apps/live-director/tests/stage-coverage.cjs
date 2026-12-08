const assert=require('node:assert/strict');
const {chromium}=require(process.env.LIVE_PLAYWRIGHT||'playwright-core');
const root=process.env.LIVE_TEST_URL||'http://127.0.0.1:18812';
if(new URL(root).port==='18792')throw Error('Use a rehearsal instance');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
 try{
   const page=await browser.newPage({viewport:{width:540,height:960},deviceScaleFactor:1}), defects=[];
   await page.route('**/output.js',r=>r.fulfill({contentType:'text/javascript',body:"import '/live-stage.bundle.js'"}));
   await page.goto(root+'/audience?preview=1&background=mint-real');
   const {avatars,rehearsal_take}=await (await page.request.get(root+'/api/avatars')).json();
   const roles=Object.entries(avatars).filter(([_,entry])=>entry.live);
   await page.evaluate(async ({reference,takeId})=>{
     const src=await new Promise((resolve,reject)=>{
       const s=document.createElement('script');s.src=`/media/dance/${takeId}/replay.js`;
       s.onload=()=>{s.remove();resolve(window.STUDIO_TAKES[takeId]);};s.onerror=reject;document.head.append(s);
     });
     const h=LiveStage.unpack(src).h,p=h.p.slice(-3),q=h.q.slice(-88);
     p[0]=p[2]=0;
     window.stand={h:{...h,n:1,q,p,follow:[[0,0]]}};
     window.host=document.querySelector('#scene');
     const rig=await LiveStage.load(reference);
     window.stage=LiveStage.create(window.host,rig);rig.dispose();
     window.measure=async entry=>{
       const rig=await LiveStage.load(entry,window.stand);
       try{
         const until=performance.now()+20000;
         while(rig.canRender&&!rig.canRender()){
           if(performance.now()>until)throw Error('Physics timeout');
           await new Promise(r=>setTimeout(r,60));
         }
         if(!window.stage.paint(rig,()=>rig.idle(0)))throw Error('Idle not available');
         const canvas=window.host.querySelector('canvas'),gl=canvas.getContext('webgl2');
         const width=gl.drawingBufferWidth,height=gl.drawingBufferHeight;
         const data=new Uint8Array(width*height*4);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,data);
         let low=height,high=-1,left=width,right=-1;
         for(let y=0,k=3;y<height;y++)for(let x=0;x<width;x++,k+=4)if(data[k]>220){low=Math.min(low,y);high=y;left=Math.min(left,x);right=Math.max(right,x);}
         return {pixels:high-low+1,goal:.60*document.querySelector('#frame').clientHeight*height/canvas.clientHeight,ground:low,sideClip:left===0||right===width-1};
       }finally{rig.dispose();}
     };
   },{reference:avatars['001'],takeId:rehearsal_take});
   let min=Infinity,max=-Infinity;
   for(const [number,entry] of roles){
     try{
       const m=await page.evaluate(entry=>measure(entry),entry), error=m.pixels-m.goal;
       min=Math.min(min,error);max=Math.max(max,error);
       console.log(number,entry.renderer,m.pixels+'/'+m.goal.toFixed(1),`ground=${m.ground}`,m.sideClip?'touches side':'');
       if(Math.abs(error)>2||m.ground===0)defects.push({number,...m});
     }catch(e){defects.push({number,error:e.message});console.error(number,e.message);}
   }
   assert.deepEqual(defects,[]);
   for(const [width,height] of [[360,640],[1080,1920]]){
     await page.setViewportSize({width,height});
     for(const no of ['001','011','101']){
       const m=await page.evaluate(e=>measure(e),avatars[no]);
       assert(Math.abs(m.pixels-m.goal)<=2,JSON.stringify({width,height,no,...m}));
     }
   }
   console.log(`${roles.length} whitelisted avatars met the 60% target at 540x960: pixel error [${min}, ${max}].`);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
