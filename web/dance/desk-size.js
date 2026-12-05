(() => {
  const workspace = document.querySelector('.workspace'), stage = document.querySelector('#stagePanel');
  const screens = document.querySelector('#screens'), reset = document.querySelector('#resetLayout');
  const grips = {width: document.querySelector('#widthGrip'), height: document.querySelector('#heightGrip')};
  const phone = matchMedia('(max-width:840px)'), key = 'kinetic-desk-sizes-v1';
  const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
  let saved = {}, drag, redraw = 0;
  try { const s=JSON.parse(localStorage.getItem(key)); if(s&&typeof s==='object')saved=s } catch {}
  const field = axis => axis === 'width' ? 'width' : phone.matches ? 'mobileHeight' : 'desktopHeight';
  const persist = () => { try {localStorage.setItem(key,JSON.stringify(saved))} catch {} };
  const bounds = axis => axis==='width' ? [38, Math.min(79,100*(1-288/workspace.clientWidth))] : [180,Math.max(440,innerHeight*.84)];
  const value = axis => axis==='width' ? 100*stage.getBoundingClientRect().width/workspace.clientWidth : screens.getBoundingClientRect().height;
  function apply(){
    for(const [axis,prop,unit] of [['width','--stage-share','%'],['height','--stage-height','px']]){
      const n=saved[field(axis)];
      if(Number.isFinite(n)) workspace.style.setProperty(prop,n+unit);
      else workspace.style.removeProperty(prop);
    }
    reset.hidden=!(Number.isFinite(saved[field('height')])||(!phone.matches&&Number.isFinite(saved.width)));
  }
  function updateLabels(){
    for(const [axis,el] of Object.entries(grips)){
      if(axis==='width'&&phone.matches)continue;
      const [lo,hi]=bounds(axis),n=Math.round(value(axis));
      el.setAttribute('aria-valuemin',Math.round(lo));el.setAttribute('aria-valuemax',Math.round(hi));
      el.setAttribute('aria-valuenow',n);el.setAttribute('aria-valuetext',axis==='width'?n+'%':n+' 像素');
    }
  }
  function set(axis,n){saved[field(axis)]=clamp(n,...bounds(axis));apply()}
  function end(e){
    if(!drag||drag.id!==e.pointerId)return;
    drag.el.classList.remove('dragging');delete document.body.dataset.deskDrag;drag=null;persist();
  }
  for(const [axis,el] of Object.entries(grips)){
    const x=axis==='width',coordinate=e=>x?e.clientX:e.clientY;
    el.addEventListener('pointerdown',e=>{
      if(drag||!e.isPrimary||e.button!==0)return;
      el.focus({preventScroll:true});el.setPointerCapture(e.pointerId);
      drag={id:e.pointerId,el,origin:coordinate(e),start:value(axis),unit:x?100/workspace.clientWidth:1};
      document.body.dataset.deskDrag=axis;el.classList.add('dragging');e.preventDefault();
    });
    el.addEventListener('pointermove',e=>{
      if(drag?.id===e.pointerId&&drag.el===el)set(axis,drag.start+(coordinate(e)-drag.origin)*drag.unit);
    });
    for(const event of ['pointerup','pointercancel','lostpointercapture'])el.addEventListener(event,end);
    el.addEventListener('dblclick',()=>{delete saved[field(axis)];apply();persist()});
    el.addEventListener('keydown',e=>{
      const keys=x?['ArrowLeft','ArrowRight']:['ArrowUp','ArrowDown'],step=(x?1:8)*(e.shiftKey?4:1);
      if(e.key==='Home'||e.key==='End')set(axis,bounds(axis)[e.key==='End'?1:0]);
      else if(keys.includes(e.key))set(axis,value(axis)+(e.key===keys[0]?-step:step));
      else return;
      e.preventDefault();persist();
    });
  }
  reset.addEventListener('click',()=>{delete saved[field('height')];if(!phone.matches)delete saved.width;apply();persist();(phone.matches?grips.height:grips.width).focus()});
  function layout(){apply();updateLabels()}
  phone.addEventListener('change',layout);layout();
  // Redraw a paused pose when its canvas changes size. Playback already draws every frame.
  new ResizeObserver(()=>{if(!redraw)redraw=requestAnimationFrame(()=>{redraw=0;updateLabels();if(document.querySelector('#audio').paused)window.desk?.draw(true)})}).observe(screens);
})();
