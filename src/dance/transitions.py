"""Continuity operations on the playback clock, independent of the movement choices."""
import numpy as np
from scipy.spatial.transform import Rotation as R

def overlap(phrases):
    widths=[0.]
    for left,right in zip(phrases,phrases[1:]):
        boundary=right['start']; requested=right['blend']
        if requested<=0:widths.append(0.);continue
        # A little anticipation/settling around the commanded fade, never across an authored hit or hold.
        room=[left['end']-left['start'],right['end']-right['start'],
              boundary-left['t']-.5*left['holdSeconds'],right['t']-boundary-.5*right['holdSeconds']]
        widths.append(max(requested,min(.49,requested+.23,1.72*min(room))))
    return widths

def safe_windows(phrases,*,guard=1/30):
    """Pre/post overlap per cut, clipped to the safe time on each side of marked hits."""
    windows=[(0.,0.)]
    for left,right in zip(phrases,phrases[1:]):
        cut=right['start'];requested=right['blend']
        if requested<=0:windows.append((0.,0.));continue
        before=max(0.,min(cut-left['start'],cut-left['t']-.5*left['holdSeconds']-guard))
        after=max(0.,min(right['end']-cut,right['t']-cut-.5*right['holdSeconds']-guard))
        width=min(requested,before+after)
        pre=min(before,max(width*.5,width-after));post=min(after,width-pre)
        windows.append((pre,post))
    return windows


def check_cut(cut,pre,post,old_pose,new_pose,old_root,new_root,old_feet,new_feet):
    """A conservative diagnostic, not an automatic synthetic step or visual pass."""
    def support(feet):
        return int(np.argmin(feet[:,1])) if abs(feet[0,1]-feet[1,1])>.035 else None
    a,b=support(old_feet),support(new_feet)
    rotation=R.from_quat(old_pose[0]).inv()*R.from_quat(new_pose[0])
    facing=float(np.rad2deg(rotation.magnitude()));height=abs(float(new_root[1]-old_root[1]));reasons=[]
    if height>.20:reasons.append('骨盆落差较大，检查是否需要真实起身或下沉')
    if facing>115:reasons.append('根关节转向差较大，检查转身素材')
    if a is not None and b is not None and a!=b:reasons.append('切点疑似不同支撑脚，检查换重')
    if pre+post<1/30:reasons.append('保护重音后不足一帧混合时间')
    return dict(time=cut,pre=pre,post=post,pelvisHeightGap=height,rootAngleGap=facing,
                oldSupport=a,newSupport=b,flags=reasons)


def handles(t,a,b,q,p,clear):
    # The old sampler clamped both clips outside their nominal range, crossfading two held poses.
    # Continue the endpoint velocity briefly; do not fetch frames outside Gemini's selected excerpt.
    for edge,sgn in ((a,1),(b,-1)):
        ds=(t-edge)*sgn;ext=np.flatnonzero(ds < -1e-7)
        if not len(ext):continue
        inner=np.flatnonzero(ds>=.04)
        if not len(inner):continue
        j=inner[np.argmin(ds[inner])];k=ext[np.argmax(ds[ext])]
        delta=R.from_quat(q[k]).inv()*R.from_quat(q[j])
        vec=delta.as_rotvec()/ds[j]
        # Damping only affects extrapolation outside the phrase. A fast wrist cannot be flung out of frame.
        offset=-.083*(-np.expm1(ds[ext]/.083))
        q[ext]=(R.from_quat(np.tile(q[k],(len(ext),1)))*
                R.from_rotvec((offset[:,None,None]*vec[None]).reshape(-1,3))).as_quat().reshape(len(ext),-1,4)
        p[ext]=p[k]+offset[:,None]*(p[j]-p[k])/ds[j]
        clear[ext]=np.maximum(0.,clear[k]+offset*(clear[j]-clear[k])/ds[j])

def align_pelvis(previous,new,feet_delta):
    # Pin compatible supports. If feet disagree, don't move the incoming pelvis a whole stride
    # simply to superimpose the ankles of two unrelated people.
    center=previous-new;residual=feet_delta-center
    return center+residual*min(1.,.055/max(float(np.linalg.norm(residual)),1e-9))


from .rig import quatnorm, bottom, rest, heading

def standing_outro(q,root,seconds):
 # Target the rig's lowered-arm bind stance. Keep where the dance ended and its facing.
 frames=round(seconds*30)
 u=np.arange(1,frames+1)/frames
 w=u**3*(10-15*u+6*u*u)
 target=rest.copy();target[0]=R.from_euler('y',heading(q[0])).as_matrix()@target[0]
 start=R.from_quat(q);delta=(start.inv()*R.from_matrix(target)).as_rotvec()
 tail=(R.from_quat(np.tile(q,(frames,1)))*R.from_rotvec((w[:,None,None]*delta[None]).reshape(-1,3))).as_quat().reshape(frames,22,4)
 trans=np.repeat(root[None],frames,axis=0)
 clearance=max(0.,float(bottom(q[None])[0]+root[1]))
 trans[:,1]=(1-w)*clearance-bottom(tail)
 return tail,trans

def blend_joints(old,new,w,clock,hit):
 # Independently choosing the short arc for each video frame flips the elbow
 # to the opposite side when the two tracks cross 180 degrees in a fade.
 # Keep the original blend except for the joints that actually cross there.
 dot=(old*new).sum(-1);out=quatnorm((1-w[:,None,None])*old+w[:,None,None]*new*np.where(dot<0,-1,1)[:,:,None])
 for side in (clock<=hit,clock>hit):
  ix=np.flatnonzero(side&(w>0)&(w<1))
  if len(ix)<2:continue
  x,y=old[ix].copy(),new[ix].copy()
  for k in range(1,len(ix)):
   for track in (x,y):track[k]*=np.where((track[k]*track[k-1]).sum(-1)<0,-1,1)[:,None]
  d=(x*y).sum(-1);j=np.flatnonzero((d.min(0)<0)&(d.max(0)>=0))
  if not len(j):continue
  y=y[:,j]*np.where(d[np.argmin(abs(w[ix]-.5)),j]<0,-1,1)[None,:,None];x=x[:,j]
  X=R.from_quat(x.reshape(-1,4));rel=(X.inv()*R.from_quat(y.reshape(-1,4))).as_quat().reshape(y.shape)
  mag=np.linalg.norm(rel[:,:,:3],axis=-1);half=np.arctan2(mag,rel[:,:,3])
  vec=rel[:,:,:3]*(2*half*w[ix,None]/np.maximum(mag,1e-12))[:,:,None]
  out[np.ix_(ix,j)]=(X*R.from_rotvec(vec.reshape(-1,3))).as_quat().reshape(x.shape)
 return out
