const assert=require('node:assert/strict');
const {chromium}=require(process.env.LIVE_PLAYWRIGHT||'playwright-core');
const root=process.env.LIVE_TEST_URL||'http://127.0.0.1:18813';
if(new URL(root).port==='18792')throw Error('Use an isolated director');
const take='20261205T164250Z-b2044486b9';
async function until(check,ms=15000){
 const limit=Date.now()+ms;
 do{if(await check())return;await new Promise(r=>setTimeout(r,80));}while(Date.now()<limit);
 throw Error('Stage condition timed out');
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
 try{
  const page=await browser.newPage({viewport:{width:540,height:960}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{
   window.trace=[];
   const native=window.Audio;
   window.Audio=class extends native{
    constructor(){super();window.recordedAudio=this;this.addEventListener('ended',()=>trace.push({event:'ended',at:this.currentTime}));}
    play(){trace.push({event:'play',cut:document.querySelector('.reef-shutter')?.dataset.cut||'',at:this.currentTime});return super.play();}
   };
   const observer=new MutationObserver(records=>{
    for(const {target} of records)if(target.matches('.reef-shutter'))trace.push({event:'cut',phase:target.dataset.cut||'',mode:document.body.dataset.mode,ended:window.recordedAudio.ended,paused:window.recordedAudio.paused,at:window.recordedAudio.currentTime});
   });
   observer.observe(document,{subtree:true,attributes:true,attributeFilter:['data-cut']});
  });
  const {token}=await(await page.request.get(root+'/api/session')).json();
  const post=async(path,data)=>(await page.request.post(root+'/api/'+path,{data,headers:{Origin:root,'X-Live-Key':token}})).json();
  const state=async()=> (await(await page.request.get(root+'/api/state')).json());
  const schedule=async()=>{
   assert.equal((await post('show',{action:'dance',value:take})).status,'queued');
   assert.equal((await post('show',{action:'go'})).status,'ok');
  };
  await page.goto(root+'/audience');
  await page.locator('#enable').click({timeout:15000});
  await until(async()=> (await state()).rendered_avatar==='001');
  const canvas=await page.locator('#scene canvas').elementHandle();
  await schedule();
  await page.waitForFunction(()=>window.recordedAudio.currentTime>1,null,{timeout:15000,polling:120});
  assert.equal(await page.locator('.reef-shutter').isHidden(),true);
  await until(async()=>!(await state()).current,43000);
  const trace=await page.evaluate(()=>window.trace);
  const event=type=>trace.find(row=>row.event===type);
  const cut=phase=>trace.find(row=>row.phase===phase);
  const i=row=>trace.indexOf(row);
  assert(cut('in-cover').paused&&cut('in-cover').mode==='preparing');
  assert(cut('in-hold').paused&&cut('in-hold').mode==='dance');
  assert.equal(event('play').cut,'');
  assert.equal(event('play').at,0);
  assert(i(cut('in-reveal'))<i(event('play'))&&i(event('play'))<i(event('ended'))&&i(event('ended'))<i(cut('out-cover')));
  assert(event('ended').at>25&&cut('out-cover').ended&&cut('out-cover').mode==='dance');
  assert.equal(cut('out-hold').mode,'idle');
  assert.equal(cut('out-reveal').mode,'idle');
  assert.equal(await page.locator('.reef-shutter').isHidden(),true);
  assert(await canvas.evaluate(c=>c===document.querySelector('#scene canvas')));
  console.log(`Opening: music started at 0 after reveal. Closing: ${event('ended').at}s played to end, then returned to idle behind shutter.`);
  await page.evaluate(()=>window.trace=[]);
  await schedule();
  // Send the same immediate control the director page broadcasts, while cover is still moving.
  await page.evaluate(()=>new Promise(resolve=>{
    const panel=document.querySelector('.reef-shutter'),b=new BroadcastChannel('live-director-v1');
    function stop(){if(panel.dataset.cut!=='in-cover')return;observer.disconnect();b.postMessage({control:'stop'});b.close();resolve();}
    const observer=new MutationObserver(stop);observer.observe(panel,{attributes:true,attributeFilter:['data-cut']});stop();
  }));
  assert.equal((await post('control',{action:'stop'})).status,'ok');
  await until(async()=> (await state()).hold&&await page.locator('.reef-shutter').isHidden());
  await page.waitForTimeout(650);
  assert.equal(await page.evaluate(()=>window.trace.some(row=>row.event==='play')),false);
  assert.equal(await page.evaluate(()=>window.recordedAudio.paused),true);
  assert.deepEqual(errors,[]);
  console.log('Emergency stop cancelled the opening shutter without a delayed audio start.');
  await post('control',{action:'resume'});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.evaluate(()=>window.trace=[]);
  await schedule();
  await page.waitForFunction(()=>window.recordedAudio.currentTime>.5,null,{timeout:15000,polling:100});
  assert.equal(await page.evaluate(()=>window.trace.some(row=>row.event==='cut'&&row.phase)),false);
  await post('control',{action:'stop'});
  console.log('Reduced-motion playback skipped both animation steps and still played real media.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
