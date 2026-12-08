const assert = require('node:assert/strict');
const { chromium } = require(process.env.LIVE_PLAYWRIGHT || 'playwright-core');
const root = process.env.LIVE_TEST_URL || 'http://127.0.0.1:18802';
if (new URL(root).port === '18792') throw Error('Use an isolated rehearsal director');
const launch = flag => chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', args:['--mute-audio','--use-angle=swiftshader','--enable-unsafe-swiftshader',flag]});
async function until(check, ms=12000){
  const deadline=Date.now()+ms;
  do { if(await check()) return; await new Promise(r=>setTimeout(r,250)); } while(Date.now()<deadline);
  throw Error('Output condition timed out');
}
(async()=>{
  const withoutAutoplay = await launch('--autoplay-policy=document-user-activation-required');
  const withAutoplay = await launch('--autoplay-policy=no-user-gesture-required');
  try {
    const old = await withoutAutoplay.newPage();
    await old.goto(root+'/output');
    await old.locator('#enable').click();
    const state = async()=> (await (await old.request.get(root+'/api/state')).json());
    const {token} = await (await old.request.get(root+'/api/session')).json();
    const post = async (path,data)=> (await old.request.post(root+path,{headers:{Origin:root,'X-Live-Key':token},data})).json();
    const mint = async()=> (await post('/api/control',{action:'prepare_output_transfer'})).ticket;
    const claimUrl = ticket => root+'/audience#output-transfer='+ticket;
    await until(async()=> (await state()).rendered_avatar==='001');
    const oldClaims=(await state()).logs.filter(l=>l.label==='观众输出已接管').length;
    const blocked = await withoutAutoplay.newPage();
    await blocked.addInitScript(() => { AudioContext.prototype.resume = () => new Promise(() => {}); });
    await blocked.goto(claimUrl(await mint()));
    await blocked.getByText('未自动接管：浏览器要求先启用音频').waitFor();
    assert.equal((await state()).output,true);
    assert.equal((await state()).logs.filter(l=>l.label==='观众输出已接管').length,oldClaims);
    const fresh = await withAutoplay.newPage();
    await fresh.bringToFront();
    await fresh.goto(claimUrl(await mint()));
    await until(async()=>{
      const s=await state();
      return s.logs.filter(l=>l.label==='观众输出已接管').length>oldClaims&&s.rendered_avatar==='001';
    });
    assert.equal((await post('/api/tool',{name:'request_avatar',input:{avatar_no:'101'}})).status,'pending_preload');
    await fresh.waitForFunction(()=>document.body.dataset.avatar==='101',null,{timeout:22000,polling:350});
    await until(async()=>{
      const s=await state();
      return s.avatar==='101'&&s.rendered_avatar==='101';
    });
    assert.equal(await fresh.locator('#scene canvas').count(),1);
    console.log('No-autoplay page did not take over; authorized audio-ready page took over and rendered 101.');
  } finally {
    await withAutoplay.close();
    await withoutAutoplay.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
