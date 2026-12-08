from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
PROJECT = APP.parents[1]
WEB = APP/'web'
AVATAR = PROJECT/'assets/characters/local-vrm/bluefish-vrm/bluefish-vrm.vrm'
TAKE = '20261205T164250Z-b2044486b9'
REPLAY = PROJECT/'assets/runs'/TAKE/'replay.js'


def swap(s, a, b):
    if s.count(a) != 1:
        raise RuntimeError('Preview patch cannot be applied safely: ' + a[:90])
    return s.replace(a, b, 1)

html = (WEB/'audience.html').read_text(encoding='utf-8')
html = swap(html, '</head>', '<link rel="stylesheet" href="/dissolve.css">\n</head>')
html = swap(html, '<script src="/audience.js" defer></script>', '''<div id="dissolve-demo-controls" aria-label="独立预览控制"><strong>大肥鱼 · 图片叠化预览</strong>
<button id="dissolve-open" disabled>开舞</button><button id="dissolve-close" disabled>收舞</button></div>
<script src="/audience.js" defer></script>''')
s = (WEB/'output.js').read_text(encoding='utf-8')
s = swap(s, "preview=new URLSearchParams(location.search).get('preview')==='1'", 'preview=true')
setup = """shutter.className='reef-shutter reef-dissolve';
const art=new Image();art.alt='';art.decoding='async';art.src='/bluefish-dissolve.webp';
shutter.append(art);
const artReady=art.decode().then(()=>true,()=>false);
"""
s = swap(s, "shutter.className='reef-shutter';", setup)
a = s.index("  const enter=direction===")
b = s.index('  shutterAnimation=cover;',a)
s = s[:a] + """  // Alpha only. The image stays fixed and fully opaque at the mode change.
  const fade=(from,to,duration)=>shutter.animate([{opacity:from},{opacity:to}],
    {duration,easing:'ease-in-out',fill:'both'});
  const cover=fade(0,1,360);
""" + s[b:]
s = swap(s, "slide('0%',leave,270,'cubic-bezier(.45,0,.3,1)')", "fade(1,0,390)")
s = swap(s, "requestAnimationFrame(()=>{clearTimeout(timer);resolve();});", "requestAnimationFrame(()=>requestAnimationFrame(()=>{clearTimeout(timer);resolve();}));")
s = swap(s, 'function paint(ms){', '''function paint(ms){
  if (demoStart !== null && take && !closing) {
    remoteClock = Math.min(43,(ms-demoStart)/1000);
    if(remoteClock>=43) void stopDemo();
  }''')
s = swap(s, 'boot();tick();requestAnimationFrame(paint);', '''const openDemo=$('dissolve-open'), closeDemo=$('dissolve-close');
let demoStart=null, demoSerial=0;
async function stopDemo(){
  closeDemo.disabled=true;
  demoStart=null;
  await closeDance();
  openDemo.disabled=!ready;
}
openDemo.onclick=async()=>{
  openDemo.disabled=true;
  await start({id:`demo-${++demoSerial}`,kind:'dance',take_id:'%s',title:'BESTie · Love Options'});
  if(take){demoStart=performance.now();closeDemo.disabled=false;}
  else openDemo.disabled=!ready;
};
closeDemo.onclick=stopDemo;
Promise.all([boot(),artReady]).then(([,ok])=>{if(!ok)banner('叠化图片无法载入');else openDemo.disabled=!ready;});
requestAnimationFrame(paint);''' % TAKE)
paths = {'/'+name: WEB/name for name in [
    'audience.css','audience.js','ui.css','live-stage.bundle.js','mmd-spring-worker.bundle.js',
    'reef-stage.webp','reef-lagoon.webp','reef-amber.webp','reef-light-mint.webp','reef-light-cloud.webp',
    'reef-real-soda.webp','reef-real-mint.webp']}
paths.update({'/dissolve.css':HERE/'dissolve.css', '/bluefish-dissolve.webp':HERE/'bluefish-dissolve.webp', '/avatars/bluefish-vrm.vrm':AVATAR,
    f'/media/dance/{TAKE}/replay.js':REPLAY})
paths.update({'/'+f.name:f for f in WEB.glob('live-stage-*.js') if re.fullmatch('live-stage-[A-Z0-9]{8}\\.js',f.name)})
for file in (AVATAR,REPLAY,HERE/'bluefish-dissolve.webp'):
    if not file.is_file(): raise FileNotFoundError(file)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/':
            self.send_response(302); self.send_header('Location','/audience?preview=1&background=mint-real'); self.end_headers(); return
        if path == '/audience': return self.body(html.encode(), 'text/html; charset=utf-8')
        if path == '/output.js': return self.body(s.encode(), 'text/javascript; charset=utf-8')
        if path == '/api/session':
            return self.body(json.dumps({'avatars':{'001':{'asset':'bluefish-vrm','renderer':'vrm', 'name':'蓝色大肥鱼','live':True, 'credit':'模型：水原镜 · 非商业'}}}).encode(), 'application/json')
        if path == f'/media/dance/{TAKE}/lyrics': return self.body(b'{"lines":[]}', 'application/json')
        if path in paths and paths[path].is_file():
            f=paths[path]; return self.body(f.read_bytes(), mimetypes.guess_type(f)[0] or 'application/octet-stream')
        self.send_error(404)
    def body(self,data,typ):
        self.send_response(200); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self,*args): pass

if __name__=='__main__':
    port=int(sys.argv[1]) if len(sys.argv)>1 else 18823
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
        print(f'Isolated silent preview listening on {port}',flush=True)
        server.serve_forever()
