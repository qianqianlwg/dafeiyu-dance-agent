"""Nine-cell skeletal motion reference."""
import cv2
import numpy as np
from .rig import posfk
from .storage import sha

FPS=15; SLOT=2; CW,CH=384,320; W,H=CW,CH
# BGR. Same anatomical side from every camera angle.
LEFT=(209,208,111);RIGHT=(113,165,248);CENTER=(223,230,227);BG=(32,29,21)
ARM_L={1,4,7,10,13,16,18,20};ARM_R={2,5,8,11,14,17,19,21}
PARENTS=[-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19]
def text(img,s,at,scale,col,width=1):
    cv2.putText(img,s,at,cv2.FONT_HERSHEY_DUPLEX,scale,col,width,cv2.LINE_AA)
def prepare(c,card):
    path=card['path']
    with np.load(path,allow_pickle=False) as a:
        p=posfk(a['q'])[0]+a['root'][:,None,:]
    n=len(p);fps=card['fps'];assert fps==30 and n==card['frames']
    hit=int(card['hitFrame']);start=max(0,min(hit-30,n-1-60));end=min(start+60,n-1)
    pp=p[start:end+1];x=.94*pp[:,:,0]+.342*pp[:,:,2];y=pp[:,:,1]-.12*pp[:,:,2]
    # One fixed camera for a clip; never follow the hips or normalise each frame.
    sc=min(151.,(CW-44)/max(.1,np.ptp(x)),(CH-76)/max(.1,np.ptp(y)))
    ox=CW/2-(x.min()+x.max())*.5*sc;oy=CH-16+y.min()*sc
    xy=np.rint(np.stack([ox+sc*x,oy-sc*y],axis=-1)).astype(int)
    return (xy,pp,sc,dict(no=c['no'],name=c['title'],take=c['take'],group=c['group'],
            sourceStart=start/fps,sourceEnd=end/fps,sourceDuration=(n-1)/fps,hit=hit/fps,
            sourceSha256=sha(path)))
def render_cell(tile,clip,k):
    xy,pp,sc,meta=clip;fi=k*2
    text(tile,f"#{meta['no']:03d}",(11,25),.83,(174,223,249),2)
    cv2.line(tile,(7,CH-12),(CW-7,CH-12),(74,78,71),1)
    if fi>=len(xy):
        text(tile,'END',(CW//2-20,CH//2+6),.51,(137,146,138));return
    pts=xy[fi];p=pp[fi];depth=-.342*p[:,0]+.94*p[:,2]
    def pt(j):return tuple(map(int,pts[j]))
    torso=np.array([pts[16],pts[17],pts[2],pts[1]],np.int32)
    cv2.fillConvexPoly(tile,cv2.convexHull(torso),(89,101,98),cv2.LINE_AA)
    for j in sorted(range(1,22),key=lambda n:depth[n]):
        if j==15:continue
        col=LEFT if j in ARM_L else RIGHT if j in ARM_R else CENTER
        thickness=5 if j in (4,5,7,8,18,19) else 4
        cv2.line(tile,pt(PARENTS[j]),pt(j),col,thickness,cv2.LINE_AA)
    neck=np.array(pt(12));head=np.array(pt(15));hc=head+(head-neck)*.65
    cv2.circle(tile,tuple(hc.astype(int)),max(5,round(.072*sc)),CENTER,-1,cv2.LINE_AA)
    for j in (20,21,10,11):cv2.circle(tile,pt(j),3,LEFT if j in ARM_L else RIGHT,-1,cv2.LINE_AA)
