class CastWall {
  constructor(grid,controls,make,choices,names,cameras,changed,redraw){
    Object.assign(this,{grid,controls,make,choices,names,cameras,changed,redraw});
    this.pool=new Map();this.copies=new WeakMap();this.tiles=[];this.rects=[];this.active=0;this.loading=0;
    this.canvas=document.createElement('canvas');this.canvas.className='wall-image';this.canvas.setAttribute('aria-hidden','true');
    this.ctx=this.canvas.getContext('2d');grid.append(this.canvas);
    this.sources=document.createElement('div');this.sources.className='wall-sources';this.sources.setAttribute('aria-hidden','true');document.body.append(this.sources);
    this.picker=controls.querySelector('select');this.camera=controls.querySelector('button');this.label=controls.querySelector('b');
    controls.hidden=false;this.picker.replaceChildren(...choices());
    this.picker.onchange=()=>{this.ids[this.active]=this.picker.value;this.refresh();changed()};
    this.camera.onclick=()=>{this.angles[this.active]=(this.angles[this.active]+1)%cameras.length;this.refresh();changed()};
  }
  set(n,ids,angles){
    this.ids=ids;this.angles=angles;
    while(this.tiles.length>n)this.tiles.pop().remove();
    while(this.tiles.length<n){
      const i=this.tiles.length,b=document.createElement('button');b.type='button';b.className='wall-tile';
      const tag=document.createElement('span');tag.textContent=String(i+1).padStart(2,'0');b.append(tag);
      b.onclick=()=>this.pick(i);b.onkeydown=e=>{
        const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-this.cols,ArrowDown:this.cols}[e.key];
        if(!delta)return;e.preventDefault();const next=Math.max(0,Math.min(this.tiles.length-1,i+delta));this.pick(next);this.tiles[next].focus();
      };this.tiles.push(b);this.grid.append(b);
    }
    this.active=Math.min(this.active,n-1);this.refresh();this.resize();
  }
  pick(i){
    this.active=i;this.label.textContent='窗口 '+(i+1)+' / '+this.tiles.length;
    this.picker.value=this.ids[i];this.camera.textContent=this.cameras[this.angles[i]]+' ↻';
    this.tiles.forEach((b,j)=>{b.setAttribute('aria-pressed',j===i);b.tabIndex=j===i?0:-1});
  }
  refresh(){
    this.groups=new Map();
    this.tiles.forEach((b,i)=>{
      const id=this.ids[i],angle=this.angles[i];if(!this.groups.has(id))this.groups.set(id,new Map());
      const variants=this.groups.get(id);if(!variants.has(angle))variants.set(angle,[]);variants.get(angle).push(i);
      b.title='窗口 '+(i+1)+' · '+this.names[id]+' · '+this.cameras[angle];b.setAttribute('aria-label',b.title);
    });
    for(const [id,s] of this.pool)if(!this.groups.has(id)){this.release(s);this.pool.delete(id)}
    for(const id of this.groups.keys())if(!this.pool.has(id)){
      const host=document.createElement('div');host.setAttribute('data-wall-source','');this.sources.append(host);
      this.pool.set(id,{id,host,state:'queued'});
    }
    this.pick(this.active);this.pump();this.redraw();
  }
  pump(){
    if(this.dead)return;
    for(const s of this.pool.values()){
      if(this.loading>=2)break;if(s.state!=='queued')continue;s.state='loading';this.loading++;
      this.make(s.host,s.id,{jumpRoom:this.groups.has('fish-girl')}).then(v=>{
        if(this.dead||this.pool.get(s.id)!==s){v.dispose();return}
        s.view=v;s.image=s.host.querySelector('canvas');if(!s.image)throw Error('需要画布');s.state='ready';
      }).catch(()=>{if(this.pool.get(s.id)===s)s.state='failed'}).finally(()=>{
        this.loading--;if(!this.dead){this.updateStatus();this.redraw();this.pump()}
      });
    }
    this.updateStatus();
  }
  updateStatus(){
    let ready=0,failed=0;this.tiles.forEach((b,i)=>{const s=this.pool.get(this.ids[i]);const state=s?.state==='ready'&&s.physicsState?s.physicsState:s?.state;
      if(state==='ready')ready++;if(state==='failed')failed++;b.dataset.state=state||'queued'});
    this.controls.querySelector('small').textContent=ready+'/'+this.tiles.length+' 就绪'+(failed?' · '+failed+' 窗载入或物理计算失败，请换角色':'');
  }
  resize(){
    if(!this.tiles.length)return;
    const g=this.grid.getBoundingClientRect(),w=Math.round(g.width),h=Math.round(g.height);if(w<1||h<1)return;
    this.cols=Number(this.grid.style.getPropertyValue('--cols'))||1;
    this.canvas.width=w;this.canvas.height=h;
    this.rects=this.tiles.map(b=>{const r=b.getBoundingClientRect();return [Math.round(r.left-g.left),Math.round(r.top-g.top),Math.max(1,Math.round(r.width)),Math.max(1,Math.round(r.height))]});
    const [, ,sw,sh]=this.rects[0],scale=Math.min(1,360/Math.max(sw,sh));
    this.sources.style.setProperty('--source-w',Math.max(1,Math.round(sw*scale))+'px');this.sources.style.setProperty('--source-h',Math.max(1,Math.round(sh*scale))+'px');
    this.redraw();
  }
  draw(take,time){
    if(!take||!this.rects.length)return;
    const ctx=this.ctx,tiles=[],atlases=new Set();
    const total=Array.from(this.groups.values()).reduce((n,v)=>n+v.size,0),cols=Math.ceil(Math.sqrt(total));
    const [, ,w,h]=this.rects[0],scale=Math.min(1,360/Math.max(w,h)),sw=Math.max(1,Math.round(w*scale)),sh=Math.max(1,Math.round(h*scale));
    let index=0,change=false;
    for(const [id,variants] of this.groups){
      const s=this.pool.get(id);if(s?.state!=='ready')continue;
      const ready=!s.view.ready||s.view.ready(take),state=ready?'ready':s.view.physics()?.state||'preparing';
      if(s.physicsState!==state){s.physicsState=state;change=true;}
      if(!ready)continue;
      for(const [angle,indices] of variants){
        const dest={width:cols*sw,height:Math.ceil(total/cols)*sh,x:(index%cols)*sw,y:Math.floor(index/cols)*sh,w:sw,h:sh};index++;
        s.host.wallTarget=dest;
        try{if(s.angle!==angle){s.view.view(views[angle]);s.angle=angle}s.view.draw(take,time)}finally{s.host.wallTarget=null}
        if(dest.atlas){atlases.add(dest.atlas);tiles.push([dest,indices])}
      }
    }
    if(change)this.updateStatus();
    for(const atlas of atlases){
      let copy=this.copies.get(atlas);if(!copy){copy=document.createElement('canvas');this.copies.set(atlas,copy)}
      if(copy.width!==atlas.width||copy.height!==atlas.height){copy.width=atlas.width;copy.height=atlas.height}
      const ct=copy.getContext('2d');ct.globalCompositeOperation='copy';ct.drawImage(atlas,0,0);
    }
    ctx.clearRect(0,0,this.canvas.width,this.canvas.height);
    for(const [d,indices] of tiles){const src=this.copies.get(d.atlas);
      for(const i of indices){const r=this.rects[i];if(r)ctx.drawImage(src,d.x,d.y,sw,sh,...r)}
    }
  }
  panes(){return this.rects.map(([x,y,w,h])=>{const c=document.createElement('canvas');c.width=w;c.height=h;c.getContext('2d').drawImage(this.canvas,x,y,w,h,0,0,w,h);return c})}
  rendered(take){return this.tiles.map((_,i)=>{const s=this.pool.get(this.ids[i]);return s?.state==='ready'&&(!take||!s.view.ready||s.view.ready(take))})}
  physics(){return Array.from(this.pool.values(),s=>({id:s.id,...s.view?.physics?.()}))}
  release(s){s.view?.dispose();s.host.remove()}
  dispose(){this.dead=true;for(const s of this.pool.values())this.release(s);this.pool.clear();this.sources.remove();this.canvas.remove();this.tiles.forEach(b=>b.remove());this.controls.hidden=true;this.picker.onchange=this.camera.onclick=null}
}
