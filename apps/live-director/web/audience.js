'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const frame=$('frame'), pane=$('reef-editor'), form=$('reef-edit-form'), list=$('reef-card-list'), message=$('reef-edit-message');
  const allowed=new URLSearchParams(location.search).get('preview')==='1';
  const names={player:'音乐播放器',queue:'接下来跳',rules:'点舞规则和互动',caption:'字幕 / 歌词'};
  const presets={notice:['直播公告','欢迎来到大肥鱼直播间！'],text:['','在这里写你想展示的文字'],help:['互动提示','弹幕发「想看日不落」，有舞谱就能排队。']};
  const limits={x:[0,78],y:[0,92],w:[22,100],font:[70,170],opacity:[30,100]};
  const numberKeys=Object.keys(limits);
  const base={title:'点舞规则和互动',dance:'弹幕发：想看日不落',avatar:'弹幕发「换模 001」',interaction:'直接发弹幕聊天',font:100,width:34,top:22,right:7};
  const fields={ruleTitle:'title',dance:'dance',avatar:'avatar',interaction:'interaction'};
  const nodes=new Map(Array.from(frame.querySelectorAll('[data-card]'),el=>[el.dataset.card,el]));
  const clamp=(v,lo,hi)=>Math.round(Math.min(Math.max(v,lo),hi));
  const state=(id,x,y,w,theme='pearl',font=100)=>({id,x,y,w,theme,font,opacity:70,visible:true});
  function normalized(layout){
    const v={...base,...layout};
    const cards=v.cards || [state('player',6,11,87),state('queue',6,22,28),state('rules',100-v.right-v.width,v.top,v.width,'pearl',v.font),state('caption',8,73,78)];
    return {...v,cards:cards.map(card=>({...card}))};
  }
  let prefs=normalized(), draft=null, selected='rules', drag=null, saving=false, live={}, previous='';
  const active = () => draft || prefs;
  const current = () => draft?.cards.find(c=>c.id===selected);
  const textCard = card => card.id.startsWith('text-');
  const label = card => textCard(card)?(card.title||'自定义文字'):names[card.id];
  function text(el,value) {if(el.textContent!==value)el.textContent=value;}
  function attr(el,name,value) {
    if(el.getAttribute(name)===value)return false;
    el.setAttribute(name,value);return true;
  }
  function setVar(el,name,value) {
    if(el.style.getPropertyValue(name)===value)return false;
    el.style.setProperty(name,value);return true;
  }
  const backdrop=frame.querySelector('.reef-backdrop');
  const stageLayers=[...backdrop.querySelectorAll('.reef-backdrop-layer')];
  const stageThemes=[
    ['mint','/reef-light-mint.webp'],
    ['cloud','/reef-light-cloud.webp'],
    ['soda-real','/reef-real-soda.webp'],
    ['mint-real','/reef-real-mint.webp'],
  ];
  const originalStage=['sunset','/reef-stage.webp'];
  const stageInterval=10*60*1000;
  const requestedStage=allowed?new URLSearchParams(location.search).get('background'):null;
  const pinnedStage=new Map([['sunset','soda-real'],['lagoon','mint'],['amber','cloud']]).get(requestedStage)||requestedStage;
  const stageLoads=new Map();
  let activeStage=null, wantedStage=null, stageImage=null, stageLayer=0, stageTimer=0, fadeTimer=0;
  function loadBackground([,url]){
    if(!stageLoads.has(url)){
      const image=new Image();
      image.src=url;
      stageLoads.set(url,image.decode().then(()=>image,()=>null));
    }
    return stageLoads.get(url);
  }
  function showBackground(theme,image){
    if(activeStage===theme&&stageImage===image)return;
    const layer=stageLayers[activeStage?1-stageLayer:stageLayer];
    if(activeStage){
      clearTimeout(fadeTimer);
      const old=stageLayers[stageLayer];
      old.classList.remove('is-current','is-entering');
      old.style.visibility='visible';
      fadeTimer=setTimeout(()=>{
        old.style.visibility='hidden';
        old.style.backgroundImage='none';
      },950);
      stageLayer=1-stageLayer;
    }
    layer.style.backgroundImage=`url("${image.src}")`;
    layer.style.visibility='visible';
    layer.classList.add('is-current');
    layer.classList.toggle('is-entering',!!activeStage);
    activeStage=theme;
    stageImage=image;
    backdrop.dataset.background=theme[0];
    rasterKey='';
    scheduleTones();
  }
  function syncBackground(){
    clearTimeout(stageTimer);
    const now=Date.now(), index=Math.floor(now/stageInterval)%stageThemes.length;
    const pinned=stageThemes.find(theme=>theme[0]===pinnedStage);
    // Wall-clock boundaries keep capture and preview in sync even in different browser profiles.
    const desired=pinned||stageThemes[index];
    if(desired!==wantedStage){
      wantedStage=desired;
      void loadBackground(desired).then(async image=>{
        if(desired!==wantedStage)return;
        const actual=image?desired:(activeStage||originalStage);
        if(!image)image=stageImage||await loadBackground(actual);
        if(image&&desired===wantedStage)showBackground(actual,image);
      });
    }
    if(!pinned){
      // Decode only the active and next scenes. An unavailable asset does not blank the stage.
      const next=stageThemes[(index+1)%stageThemes.length];
      void loadBackground(next);
      for(const url of stageLoads.keys())if(url!==desired[1]&&url!==next[1])stageLoads.delete(url);
      stageTimer=setTimeout(syncBackground,stageInterval-now%stageInterval);
    }
  }
  const sampler=document.createElement('canvas').getContext('2d',{willReadFrequently:true});
  let pixels=null, rasterKey='', toneTick=0;
  const rgb=hex=>hex.trim().slice(1).match(/../g).map(n=>parseInt(n,16));
  const luma=([r,g,b])=>.2126*r+.7152*g+.0722*b;
  const luminance=color=>luma(color.map(c=>{
    const n=c/255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4;
  }));
  const contrast=(a,b)=>(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
  const mix=(a,b,t)=>a.map((c,i)=>c+(b[i]-c)*t);
  function rasterStage(w,h){
    // Model, moving graphics, and play state aren't inputs to the contrast calculation.
    const grid=sampler.canvas;
    grid.width=64;grid.height=Math.max(1,Math.round(64*h/w));
    const scale=Math.max(grid.width/stageImage.naturalWidth,grid.height/stageImage.naturalHeight);
    const iw=stageImage.naturalWidth*scale, ih=stageImage.naturalHeight*scale;
    sampler.drawImage(stageImage,(grid.width-iw)/2,(grid.height-ih)/2,iw,ih);
    // Match the static shading above the image in .reef-backdrop.
    const shade=sampler.createLinearGradient(0,0,0,grid.height);
    shade.addColorStop(0,'#14265210');shade.addColorStop(.45,'transparent');shade.addColorStop(1,'#29396314');
    sampler.fillStyle=shade;sampler.fillRect(0,0,grid.width,grid.height);
    return sampler.getImageData(0,0,grid.width,grid.height).data;
  }
  function updateTones(){
    toneTick=0;
    if(!sampler||!stageImage?.naturalWidth)return;
    const box=backdrop.getBoundingClientRect();
    if(!box.width||!box.height)return;
    const key=`${box.width}/${box.height}`;
    if(key!==rasterKey){pixels=rasterStage(box.width,box.height);rasterKey=key;}
    const {width,height}=sampler.canvas;
    const updates=[];
    for(const [id,el] of nodes){
      const rect=el.getBoundingClientRect();
      if(!rect.width||!rect.height)continue;
      const css=getComputedStyle(el), read=name=>rgb(css.getPropertyValue(name));
      const alpha=(active().cards.find(card=>card.id===id)?.opacity??70)/100;
      const top=read('--card-main'), bottom=read('--card-low');
      const samples=[];
      for(const fy of [.18,.34,.5,.66,.82])for(const fx of [.14,.32,.5,.68,.86]){
        const x=Math.floor((rect.left-box.left+rect.width*fx)*width/box.width);
        const y=Math.floor((rect.top-box.top+rect.height*fy)*height/box.height);
        if(x<0||x>=width||y<0||y>=height)continue;
        const pos=(y*width+x)*4;
        const bg=[pixels[pos],pixels[pos+1],pixels[pos+2]];
        const gray=luma(bg);
        const tint=mix(top,bottom,.5+((fx-.5)*rect.width*.574+(fy-.5)*rect.height*.819)/(rect.width*.574+rect.height*.819));
        samples.push(luminance(mix(mix([gray,gray,gray],bg,.55),tint,alpha)));
      }
      if(!samples.length)continue;
      const score=names=>{
        const inks=names.map(name=>luminance(read(name)));
        const ratios=samples.map(bg=>Math.min(...inks.map(ink=>contrast(ink,bg)))).sort((a,b)=>a-b);
        return ratios[Math.floor((ratios.length-1)*.15)];
      };
      const theme=score(['--theme-ink','--theme-muted','--theme-heading']);
      const light=score(['--light-ink','--light-muted']), dark=score(['--dark-ink','--dark-muted']);
      const tone=theme>=4.5?'theme':light>dark?'light':'dark';
      updates.push([el,tone,Math.max(theme,light,dark)<4.5]);
    }
    for(const [el,tone,halo] of updates){attr(el,'data-tone',tone);el.classList.toggle('reef-text-halo',halo);}
  }
  function scheduleTones(){if(!toneTick)toneTick=requestAnimationFrame(updateTones);}
  const toneResize=new ResizeObserver(scheduleTones);
  toneResize.observe(backdrop);
  for(const el of nodes.values())toneResize.observe(el);
  syncBackground();
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncBackground();});
  window.addEventListener('pageshow',syncBackground);
  function makeCustom(card){
    const el=document.createElement('section');el.className='reef-custom reef-widget reef-glass';el.dataset.card=card.id;
    const heading=document.createElement('h2'), body=document.createElement('p');el.append(heading,body);
    frame.append(el);nodes.set(card.id,el);toneResize.observe(el);return el;
  }
  function paint(){
    const layout=active(), ids=new Set(layout.cards.map(c=>c.id));
    let toneDirty=false;
    for(const [id,el] of nodes){if(!ids.has(id)){toneResize.unobserve(el);el.remove();nodes.delete(id);}}
    for(const card of layout.cards){
      const el=nodes.get(card.id)||makeCustom(card);
      if(attr(el,'data-theme',card.theme))toneDirty=true;
      attr(el,'data-on',String(card.visible));
      el.classList.toggle('reef-selected',!!draft&&card.id===selected);
      for(const [key,value] of Object.entries({x:`${card.x}%`,y:`${card.y}%`,w:`${card.w}%`,font:`${card.font/100}`,alpha:`${card.opacity}%`})) {
        if(setVar(el,'--card-'+key,value))toneDirty=true;
      }
      if(textCard(card)){
        text(el.querySelector('h2'),card.title);el.querySelector('h2').hidden=!card.title;
        text(el.querySelector('p'),card.text);
      }
      if(draft&&!el.querySelector('.reef-size-grip')){
        const grip=document.createElement('span');grip.className='reef-size-grip';grip.setAttribute('aria-hidden','true');el.append(grip);
      }
    }
    if(toneDirty)scheduleTones();
    const mobileCredit=$('reef-attribution');
    mobileCredit.hidden=layout.cards.find(c=>c.id==='player').visible;
    if(!mobileCredit.hidden)text(mobileCredit,$('stage-credit').textContent);
    text($('reef-rules-title'), layout.title);
    text($('reef-rule'),!draft&&live.dance_open===false?'点舞暂未开启':layout.dance);
    text($('reef-avatar-rule'),!draft&&live.avatar_open===false?'换模型暂未开启':layout.avatar);
    const reply=!draft&&live.reply?.text?.trim();
    text($('reef-interaction'),reply?`刚刚回应：${reply}`:layout.interaction);
  }
  function syncList(){
    list.replaceChildren(...draft.cards.map(card=>{
      const button=document.createElement('button');button.type='button';button.dataset.pick=card.id;
      button.className='reef-card-pill';button.setAttribute('aria-pressed',String(card.id===selected));
      button.textContent=label(card)+(card.visible?'':' · 已隐藏');return button;
    }));
    $('reef-edit-add').disabled=draft.cards.length>=12;
  }
  function syncForm(){
    const card=current();if(!card)return;
    text($('reef-selected-title'),label(card));
    for(const key of [...numberKeys,'theme'])form.elements[key].value=card[key];
    form.elements.visible.checked=card.visible;
    $('reef-rules-fields').hidden=card.id!=='rules';$('reef-text-fields').hidden=!textCard(card);
    for(const [key,prop] of Object.entries(fields))form.elements[key].value=draft[prop];
    form.elements.title.value=card.title||'';form.elements.text.value=card.text||'';
  }
  function select(id){selected=id;syncList();syncForm();paint();}
  function checkPosition(card){
    card.w=clamp(card.w,...limits.w);card.x=clamp(card.x,0,100-card.w);
    const h=frame.clientHeight||1, nodeH=nodes.get(card.id)?.offsetHeight||0;
    card.y=clamp(card.y,0,Math.max(0,Math.min(92,100-Math.ceil(100*nodeH/h))));
  }
  function edit(on){
    frame.classList.toggle('reef-editing',on);document.body.classList.toggle('reef-has-editor',on);pane.hidden=!on;
    $('reef-edit-controls').hidden=on||!allowed;
    if(on){draft=normalized(prefs);select(draft.cards.some(c=>c.id===selected)?selected:'rules');}
    else{draft=null;drag=null;paint();}
  }
  if(allowed)$('reef-edit-controls').hidden=false;
  $('reef-edit-open').onclick=()=>{message.textContent='';edit(true);};
  $('reef-edit-close').onclick=()=>{if(!saving)edit(false);};
  list.onclick=e=>{const id=e.target.closest('[data-pick]')?.dataset.pick;if(id)select(id);};
  $('reef-edit-reset').onclick=()=>{
    draft=normalized();select('rules');message.textContent='已恢复默认草稿，保存后生效。';
  };
  $('reef-edit-add').onclick=()=>{
    if(!draft||draft.cards.length>=12)return;
    const [title,text]=presets[$('reef-add-type').value];
    const card={...state('text-'+crypto.randomUUID().slice(0,8),9,52+((draft.cards.length-4)%4)*6,38),title,text};
    draft.cards.push(card);select(card.id);
  };
  $('reef-edit-delete').onclick=()=>{
    const card=current();if(!card||!textCard(card))return;
    draft.cards=draft.cards.filter(c=>c!==card);select('rules');
  };
  form.addEventListener('input',e=>{
    const card=current(), target=e.target, key=target.name;
    if(!card||!key)return;
    if(numberKeys.includes(key)){
      if(target.value==='')return;
      card[key]=clamp(Number(target.value),...limits[key]);
      paint();checkPosition(card);paint();
    }else if(key==='theme'||key==='visible'){
      card[key]=key==='visible'?target.checked:target.value;syncList();paint();
    }else if(key in fields){draft[fields[key]]=target.value;paint();}
    else if(textCard(card)&&(key==='title'||key==='text')){
      card[key]=target.value;if(key==='title'){syncList();text($('reef-selected-title'),label(card));}paint();
    }
  });
  form.addEventListener('change',e=>{if(numberKeys.includes(e.target.name))syncForm();});
  frame.addEventListener('pointerdown',e=>{
    const el=e.target.closest('[data-card]');
    if(!draft||!el||e.button!==0||drag)return;
    const id=el.dataset.card;select(id);const card=current();
    e.preventDefault();frame.setPointerCapture(e.pointerId);
    drag={id:e.pointerId,card,sx:e.clientX,sy:e.clientY,x:card.x,y:card.y,w:card.w,resize:e.target.classList.contains('reef-size-grip')};
  });
  frame.addEventListener('pointermove',e=>{
    if(!draft||!drag||e.pointerId!==drag.id)return;
    const {card,sx,sy,x,y,w,resize}=drag;
    const dx=(e.clientX-sx)*100/frame.clientWidth,dy=(e.clientY-sy)*100/frame.clientHeight;
    if(resize)card.w=clamp(w+dx,22,100-card.x);
    else{card.x=clamp(x+dx,0,100-card.w);card.y=clamp(y+dy,0,92);}
    paint();checkPosition(card);paint();syncForm();
  });
  for(const event of ['pointerup','pointercancel','lostpointercapture'])frame.addEventListener(event,e=>{if(e.pointerId===drag?.id)drag=null;});
  form.addEventListener('submit',async e=>{
    e.preventDefault();if(!draft||saving)return;
    const save=$('reef-edit-save');saving=save.disabled=true;message.textContent='正在保存…';
    const newLayout=structuredClone(draft);
    try{
      const session=await fetch('/api/session',{cache:'no-store',signal:AbortSignal.timeout(3500)});
      if(!session.ok)throw Error('导演台不可用');
      const {token}=await session.json();
      const r=await fetch('/api/audience-layout',{method:'POST',signal:AbortSignal.timeout(5000),headers:{'Content-Type':'application/json','X-Live-Key':token},body:JSON.stringify(newLayout)});
      const result=await r.json();if(!r.ok||result.status!=='ok')throw Error(result.message==='规则卡设置不完整'&&live.layout_version!==2?'正式导演台还在运行旧版，重启后才能保存新版画布。':result.message||'保存未成功');
      prefs=normalized(result.layout);draft=normalized(prefs);previous=JSON.stringify(result.layout);
      syncForm();paint();message.textContent='已保存，采集页将同步显示。';
    }catch(err){message.textContent=err.message||'保存失败，请重试';}
    finally{saving=save.disabled=false;}
  });
  window.AudienceCanvas={update(data){
    live=data;
    const signature=JSON.stringify(data.layout);
    if(signature!==previous){prefs=normalized(data.layout);previous=signature;}
    paint();
  }};
  paint();
})();

