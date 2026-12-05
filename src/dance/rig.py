"""Studio Lin bind rig and packed replay format migrated from Studio20."""
import struct,json,numpy as np
from scipy.spatial.transform import Rotation as R
from .storage import ASSETS, atomic, dump, read

def loadglb(f):
 x=f.read_bytes();n=struct.unpack_from('<I',x,12)[0];return json.loads(x[20:20+n]),x[28+n:]
G,raw=loadglb(ASSETS/'characters/rig.glb')
names=['Hips','LeftUpLeg','RightUpLeg','Spine','LeftLeg','RightLeg','Spine1','LeftFoot','RightFoot','Spine2','LeftToeBase','RightToeBase','Neck','LeftShoulder','RightShoulder','Head','LeftArm','RightArm','LeftForeArm','RightForeArm','LeftHand','RightHand']
smplpar=np.array([-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19]); nodes=[next(i for i,n in enumerate(G['nodes']) if n['name']=='mixamorig:'+k) for k in names]
parents={c:i for i,n in enumerate(G['nodes']) for c in n.get('children',[])};par=np.array([nodes.index(parents[i]) if parents[i] in nodes else -1 for i in nodes])
def depth(j):return 0 if par[j]<0 else 1+depth(par[j])
order=sorted(range(len(par)),key=depth)
off=np.array([G['nodes'][i]['translation'] for i in nodes]);rest=np.array([R.from_quat(G['nodes'][i]['rotation']).as_matrix() for i in nodes]);bind=rest.copy();neutral=off.copy()
for i in order:
 p=par[i]
 if p>=0:neutral[i]=neutral[p]+bind[p]@off[i];bind[i]=bind[p]@rest[i]
# The avatar's bind pose has lowered arms. Calibrate each segment against the SMPL T pose
# in world space; copying Euler rotations would leave the wrists near the waist.
canonical=bind.copy()
for j,child in [(1,4),(2,5),(4,7),(5,8),(16,18),(17,19),(18,20),(19,21)]:
 v=neutral[child]-neutral[j];v/=np.linalg.norm(v);wanted=np.array([1 if j%2==0 else -1,0,0]) if j>=16 else np.array([0,-1,0]);axis=np.cross(v,wanted)
 rot=R.from_rotvec(axis/(np.linalg.norm(axis)+1e-10)*np.arccos(np.clip(v@wanted,-1,1))).as_matrix();canonical[j]=rot@bind[j]
 if child in (20,21):canonical[child]=rot@bind[child]
def smplworld(local,target=False):
 m=local.copy()
 for j in (order if target else range(22)):
  p=(par if target else smplpar)[j]
  if p>=0:m[:,j]=m[:,p]@local[:,j]
 return m
def retarget(local):
 glob=smplworld(local)@canonical;loc=glob.copy();pos=np.zeros((len(loc),22,3))
 for j in order:
  p=par[j]
  if p>=0:loc[:,j]=np.swapaxes(glob[:,p],1,2)@glob[:,j];pos[:,j]=pos[:,p]+glob[:,p]@off[j]
 return R.from_matrix(loc.reshape(-1,3,3)).as_quat().reshape(-1,22,4),pos,glob
