// The archive is the input to the renderer. Only use playback metadata to locate its rows.
window.ScoreArrays=(()=>{
 const files=new Map(), finite=Number.isFinite;
 function read(id){
  if(files.has(id))return files.get(id);
  const dir='runs/'+encodeURIComponent(id)+'/';
  const loading=location.protocol==='file:'?new Promise((resolve,reject)=>{
   const s=document.createElement('script');s.src=dir+'archived-arrays.js';
   s.onload=()=>{s.remove();const v=window.STUDIO_SCORE_ARRAYS?.[id];v?resolve(v):reject(Error('missing'))};s.onerror=()=>{s.remove();reject(Error('missing'))};document.head.append(s)
  }):fetch(dir+'model-score.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(String(r.status));return r.json()});
  const file=loading.catch(e=>{files.delete(id);throw e});files.set(id,file);return file;
 }
 function find(score,r,layer){
  const list=score?.[layer?'layers':'moves'];
  return !Array.isArray(list)?undefined:list.find(a=>Array.isArray(a)&&a[0]===r.no&&(layer?
   a[1]===r.start&&a[2]===r.end&&a[3]===r.side:a[1]===r.end&&a[2]===r.t)||!layer&&!Array.isArray(a)&&a?.move===r.no&&a.end===r.end&&a.hit===r.t);
 }
 function format(a){return Array.isArray(a)?'['+a.map(v=>JSON.stringify(v)).join(', ')+']':JSON.stringify(a)}
 function content(box,a){
  const code=document.createElement('code');code.className='sourceArray';if(!Array.isArray(a)){code.textContent=format(a);box.append(code);return}code.append('[');a.forEach((value,index)=>{
   if(index)code.append(', ');const span=document.createElement('span');span.className=finite(value)?'arrayNum':'arrayStr';span.textContent=JSON.stringify(value);code.append(span)
  });code.append(']');box.append(code);
 }
 return {read,find,format,content};
})();
