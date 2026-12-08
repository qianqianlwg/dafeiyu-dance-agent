const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio']});
 try{
  const page=await browser.newPage({viewport:{width:405,height:720}}), errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{
    window.marks={};window.opacitySamples={};
    const animate=Element.prototype.animate;
    Element.prototype.animate=function(...args){
      const a=animate.apply(this,args);
      if(!this.matches('.reef-dissolve'))return a;
      const kind=a.effect.getKeyframes()[0].opacity==='1'?'reveal':'cover';
      const key=document.body.dataset.mode+'-'+kind;
      const samples=window.opacitySamples[key]=[];
      const track=()=>{if(a.playState==='running'){samples.push(+getComputedStyle(this).opacity);requestAnimationFrame(track);}};
      requestAnimationFrame(track);
      return a;
    };
    const record=(s,phase)=>{
      const frame=document.querySelector('#frame').getBoundingClientRect();
      const art=s.querySelector('img'),rect=art.getBoundingClientRect();
      const style=getComputedStyle(s);
      const full=rect.width>=frame.width-.5&&rect.height>=frame.height-.5&&art.complete&&art.naturalWidth>0;
      window.marks[phase]={at:Date.now()/1000,mode:document.body.dataset.mode,
        avatar:document.body.dataset.avatar,background:document.querySelector('.reef-backdrop').dataset.background,
        opacity:+style.opacity,full,transform:style.transform};
    };
    new MutationObserver(rows=>{for(const {target,oldValue} of rows){
      if(!target.matches('.reef-dissolve'))continue;
      const phase=target.dataset.cut;
      if(phase)record(target,phase);
      else if(oldValue?.endsWith('-reveal'))record(target,oldValue.replace('reveal','end'));
    }}).observe(document,{subtree:true,attributes:true,attributeOldValue:true,attributeFilter:['data-cut']});
  });
  await page.goto('http://127.0.0.1:18823/');
  await page.waitForFunction(()=>document.body.dataset.avatar==='001'&&!document.querySelector('#dissolve-open').disabled,undefined,{timeout:45000});
  await page.waitForFunction(()=>document.querySelector('.reef-backdrop').dataset.background==='mint-real');
  await page.addStyleTag({content:'#dissolve-demo-controls{opacity:0}'});
  await page.screenshot({path:path.join(__dirname,'idle.png')});
  const client=await page.context().newCDPSession(page),frames=[];
  client.on('Page.screencastFrame',async event=>{
    frames.push({data:event.data,t:event.metadata.timestamp||Date.now()/1000});
    await client.send('Page.screencastFrameAck',{sessionId:event.sessionId}).catch(()=>{});
  });
  await client.send('Page.startScreencast',{format:'jpeg',quality:86,maxWidth:405,maxHeight:720,everyNthFrame:1});
  await page.waitForTimeout(450);
  await page.locator('#dissolve-open').click();
  await page.waitForFunction(()=>window.marks['in-end'] && !document.querySelector('#dissolve-close').disabled,undefined,{timeout:45000});
  await page.waitForTimeout(1150);
  await page.locator('#dissolve-close').click();
  await page.waitForFunction(()=>window.marks['out-end'] && !document.querySelector('#dissolve-open').disabled);
  await page.waitForTimeout(400);
  await client.send('Page.stopScreencast');
  const marks=await page.evaluate(()=>window.marks);
  console.log(JSON.stringify(marks));
  for(const [kind,mode] of [['in','dance'],['out','idle']]){
    assert.equal(marks[`${kind}-hold`].mode, mode);
    assert.equal(marks[`${kind}-hold`].avatar, '001');
    assert.equal(marks[`${kind}-hold`].transform, 'none');
    assert.equal(marks[`${kind}-hold`].background, 'mint-real');
    assert.equal(marks[`${kind}-hold`].full, true);
    assert.equal(marks[`${kind}-hold`].opacity, 1, 'Cover must be fully opaque at cut');
  }
  const phases=await page.evaluate(()=>window.opacitySamples);
  for(const [key,dir] of [['preparing-cover',1],['dance-reveal',-1],['dance-cover',1],['idle-reveal',-1]]){
    const list=phases[key];assert(list.some(v=>v>.03&&v<.97),JSON.stringify({key,list}));
    assert(list.every((v,i)=>!i||dir*(v-list[i-1])>=-.015),JSON.stringify({key,list}));
  }
  assert.deepEqual(errors,[]);
  assert.equal(await page.locator('.reef-dissolve').isHidden(),true);
  fs.writeFileSync(path.join(__dirname,'marks.json'),JSON.stringify(marks));
  const kept=frames.filter(f=>f.t>=marks['in-cover'].at-.40&&f.t<=marks['out-end'].at+.45);
  assert(kept.length>=20,kept.length);
  for(const [i,f] of kept.entries())fs.writeFileSync(path.join(__dirname,`frame-${String(i).padStart(4,'0')}.jpg`),Buffer.from(f.data,'base64'));
  fs.writeFileSync(path.join(__dirname,'frames.json'),JSON.stringify(kept.map(f=>f.t)));
  console.log(`${kept.length} browser frames; open and close verified`);
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
