const assert=require('node:assert/strict');
const {chromium}=require(process.env.LIVE_PLAYWRIGHT||'playwright-core');
const root=process.env.LIVE_TEST_URL||'http://127.0.0.1:18800';
if(new URL(root).port==='18792')throw Error('Use an isolated rehearsal service, not the live output');
async function until(check){
  const end=Date.now()+25000;
  do {if(await check())return;await new Promise(r=>setTimeout(r,250));}while(Date.now()<end);
  throw Error('Output condition timed out');
}
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
  try{
    const page=await browser.newPage({viewport:{width:460,height:860}}),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    let directoryRequests=0;
    await page.route('**/api/avatars',route=>++directoryRequests===1?route.fulfill({status:503,json:{status:'temporarily_unavailable'}}):route.continue());
    const acknowledgements=[];
    await page.route('**/api/output/preloaded',route=>{
      acknowledgements.push(route.request().postDataJSON());
      return acknowledgements.length===1?route.abort():route.continue();
    });
    const old=await browser.newPage();
    await old.bringToFront();
    await old.goto(root+'/output');
    await old.locator('#enable').click();
    await until(async()=> (await (await old.request.get(root+'/api/stage')).json()).output);
    await page.bringToFront();
    await page.goto(root+'/audience');
    await page.locator('#enable').click();
    await page.getByRole('button',{name:'接管闲置输出'}).click();
    await old.getByRole('button',{name:'接管闲置输出'}).waitFor();
    await old.close();
    await page.bringToFront();
    const state=async()=>(await page.request.get(root+'/api/state')).json();
    const session=await (await page.request.get(root+'/api/session')).json();
    const request=async avatar_no=>(await page.request.post(root+'/api/tool',{headers:{Origin:root,'X-Live-Key':session.token},data:{name:'request_avatar',input:{avatar_no}}})).json();
    assert.equal((await request('101')).status,'pending_preload');
    try{await page.waitForFunction(()=>document.body.dataset.avatar==='101',null,{timeout:16000,polling:250});}
    catch(e){console.error('Output diagnostics',await page.locator('body').getAttribute('data-avatar'),await page.locator('#stage-state').textContent(),errors,acknowledgements.map(x=>x.ok));throw e;}
    await until(async()=> (await state()).rendered_avatar==='101');
    assert.equal((await state()).avatar,'101');
    assert.equal(await page.locator('#scene canvas').count(),1);
    assert.equal(directoryRequests,2);
    assert.deepEqual(acknowledgements.map(x=>x.ok),[true,true]);
    assert.equal(acknowledgements[0].id,acknowledgements[1].id);
    console.log('Real 101 rendered despite one catalog HTTP 503 and one dropped success acknowledgement.');

    await page.route('**/dance/game-models/**',route=>route.fulfill({status:404}));
    const failed=page.waitForResponse(r=>r.url().endsWith('/api/output/preloaded')&&r.request().postDataJSON().ok===false);
    assert.equal((await request('109')).status,'pending_preload');
    const result=await failed;
    const reason=result.request().postDataJSON().error;
    assert(reason,'Specific preload failure reason');
    await until(async()=>{const s=await state();return s.swap===null && s.rendered_avatar==='101';});
    const after=await state();
    assert.equal(after.avatar,'101');
    assert.equal(after.swap,null);
    const log=after.logs.find(x=>x.label==='新角色预加载失败'&&x.info.startsWith('109：'));
    assert(log?.info.includes('保留原角色'),'Failed role and reason logged');
    assert.deepEqual(errors,[]);
    console.log('Real 109 asset failure left 101 onstage and logged its preload failure.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
