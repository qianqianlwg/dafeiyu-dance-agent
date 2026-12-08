const assert=require('node:assert/strict');
const {chromium}=require(process.env.LIVE_PLAYWRIGHT||'playwright-core');
const root=process.env.LIVE_CAST_TEST_URL||'http://127.0.0.1:18796';
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
  const context=await browser.newContext({viewport:{width:1270,height:900}});
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  const data=await (await context.request.get(root+'/api/avatars')).json();
  const sess=await context.request.get(root+'/api/session'),s=await sess.json();
  assert((await sess.body()).length < 4096,'listener-safe session size');
  assert.equal(Object.keys(data.avatars).length,49);
  assert.equal(Object.keys(data.avatars).length,new Set(Object.values(data.avatars).map(a=>a.asset)).size);
  assert.equal(Object.values(data.avatars).filter(a=>a.live).length,40);
  assert.equal(Object.values(data.avatars).filter(a=>a.live&&a.renderer==='mmd').length,28);
  for(const bad of ['/avatars/unregistered.js','/dance/game-models/genshin-zibai/%2e%2e%2f..%2favatar.js','/dance/game-models/aha-mmd/%E4%BD%BF%E7%94%A8%E8%A7%84%E5%88%99.txt']){
   assert.equal((await context.request.get(root+bad)).status(),404,bad);
  }
  await page.goto(root+'/avatars');
  const frame=page.locator('#cast-scene');
  const ready=(no)=>page.waitForFunction(n=>{const x=document.querySelector('#cast-scene');return x.dataset.role===n&&x.dataset.state==='ready'&&x.querySelectorAll('canvas').length===1},no,{timeout:35000});
  await ready('001');
  const selected=process.env.LIVE_CAST_ALL==='1'?Object.keys(data.avatars).filter(n=>n!=='001'):['002','004','005','010','011','101','106','120','201','203'];
  for(const no of selected){
   await page.locator(`[data-number="${no}"]`).click();
   try{await ready(no)}catch(e){throw Error(`${no} ${data.avatars[no].name}: ${await page.locator('#cast-loading').textContent()}`,{cause:e});}
   assert.equal(await page.locator('#cast-on-air').isVisible(),data.avatars[no].live,no);
   if(['002','004','005','010','011','106','203'].includes(no)){
    await page.locator('#cast-play').click();
    await page.waitForFunction(()=>document.querySelector('#cast-scene').dataset.mode==='dance',null,{timeout:30000});
    await page.locator('#cast-play').click();
   }
   console.log(`Render passed ${no} ${data.avatars[no].name}`);
  }
  const post=async (path,data)=>(await context.request.post(root+'/api/'+path,{data,headers:{Origin:root,'X-Live-Key':s.token}})).json();
  const tool=avatar_no=>post('tool',{name:'request_avatar',input:{avatar_no}});
  const state=async()=>(await context.request.get(root+'/api/state')).json();
  const voices=await post('tool',{name:'list_avatars',input:{}});
  assert.equal(Object.keys(voices.avatars).filter(no=>/^1(0[1-9]|1[0-9]|2[0-8])$/.test(no)).length,28);
  assert(!voices.avatars['002']);
  assert.equal(voices.avatars['004'].asset,'bluefish-b10-white');
  assert.match(voices.avatars['004'].name,/黑丝/);
  assert.match(voices.avatars['004'].credit,/水原镜.*非商业/);
  assert.equal(voices.avatars['005'].asset,'bluefish-b14-white');
  assert.match(voices.avatars['005'].credit,/水原镜.*非商业/);
  assert.equal(data.avatars['005'].asset,'bluefish-b14-white');
  assert.equal(data.avatars['005'].live,true);
  assert.equal(s.avatars['005'].live,true);
  assert.equal((await tool('002')).status,'rehearsal_only');
  assert.equal((await tool('999')).status,'unknown_avatar');
  const output=await context.newPage();output.on('pageerror',e=>errors.push(e.message));
  await output.goto(root+'/output');await output.locator('#enable').click();
  await output.waitForFunction(()=>document.body.dataset.avatar==='001');
  await page.locator('[data-number="011"]').click();await ready('011');await page.locator('#cast-on-air').click();
  await output.waitForFunction(()=>document.body.dataset.avatar==='011');
  assert.match(await output.locator('#stage-credit').textContent(),/ZipZipPipe/);
  const switchTo=async no=>{
    assert.equal((await tool(no)).status,'pending_preload');
    await output.waitForFunction(id=>document.body.dataset.avatar===id,no,{timeout:30000});
    assert.equal(await output.locator('#reef-title').textContent(),data.avatars[no].name);
  };
  await switchTo('004');
  assert.match(await output.locator('#stage-credit').textContent(),/水原镜.*非商业/);
  await switchTo('005');
  assert.match(await output.locator('#stage-credit').textContent(),/水原镜.*非商业/);
  for(const no of (process.env.LIVE_CAST_ALL==='1'?Object.keys(data.avatars).filter(n=>data.avatars[n].renderer==='mmd'&&n!=='106'):['101','107','120']))await switchTo(no);
  await switchTo('106');
  const take=await post('show',{action:'dance',value:data.rehearsal_take});assert.equal(take.status,'queued');
  assert.equal((await post('show',{action:'go'})).status,'ok');
  await output.waitForFunction(()=>document.body.dataset.mode==='dance',null,{timeout:30000});
  await output.waitForFunction(async()=>{const s=await (await fetch('/api/state')).json();return s.clock?.at>.3;},null,{timeout:9000});
  assert.equal((await tool('001')).status,'pending_preload');
  const during=await state();assert.equal(during.avatar,'106');assert.equal(during.current.kind,'dance');
  await output.waitForFunction(()=>document.body.dataset.avatar==='001',null,{timeout:60000});
  await page.locator('#cast-search').fill('少女');assert.equal(await page.locator('.cast-choice').count(),1);
  await page.setViewportSize({width:420,height:890});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
  console.log('Rehearsal, authorized switch, local-only guard, and mobile layout passed.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
