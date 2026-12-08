const assert=require('node:assert/strict');
const {chromium}=require(process.env.LIVE_PLAYWRIGHT||'playwright-core');
const root=process.env.LIVE_TEST_URL||'http://127.0.0.1:18802';
if(new URL(root).port==='18792')throw Error('Use only an isolated test service');
async function until(check, maxMs=30000){
 const deadline=Date.now()+maxMs;
 do {if(await check())return;await new Promise(r=>setTimeout(r,300));}while(Date.now()<deadline);
 throw Error('Stage condition timed out');
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
 try{
  const page=await browser.newPage({viewport:{width:540,height:960}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)console.log(r.status(),new URL(r.url()).pathname);});
  page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,200));});
  const {token}=await (await page.request.get(root+'/api/session')).json();
  const post=async(path,data)=>(await page.request.post(root+'/api/'+path,{data,headers:{Origin:root,'X-Live-Key':token}})).json();
  const state=async()=>(await (await page.request.get(root+'/api/state')).json());
  assert.equal((await (await page.request.get(root+'/audience')).text()),(await (await page.request.get(root+'/output')).text()));
  assert.match(await (await page.request.get(root+'/')).text(),/src="\/audience\?preview=1"/);
  await page.addInitScript(()=>{
   const context=HTMLCanvasElement.prototype.getContext;
   HTMLCanvasElement.prototype.getContext=function(kind,options){
    return ['webgl','webgl2'].includes(kind)?context.call(this,kind,{...options,preserveDrawingBuffer:true}):context.call(this,kind,options);
   };
   const AudioClass=window.Audio;
   window.Audio=class extends AudioClass{constructor(...args){super(...args);window.stageAudio=this;this.addEventListener('ended',()=>window.finishedAudio=this.duration);}};
  });
  await page.goto(root+'/audience');
  await page.bringToFront();
  await page.locator('#enable').click({timeout:13000});
  const rendered=async no=>{
   const s=await state();return s.output&&s.avatar===no&&s.rendered_avatar===no&&!s.swap&&await page.locator('body').getAttribute('data-avatar')===no;
  };
  await until(()=>rendered('001'));
  const first=await page.locator('#scene canvas').elementHandle();
  const geometry=()=>page.evaluate(()=>Object.fromEntries(['#scene','.reef-player','.reef-list','.reef-rules'].map(s=>{
   const a=document.querySelector(s),{x,y,width}=a.getBoundingClientRect();return [s,[x,y,width,getComputedStyle(a).zIndex]];
  })));
  const firstGeometry=await geometry();
  const silhouette=()=>first.evaluate(src=>{
   const copy=document.createElement('canvas');copy.width=src.width;copy.height=src.height;
   const ctx=copy.getContext('2d',{willReadFrequently:true});ctx.drawImage(src,0,0);
   const {data}=ctx.getImageData(0,0,copy.width,copy.height);
   let minX=copy.width,maxX=-1,minY=copy.height,maxY=-1;
   for(let y=0,k=3;y<copy.height;y++)for(let x=0;x<copy.width;x++,k+=4)if(data[k]>220){minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=y;}
   return {center:(minX+maxX+1)/2,bottom:maxY,height:maxY-minY+1,width:copy.width,goal:.60*document.querySelector('#frame').clientHeight*src.height/src.clientHeight};
  });
  const reference=await silhouette();
  assert(Math.abs(reference.height-reference.goal)<=3,`Baseline VRM must occupy 60%: ${JSON.stringify(reference)}`);
  const bg=await page.locator('.reef-backdrop').getAttribute('data-background');
  const request=avatar_no=>post('tool',{name:'request_avatar',input:{avatar_no}});
  const verify=async(no)=>{
   assert.equal((await request(no)).status,'pending_preload');
   try{await until(()=>rendered(no),55000);}
   catch(e){const d=await state();console.error('Switch failure',no,d.avatar,d.swap,d.logs.slice(-3),errors);throw e;}
   assert.equal(await page.locator('#scene canvas').count(),1);
   assert(await first.evaluate(x=>x===document.querySelector('#scene canvas')));
   assert.deepEqual(await geometry(),firstGeometry);
   assert.equal(await page.locator('.reef-backdrop').getAttribute('data-background'),bg);
   assert.equal(await first.evaluate(c=>c.getContext('webgl2').getContextAttributes().alpha),true);
   const shape=await silhouette();
   assert(Math.abs(shape.bottom-reference.bottom)<12,`Floor alignment: ${no} ${JSON.stringify({shape,reference})}`);
   assert(Math.abs(shape.height-shape.goal)<=3,`Idle 60%: ${no} ${JSON.stringify(shape)}`);
   assert(Math.abs(shape.center-reference.center)<30,`Horizontal stage mark: ${no} ${JSON.stringify({shape,reference})}`);
   if(process.env.LIVE_STAGE_IMAGES)await page.screenshot({path:process.env.LIVE_STAGE_IMAGES+'/stage-'+no+'.png',timeout:11000});
   console.log('Same canvas, transparent and unchanged stage layout:',no);
  };
  for(const no of ['004','101','011','005','004'])await verify(no);
  const takeId='20261205T164250Z-b2044486b9';
  for(const [no,full] of [['101',false],['005',false],['004',true]]){
   await verify(no);
   assert.equal((await post('tool',{name:'queue_dance',input:{take_id:takeId}})).status,'queued');
   await post('show',{action:'go'});
   await until(()=>page.evaluate(()=>document.body.dataset.mode==='dance'&&window.stageAudio?.currentTime>2),45000);
   assert.equal(await page.evaluate(()=>window.stageAudio.playbackRate),1);
   assert(await first.evaluate(x=>x===document.querySelector('#scene canvas')));
   assert((await silhouette()).bottom>0,'Dance must draw actual character pixels');
   if(process.env.LIVE_STAGE_IMAGES)await page.screenshot({path:process.env.LIVE_STAGE_IMAGES+'/dance-'+no+'.png'});
   if(!full){await post('control',{action:'stop'});}
   await until(async()=> !(await state()).current&&await page.locator('body').getAttribute('data-mode')==='idle',45000);
   if(full)assert((await page.evaluate(()=>window.finishedAudio))>25,'Audio completed naturally');
   else await post('control',{action:'resume'});
   console.log('Real score and audio played:',no,full?'through natural finish':'then stopped');
  }
  await page.route('**/dance/game-models/genshin-hutao/**',r=>r.fulfill({status:404}));
  assert.equal((await request('109')).status,'pending_preload');
  await until(async()=> (await state()).logs.some(x=>x.label==='新角色预加载失败'&&x.info.startsWith('109：')));
  assert.equal((await state()).rendered_avatar,'004');
  assert(await first.evaluate(x=>x===document.querySelector('#scene canvas')));
  assert.deepEqual(errors,[]);
  console.log('Failed preload preserved original avatar and canvas.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
