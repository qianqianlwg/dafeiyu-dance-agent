export function unpack(raw){
  if(raw?.format!=='stage-replay/1'||!raw.source)throw Error('舞谱版本不受支持');
  const m=raw.source,buf=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer;
  const h={...m,q:new Int16Array(buf(m.q)),p:new Int32Array(buf(m.root)),follow:[]};
  if(!Number.isInteger(h.n)||h.n<1||h.n>10000||h.q.length!==h.n*88||h.p.length!==h.n*3)throw Error('舞谱尺寸无效');
  for(let i=0;i<h.n;i++){
    let x=0,z=0,sum=0;
    for(let a=-15;a<=15;a++){const j=Math.max(0,Math.min(h.n-1,i+a)),w=Math.exp(-a*a/98);x+=h.p[3*j]*w;z+=h.p[3*j+2]*w;sum+=w}
    h.follow.push([x/sum/1000,z/sum/1000]);
  }
  return {h};
}
