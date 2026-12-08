const assert = require('node:assert/strict');
const { chromium } = require(process.env.LIVE_PLAYWRIGHT || 'playwright-core');
const base = process.env.LIVE_TEST_URL || 'http://127.0.0.1:18796';
const slot = 600000;
const themes = ['mint','cloud','soda-real','mint-real'];
(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const context=await browser.newContext({viewport:{width:440,height:780}});
    const page=await context.newPage(), errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    const cycleStart=Math.floor(Date.now()/(themes.length*slot))*themes.length*slot;
    await page.clock.install({time:cycleStart+6000});
    await page.goto(base+'/audience?preview=1');
    const backdrop=page.locator('.reef-backdrop');
    const current=()=>backdrop.locator('.is-current');
    const expectBackground=theme=>page.waitForFunction(theme=>document.querySelector('.reef-backdrop')?.dataset.background===theme,theme);
    await expectBackground(themes[0]);
    const player=page.locator('[data-card=player]');
    await page.waitForFunction(()=>document.querySelector('[data-card=player]')?.dataset.tone);
    const geometry=await player.boundingBox();
    const stamp=await player.evaluate(el=>{el.__rotationMarker=1;return el.__rotationMarker;});
    const snap=()=>current().evaluate(el=>getComputedStyle(el).backgroundImage);
    const pictures=new Set([await snap()]);
    await page.clock.fastForward(slot-15000);
    assert.equal(await backdrop.getAttribute('data-background'),themes[0]);
    await page.clock.fastForward(16000);
    await expectBackground(themes[1]);
    assert.equal(await current().evaluate(el=>getComputedStyle(el).animationName),'reef-backdrop-fade');
    pictures.add(await snap());
    for(const theme of [...themes.slice(2),themes[0]]) {
      await page.clock.fastForward(slot);
      await expectBackground(theme);
      pictures.add(await snap());
    }
    assert.equal(pictures.size,themes.length);
    assert.equal(await player.evaluate(el=>el.__rotationMarker),stamp);
    assert.deepEqual(await player.boundingBox(),geometry);
    await page.clock.fastForward(1200);
    assert.equal(await backdrop.locator('.reef-backdrop-layer:not(.is-current)').evaluate(el=>getComputedStyle(el).visibility),'hidden');

    // The removed background is not a preview pin and its asset no longer serves.
    assert.equal((await page.request.get(base+'/reef-light-soda.webp')).status(),404);
    await page.goto(base+'/audience?preview=1&background=soda');
    await expectBackground(themes[0]);

    // A named preview is stable even as the clock passes another boundary.
    await page.goto(base+'/audience?preview=1&background=amber');
    await expectBackground('cloud');
    await page.clock.fastForward(slot);
    assert.equal(await backdrop.getAttribute('data-background'),'cloud');

    for(const theme of ['soda-real','mint-real']) {
      await page.goto(base+'/audience?preview=1&background='+theme);
      await expectBackground(theme);
      assert.match(await snap(),new RegExp('reef-real-'+theme.split('-')[0]+'[.]webp'));
    }

    // Capture never inherits a preview-only pin. No output lease or audio is started here.
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.goto(base+'/audience?background=mint-real');
    await expectBackground(themes[1]);
    await page.clock.fastForward(slot);
    await expectBackground(themes[2]);
    assert.equal(await current().evaluate(el=>getComputedStyle(el).animationName),'none');
    // On a failed request use the original art rather than a blank stage.
    await page.route('**/reef-light-cloud.webp',route=>route.fulfill({status:503,body:'fixture unavailable'}));
    await page.goto(base+'/audience?preview=1&background=amber');
    await expectBackground('sunset');
    assert.match(await snap(),/reef-stage\.webp/);
    assert.deepEqual(errors,[]);
    console.log('Ten-minute rotation, all MCP background plates, loop, fade, unchanged cards, preview pin and reduced motion passed.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
