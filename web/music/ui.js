'use strict';
const form=document.querySelector('#search'), status=document.querySelector('#status'), results=document.querySelector('#results');
const json=async (url)=>{
  const r=await fetch(url,{cache:'no-store'});
  const data=await r.json();
  if(!r.ok)throw Error(data.detail||`HTTP ${r.status}`);
  return data;
};
form.addEventListener('submit', async (ev)=>{
  ev.preventDefault();
  const q=new FormData(form).get('q').trim();
  if(!q)return;
  const submit=form.querySelector('button');submit.disabled=true;
  results.replaceChildren();status.textContent='正在搜索…';
  try{
    const {tracks}=await json('/music/results?'+new URLSearchParams({q,type:'song'}));
    status.textContent=tracks.length?`找到 ${tracks.length} 个候选`:'未找到歌曲';
    for(const song of tracks){
      const row=document.createElement('li'),desc=document.createElement('span'),title=document.createElement('strong'),info=document.createElement('small'), btn=document.createElement('button');
      title.textContent=song.name;info.textContent=[song.artist,song.album,song.source,song.lyric_detail].filter(Boolean).join(' · ');desc.append(title,info);
      btn.textContent='下载原曲和歌词';btn.onclick=async()=>{
        btn.disabled=true;status.textContent='正在复查歌词和原曲…';
        const fields=['source','id','name','artist','album','duration','extra'];
        const params=new URLSearchParams(fields.filter(key=>song[key]).map(key=>[key,song[key]]));
        try{
          const response=await fetch('/music/package?'+params,{cache:'no-store'});
          if(!response.ok){
            const data=await response.json();throw Error(data.detail||`HTTP ${response.status}`);
          }
          if(!response.headers.get('content-type')?.startsWith('application/zip'))throw Error('未收到原曲和歌词压缩包');
          const blob=await response.blob();
          const encoded=/filename\*=UTF-8''([^;]+)/i.exec(response.headers.get('content-disposition')||'');
          const name=encoded?decodeURIComponent(encoded[1]):'原曲和歌词.zip';
          const url=URL.createObjectURL(blob),a=document.createElement('a');
          a.href=url;a.download=name;document.body.append(a);a.click();a.remove();
          setTimeout(()=>URL.revokeObjectURL(url),30000);
          status.textContent=`${song.name}：已打包原曲和同步歌词。`;
        }catch(e){status.textContent=`${song.name}：${e.message}`;}
        finally{btn.disabled=false;}
      };
      row.append(desc,btn);results.append(row);
    }
  }catch(e){status.textContent=e.message;}
  finally{submit.disabled=false;}
});
