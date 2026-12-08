const assert = require('node:assert/strict');
const { chromium } = require(process.env.LIVE_PLAYWRIGHT || 'playwright-core');
const base = process.env.LIVE_TEST_URL || 'http://127.0.0.1:18796';
const path = '/audience?preview=1&background=mint';
const cards = '.reef-widget';
(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const context = await browser.newContext({viewport:{width:1280,height:850}});
    const actual = await context.newPage();
    const errors=[];
    actual.on('pageerror',e=>errors.push(String(e)));
    await Promise.all([actual.waitForResponse(r=>r.url()===base+'/api/stage'&&r.ok()),actual.goto(base+path)]);
    await actual.locator('#scene canvas').waitFor();
    await actual.waitForFunction(() => [...document.querySelectorAll('.reef-widget')].filter(el=>el.offsetWidth).every(el=>el.dataset.tone));
    // Normal stage animation and polling must not toggle the tone.
    assert.deepEqual(await actual.evaluate(() => new Promise(resolve=>{
      const changes=[];
      const observer=new MutationObserver(records=>{changes.push(...records.filter(row=>row.oldValue!==null).map(row=>[row.target.dataset.card,row.oldValue,row.target.dataset.tone]));});
      observer.observe(document.getElementById('frame'),{subtree:true,attributes:true,attributeFilter:['data-tone'],attributeOldValue:true});
      setTimeout(()=>{observer.disconnect();resolve(changes);},1800);
    })),[]);
    assert.deepEqual(errors,[]);
    await actual.close();

    const page=await context.newPage();
    page.on('pageerror',e=>errors.push(String(e)));
    // Replace only the picture for a deterministic contrast boundary; use the real editor.
    await page.route('**/reef-light-mint.webp',route=>route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="450" height="800"><path fill="white" d="M0 0h225v800H0z"/><path fill="black" d="M225 0h225v800H225z"/></svg>'}));
    await page.goto(base+path);
    await page.locator('#reef-edit-open').click();
    const set=(name,value)=>page.locator(`input[name=${name}]`).fill(String(value));
    const rule=page.locator(`${cards}[data-card=rules]`);
    const color=(card,selector)=>card.locator(selector).evaluate(el=>getComputedStyle(el).color);
    const expectTone=(id,tone)=>page.waitForFunction(([id,tone])=>document.querySelector(`[data-card=${id}]`)?.dataset.tone===tone,[id,tone]);
    await page.locator('select[name=theme]').selectOption('pearl');
    await set('w',22); await set('x',8); await set('y',48); await set('opacity',30);
    await expectTone('rules','theme');
    const before=await color(rule,'h2');
    const rect=await rule.boundingBox(), stage=await page.locator('#frame').boundingBox();
    await page.mouse.move(rect.x+rect.width/2,rect.y+rect.height/2);
    await page.mouse.down();
    await page.mouse.move(rect.x+rect.width/2+stage.width*.62,rect.y+rect.height/2,{steps:6});
    await page.mouse.up();
    await expectTone('rules','light');
    assert.notEqual(before,'rgb(255, 255, 255)');
    assert.equal(await color(rule,'h2'),'rgb(255, 255, 255)');
    assert.equal(await color(rule,'#reef-rule'),'rgb(255, 255, 255)');
    await set('opacity',95);
    await expectTone('rules','theme');
    assert.equal(await color(rule,'h2'),before);

    await page.locator('[data-pick=caption]').click();
    await page.locator('select[name=theme]').selectOption('pearl');
    await set('w',22); await set('x',70); await set('y',80); await set('opacity',30);
    await expectTone('caption','light');
    assert.equal(await page.locator('#caption').evaluate(el=>getComputedStyle(el).color),'rgb(255, 255, 255)');
    assert.deepEqual(errors,[]);
    console.log('Real stage stability, editor drag, opacity, rules and caption contrast passed. No settings saved.');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