def access(i):
 a=G['accessors'][i];b=G['bufferViews'][a['bufferView']];dt={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']];cols={'VEC3':3,'VEC4':4}[a['type']]
 return np.ndarray((a['count'],cols),dtype=dt,buffer=raw,offset=b.get('byteOffset',0)+a.get('byteOffset',0),strides=(b.get('byteStride',np.dtype(dt).itemsize*cols),np.dtype(dt).itemsize))
def probes():
 vs=[];weights=[];sj=G['skins'][0]['joints'];mapped=[]
 for j in sj:
  while j not in nodes:j=parents[j]
  mapped.append(nodes.index(j))
 for id in [80,83,86]:
  pr=G['meshes'][G['nodes'][id]['mesh']]['primitives'][0]['attributes']
  v=access(pr['POSITION']);w=access(pr['WEIGHTS_0']).astype(float);w/=w.sum(1,keepdims=True).clip(1e-8);js=np.array(mapped)[access(pr['JOINTS_0'])]
  iw=np.zeros((len(v),22));np.add.at(iw,(np.arange(len(v))[:,None],js),w)
  # Support candidates on soles, bent knees, fingers and head. Keep extremal points in bone-local space.
  cand=(v[:,1]<.18)|((v[:,1]>.39)&(v[:,1]<.58)) if id==83 else np.ones(len(v),bool)
  sel=set()
  for j in set(np.argmax(iw[cand],axis=1)):
   idx=np.flatnonzero(cand&(np.argmax(iw,axis=1)==j))
   dirs=np.array([(x,y,z) for x in [-1,0,1] for y in [-1,0,1] for z in [-1,0,1] if x or y or z]);sel.update(idx[np.argmax(v[idx]@dirs.T,axis=0)])
  idx=sorted(sel);vs.extend(v[idx]);weights.extend(iw[idx])
 vs=np.array(vs);weights=np.array(weights);out=[]
 for j in range(22):
  ix=np.flatnonzero(weights[:,j]>1e-7)
  if len(ix):out.append((j,ix,(vs[ix]-neutral[j])@bind[j],weights[ix,j]))
 return len(vs),out
_np,_probe=probes()
def sole(p,g):
 vals=np.zeros((len(p),_np))
 for j,ix,local,w in _probe:vals[:,ix]+=(g[:,j,1,:]@local.T+p[:,j,1,None])*w
 return vals.min(1)
def packed(q,root):
 import base64
 for j in range(1,len(q)):q[j]*=np.where(np.sum(q[j]*q[j-1],axis=-1)<0,-1,1)[:,None]
 b64=lambda a:base64.b64encode(a.tobytes()).decode()
 return {'fps':30,'n':len(q),'q':b64(np.rint(q*32767).astype('<i2')),'root':b64(np.rint(root*1000).astype('<i4'))}

def quatnorm(x):return x/np.linalg.norm(x,axis=-1,keepdims=True).clip(1e-9)
def sample(x,u):
 idx=np.clip(u*30,0,len(x)-1);i=idx.astype(int);f=(idx-i).reshape((-1,)+(1,)*(x.ndim-1));return x[i]*(1-f)+x[np.minimum(i+1,len(x)-1)]*f
def heading(q):
 v=R.from_quat(q).as_matrix()@bind[0].T@np.array([0.,0,1]);return np.arctan2(v[...,0],v[...,2])
def herm(a):return a*a*(3-2*a)
def turn(q,p,y):
 rot=R.from_euler('y',y);q=q.copy();q[:,0]=(rot*R.from_quat(q[:,0])).as_quat();return q,rot.apply(p)
def posfk(q):
 g=smplworld(R.from_quat(q.reshape(-1,4)).as_matrix().reshape(-1,22,3,3),target=True);p=np.zeros((len(q),22,3))
 for j in order:
  a=par[j]
  if a>=0:p[:,j]=p[:,a]+g[:,a]@off[j]
 return p,g
def bottom(q):
 p,g=posfk(q);return sole(p,g)

def pack_score_arrays(r):
 p=r/'model-score.json'
 if not p.is_file():return
 s=read(p);data={k:s[k] for k in ('moves','layers') if k in s}
 atomic(r/'archived-arrays.js','window.STUDIO_SCORE_ARRAYS=window.STUDIO_SCORE_ARRAYS||{};window.STUDIO_SCORE_ARRAYS['+json.dumps(r.name)+']='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';')

def adapt(r,z):
 pack_score_arrays(r)
 q=z['q'].copy();root=z['root'];n=len(q);p,g=posfk(q)
 js=[0,9,15,16,18,20,1,4,7,10,17,19,21,2,5,8,11];globalrot=g[:,js]@bind[js].transpose(0,2,1)
 # The rigid robots use hanging arms at rest. Align each -Y axis to its
 # corresponding neutral avatar limb so its elbow and hand follow the dancer.
 for ix,j,child in [(3,16,18),(4,18,20),(10,17,19),(11,19,21),(6,1,4),(7,4,7),(13,2,5),(14,5,8)]:
  aim=neutral[child]-neutral[j];aim/=np.linalg.norm(aim);v=np.cross([0,-1,0],aim);cal=R.from_rotvec(v/(np.linalg.norm(v)+1e-10)*np.arccos(np.clip(-aim[1],-1,1))).as_matrix();globalrot[:,ix]=globalrot[:,ix]@cal
 for ix,prev in [(5,4),(12,11)]:globalrot[:,ix]=globalrot[:,ix]@(bind[js[prev]]@g[0,js[prev]].T@globalrot[0,prev])
 robot=R.from_matrix(globalrot.reshape(-1,3,3)).as_quat().reshape(n,17,4)
 rz=np.c_[root[:,0]*1.69,np.maximum(0,bottom(q)+root[:,1]-.004)*1.69,root[:,2]*1.69]
 motion=packed(q,root);rob=packed(robot,rz);motion.update(duration=(n-1)/30)
 v=dict(format='stage-replay/1',rig='Lin',bones=names,source=motion,robot=rob,direction=read(r/'direction.json'))
 dump(r/'motion.json',dict(source=motion,robot=rob,bones=names,format=v['format']))
 atomic(r/'replay.js','window.STUDIO_TAKES=window.STUDIO_TAKES||{};window.STUDIO_TAKES['+json.dumps(r.name)+']='+json.dumps(v,ensure_ascii=False,separators=(',',':'))+';')