// Live playback and queue projection.
'use strict';
(() => {
  const byId = id => document.getElementById(id);
  const [status,title,progress,time,viewport,queue,count,empty,rule,interaction] = [
    'status','title','progress','time','viewport','queue','count','empty','rule','interaction',
  ].map(name => byId('reef-'+name));
  const LIMIT = 3, reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const cover = byId('reef-cover');
  let coverTake = '';
  const caption=byId('caption'), captionText=byId('reef-caption-text');
  let lyricTake='', lyricLines=[], lyricFetch=null;
  function paintLyrics(take,at){
    if(take!==lyricTake){
      lyricFetch?.abort(); lyricTake=take; lyricLines=[];
      if(take){
        const req=new AbortController(); lyricFetch=req;
        fetch(`/media/dance/${encodeURIComponent(take)}/lyrics`,{signal:AbortSignal.any([req.signal,AbortSignal.timeout(15000)])})
          .then(response=>response.ok?response.json():null).then(data=>{
            if(lyricFetch===req&&lyricTake===take&&Array.isArray(data?.lines))lyricLines=data.lines;
          }).catch(()=>{});
      }else{lyricFetch=null;}
    }
    if(!take)return; // The output script owns speech and idle captions.
    let lo=0,hi=lyricLines.length;
    while(lo<hi){const mid=(lo+hi)>>1;if(lyricLines[mid].start<=at)lo=mid+1;else hi=mid;}
    const row=lyricLines[lo-1], value=row&&at<row.end?row.text:'';
    setText(captionText,value);
    if(caption.hidden===!!value)caption.hidden=!value;
  }

  cover.addEventListener('load',()=>{cover.hidden=!cover.naturalWidth;});
  cover.addEventListener('error',()=>{cover.hidden=true;});
  let queueKey = '', cursor = 0, rows = [], rollover, generation = 0, clock = null;
  let playerKey = '';
  const setText = (node,value) => { if (node.textContent !== value) node.textContent = value; };
  function drawRows(start, limit) {
    queue.replaceChildren(...Array.from({length:Math.min(rows.length,limit)},(_,offset) => {
      const index = (start+offset)%rows.length, li = document.createElement('li');
      const num = document.createElement('span'), name = document.createElement('span');
      num.className = 'reef-position'; num.textContent = String(index+1).padStart(2,'0');
      name.className = 'reef-name'; name.textContent = rows[index].title;
      li.append(num,name); return li;
    }));
  }
  function scroll() {
    if (rows.length <= LIMIT || document.hidden || !queue.firstElementChild) return;
    const token = generation;
    if (cursor >= rows.length - LIMIT) {
      cursor = 0;
      drawRows(cursor,LIMIT);
      return;
    }
    if (reduced.matches) { cursor++; drawRows(cursor,LIMIT); return; }
    drawRows(cursor,LIMIT+1);
    const distance = queue.firstElementChild.getBoundingClientRect().height;
    const anim = queue.animate([{transform:'translateY(0)'},{transform:`translateY(${-distance}px)`}], {
      duration:420,easing:'cubic-bezier(.3,.65,.3,1)',fill:'both',
    });
    anim.finished.then(() => {
      if (token===generation) { cursor++; drawRows(cursor,LIMIT); }
    }).catch(() => {}).finally(() => anim.cancel());
  }
  function update(data,newClock) {
    clock = newClock || null;
    if (!data) return;
    const incoming = Array.isArray(data.dances)?data.dances:[], key = JSON.stringify(incoming);
    if (key !== queueKey) {
      queueKey = key; rows = incoming; cursor = 0; generation++;
      clearInterval(rollover);
      for (const animation of queue.getAnimations()) animation.cancel();
      count.textContent = `${rows.length} 首`;
      viewport.hidden = !rows.length; empty.hidden = !!rows.length;
      drawRows(0,LIMIT);
      if (rows.length>LIMIT) rollover = setInterval(scroll,4800);
    }
    window.AudienceCanvas?.update(data);
  }
  function timecode(seconds) {
    const n = Math.max(0,Math.floor(seconds));
    return `${String(Math.floor(n/60)).padStart(2,'0')}:${String(n%60).padStart(2,'0')}`;
  }
  let roleName='大肥鱼';
  function role(name){if(roleName!==name){roleName=name;playerKey='';}}
  function player(item, at, duration, running) {
    const take = item?.take_id || '';
    paintLyrics(take,at);
    if(take!==coverTake){
      coverTake=take;cover.hidden=true;
      if(take)cover.src=`/media/dance/${encodeURIComponent(take)}/cover`;
      else cover.removeAttribute('src');
    }
    cover.parentElement.classList.toggle('is-spinning',!!take&&running);
    const playing = !!item, hasDuration = playing&&Number.isFinite(duration)&&duration>0;
    const timeLabel = hasDuration?`${timecode(at)} / ${timecode(duration)}`:'';
    const key = `${item?.id || ''}|${timeLabel}`;
    if (playerKey !== key) {
      playerKey = key;
      status.textContent = playing?'正在跳':'舞台待机';
      title.textContent = playing?item.title:roleName;
      time.hidden = !hasDuration; time.textContent = timeLabel;
    }
    progress.value = hasDuration?Math.min(1,Math.max(0,at/duration)):0;
  }
  window.LiveAudience = {update,player,role,clockFor:(item,key)=>item&&clock?.id===item.id?clock[key]:0};
})();
