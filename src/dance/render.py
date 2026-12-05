"""Turn an accepted score into the original Studio20 replay format, locally."""
import numpy as np

from .rig import adapt, bottom, posfk, quatnorm, sample
from .transitions import align_pelvis, blend_joints, check_cut, handles, safe_windows, standing_outro
from .native_tempo import expand, retime_source_seconds
from .storage import dump

FPS = 30


def render(folder, answer, catalog, duration):
    by_no = {c['no']: c for c in catalog}
    bank = {(c['id'], c['take']): c for c in catalog}
    native = []
    for i, move in enumerate(answer['moves']):
        blend = 0 if not i else round(1 - .5*(move['speed']-1)/9, 2)
        native.append([move['move'], move['end'], move['hit'], 0, move['lead'], blend, move['idea']])
    resolved = expand({'moves': native}, catalog, bank, bounded=True)
    phrases = []
    start = 0.
    for row, m, retime in zip(resolved['moves'], answer['moves'], resolved['retimePlans']):
        no,end,hit,a,h,b,lead,hold,hold_secs,blend,idea = row
        c = by_no[no]
        length = c['seconds']
        phrases.append(dict(start=start, end=end, t=hit, at=f'ai{len(phrases)+1}', no=no, id=c['id'], take=c['take'],
                            title=m['name'], libraryTitle=c['title'], scope=c['scope'], group=c['group'], event=lead,
                            hold=hold, holdSeconds=hold_secs, blend=blend, fromFrac=a, hitFrac=h, toFrac=b,
                            sourceStart=a*length, sourceEnd=b*length, sourceHit=h*length, sourceRecord=c['source'].get('record',''),
                            display=f"{lead} / {m['name']}", cue=idea, idea=idea, sound=m['sound'], speed=m['speed'],
                            retimePlan=retime, status='played'))
        start = end
    ts = np.arange(duration*FPS+1)/FPS
    q = np.zeros((len(ts),22,4)); q[:,:,3] = 1
    root = np.zeros((len(ts),3)); filled = np.zeros(len(ts), bool)
    windows = safe_windows(phrases)
    cuts = []
    for i,x in enumerate(phrases):
        start,end = x['start'],x['end']
        pre,post = windows[i]
        x.update(blendBefore=pre, blendAfter=post, actualBlend=pre+post)
        leave = windows[i+1][1] if i+1<len(phrases) else 0.
        indices = np.flatnonzero((ts >= start-pre-1e-5) & (ts <= end+leave+1e-5))
        t = ts[indices]; mid = int(np.argmin(abs(t-start)))
        c = by_no[x['no']]
        with np.load(c['path'], allow_pickle=False) as z:
            clip = z['q'].copy(); hips = z['root'].astype(float)
        for k in range(1,len(clip)):
            clip[k] *= np.where((clip[k]*clip[k-1]).sum(-1)<0,-1,1)[:,None]
        source_time = retime_source_seconds(t,start,end,x['sourceStart'],x['retimePlan'])
        pose = quatnorm(sample(clip,source_time)); nr = sample(hips,source_time).copy()
        clear = np.interp(source_time,np.arange(len(clip))/FPS,bottom(clip)+hips[:,1])
        handles(t,start,end,pose,nr,clear)
        if i:
            old_idx = indices[mid]
            if not filled[old_idx]:
                old_idx = np.flatnonzero(filled[:old_idx])[-1]
            old_q,old_r = q[old_idx],root[old_idx]
            old_feet = posfk(old_q[None])[0][0,[7,8]]+old_r
            new_feet = posfk(pose[mid,None])[0][0,[7,8]]+nr[mid]
            side = np.argmin(old_feet[:,1]+new_feet[:,1])
            shift = old_feet[side,[0,2]]-new_feet[side,[0,2]]
            target = nr[mid].copy(); target[1] = clear[mid]-bottom(pose[mid:mid+1])[0]
            cuts.append(check_cut(start,pre,post,old_q,pose[mid],old_r,target,old_feet,new_feet))
            nr[:,[0,2]] += align_pelvis(old_r[[0,2]],nr[mid,[0,2]],shift)
        else:
            nr[:,[0,2]] -= nr[0,[0,2]]
        old, hips = q[indices].copy(), root[indices].copy()
        overlap = np.flatnonzero(filled[indices]); w = np.ones(len(indices))
        if len(overlap):
            v = np.clip((t[overlap]-start+pre)/(pre+post),0,1) if pre+post>1e-9 else np.ones(len(overlap))
            w[overlap] = v**3*(10-15*v+6*v*v)
            clear[overlap] = (1-w[overlap])*(bottom(old[overlap])+hips[overlap,1])+w[overlap]*clear[overlap]
        q[indices] = blend_joints(old,pose,w,t,end+1)
        root[indices] = (1-w[:,None])*hips+w[:,None]*nr
        root[indices,1] = clear-bottom(q[indices]); filled[indices] = True
    if not filled.all():
        raise ValueError('舞谱包含未覆盖的画面帧')
    tq,tr = standing_outro(q[-1],root[-1],1)
    plan = {'seconds': [dict(t=i,start=i,end=i+1,sound=x['sound'],idea=x['idea'])
                        for i in range(duration) for x in phrases if x['start']<=i+.5<x['end']]}
    direction = dict(strategy='dance-one-call/1', style=answer['style'], duration=duration, playbackDuration=duration+1,
                     standingOutro=dict(start=duration,end=duration+1,title='回到自然站姿'), musicPlan=plan,
                     anchors={p['at']:p['t'] for p in phrases}, movePlayback=phrases,
                     moves=[{k:p[k] for k in ('id','take','at','t')} for p in phrases],
                     cues=[dict(t=p['t'],at=p['at'],watch=p['display'],sound=p['sound'],idea=p['idea']) for p in phrases],
                     arms=[],feet=[],torso=[],accents=[],executionScore={'moves': resolved['moves'],'layers': []})
    dump(folder/'model-score.json', {'moves':native, 'style':answer['style']})
    dump(folder/'execution-score.json', direction['executionScore'])
    dump(folder/'phrases.json', phrases); dump(folder/'direction.json', direction); dump(folder/'music-plan.json', plan)
    dump(folder/'cut-checks.json', cuts)
    adapt(folder, {'q':np.concatenate((q,tq)), 'root':np.concatenate((root,tr))})
    return len(phrases)

