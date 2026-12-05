"""Native-rate playback for new Agent phrases. Source and music share one clock."""
import math
import numpy as np

CLOCK='native-1to1/1'

def source_seconds(t,begin,end,offset):
    # Handles outside the authored interval are built separately by the transition solver.
    return offset+np.clip(np.asarray(t,dtype=float)-begin,0,end-begin)

RETIME_CLOCK='bounded-retime/1'
MIN_RATE,MAX_RATE=.90,1.10
FRAME=1/30
EPS=1e-8


class TempoFitError(ValueError):
    def __init__(self, message, *, phrase, move, start, end, hit, length):
        super().__init__(message)
        self.details = dict(code='motion_does_not_fit', phrase=phrase, move=f'{move:03d}',
                            start=start, end=end, hit=hit, requiredSeconds=round(end-start,6),
                            sourceSeconds=round(length,6), minPlaybackRate=MIN_RATE,
                            maxPlaybackRate=MAX_RATE)


def _leg(t,dt,src,length,join=None,side=None):
    mean=length/dt
    if not MIN_RATE-EPS<=mean<=MAX_RATE+EPS:raise ValueError('局部速率超出 0.90–1.10 倍')
    width=min(.12,dt*.35) if join is not None else 0.
    base=mean
    while width>1e-7:
        base=(length-.5*width*join)/(dt-.5*width)
        if MIN_RATE-EPS<=base<=MAX_RATE+EPS:break
        width*=.5
    if join is not None and width<=1e-7 and abs(mean-join)>EPS:raise ValueError('保卡点时没有安全的平滑速率')
    return dict(t=t,dt=dt,source=src,span=length,base=base,join=join if width>1e-7 else base,
                width=width if width>1e-7 else 0.,side=side)


def plan_retime(begin,hit,end,source_start,source_end,*,source_hit=None,asset_end=None):
    """Plan end-to-end resampling; an explicit source hit is exact, an inferred one may move <=1 frame."""
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (begin,hit,end,source_start,source_end)) or not begin<=hit<=end or not begin<end or not 0<=source_start<source_end:
        raise ValueError('时间锚无效')
    if asset_end is not None and source_end>asset_end+EPS:raise ValueError('时间映射越出素材')
    dt=end-begin;span=source_end-source_start;nominal=source_start+hit-begin
    explicit=source_hit is not None
    if explicit and (type(source_hit) not in (int,float) or not math.isfinite(source_hit)):
        raise ValueError('原片重音锚无效')
    if hit==begin or hit==end:
        pin=source_start if hit==begin else source_end
        if explicit and abs(pin-source_hit)>EPS:raise ValueError('切点与固定原片重音冲突')
        legs=[_leg(begin,dt,source_start,span)]
    else:
        a,b=hit-begin,end-hit
        low=max(source_start+MIN_RATE*a,source_end-MAX_RATE*b)
        high=min(source_start+MAX_RATE*a,source_end-MIN_RATE*b)
        if not explicit:low=max(low,nominal-FRAME);high=min(high,nominal+FRAME)
        # Prefer the original 1:1 sample at the beat. If the source landmark is unknown,
        # allow at most one source frame of drift and record it rather than inventing a landmark.
        if low>high+EPS or (explicit and not low-EPS<=source_hit<=high+EPS):
            raise ValueError('保留重音且限制 ±10% 时，素材时间不够或切点不可达')
        wanted=source_hit if explicit else min(high,max(low,nominal))
        candidates=(wanted,) if explicit else (wanted,*(wanted+(high-wanted)*k for k in (.02,.1,.5,1)),
                                              *(wanted+(low-wanted)*k for k in (.02,.1,.5,1)))
        for pin in candidates:
            if not source_start<pin<source_end:continue
            v0=(pin-source_start)/a;v1=(source_end-pin)/b
            # When one span is pinned exactly at a rate limit, meet it at that limit.
            bound0=min((MIN_RATE,MAX_RATE),key=lambda x:abs(v0-x));bound1=min((MIN_RATE,MAX_RATE),key=lambda x:abs(v1-x))
            j=bound0 if abs(v0-bound0)<EPS else (bound1 if abs(v1-bound1)<EPS else .5*(v0+v1))
            try:
                legs=[_leg(begin,a,source_start,pin-source_start,j,'end'),_leg(hit,b,pin,source_end-pin,j,'start')]
                break
            except ValueError:continue
        else:raise ValueError('保留重音时找不到 ±10% 内连续的速率曲线')
    rates=[v for leg in legs for v in (leg['base'],leg['join'])]
    return dict(legs=legs,sourceStart=source_start,sourceEnd=source_end,sourceHit=pin,
                hitKind='fixed' if explicit else ('boundary' if hit in (begin,end) else 'inferred'),
                sourceHitShift=pin-(source_hit if explicit else nominal),average=span/dt,minRate=min(rates),maxRate=max(rates))


def retime_source_seconds(t,begin,end,offset,plan=None):
    if plan is None:return source_seconds(t,begin,end,offset)
    z=np.asarray(t,dtype=float);out=np.full_like(z,plan['sourceStart'])
    for leg in plan['legs']:
        x=np.clip(z-leg['t'],0,leg['dt']);w=leg['width'];v=leg['base'];j=leg['join'];y=v*x
        if w:
            if leg['side']=='end':
                u=np.clip((x-(leg['dt']-w))/w,0,1)
                y+=(j-v)*w*(u**3-.5*u**4)
            else:
                u=np.clip(x/w,0,1)
                y+=(j-v)*w*(u-u**3+.5*u**4)
        y=np.where(x>=leg['dt'],leg['span'],y)
        out=np.where(z>=leg['t'],leg['source']+y,out)
    return np.clip(out,plan['sourceStart'],plan['sourceEnd'])


def expand(score,cat,bank,*,bounded=False,anchors=None,preview_uniform=(),collect_fit_errors=False):
    """Translate one source in-point into the older renderer's row representation."""
    previous=0.;moves=[];plans=[];fit_errors=[];anchors={} if anchors is None else anchors;by_no={c['no']:c for c in cat}
    for i,row in enumerate(score['moves'],1):
        if not isinstance(row,list) or len(row)!=7:raise ValueError(f'第{i}句必须是7列原速舞句')
        no,end,hit,offset,lead,blend,note=row
        if type(no)!=int or no not in by_no or not all(type(x) in (int,float) and math.isfinite(x) for x in (end,hit,offset,blend)) or not previous<end or not previous<=hit<=end or offset<0 or blend<0 or not isinstance(lead,str) or not isinstance(note,str):raise ValueError(f'第{i}句动作、时间或原片起点无效')
        card=by_no[no];length=(bank[card['id'],card['take']]['frames']-1)/30
        used=end-previous
        plan=None;source_end=offset+used;source_hit=offset+hit-previous
        if length<=0 or offset>=length or source_end>length+EPS:
            message=f'第{i}句 #{no} 需要从原片 {offset:g} 秒取 {used:g} 秒，但素材长 {length:.4f} 秒'
            if not bounded or length<=offset:raise ValueError(message+'。缩短舞句、提前原片起点或换素材。')
            pin=anchors.get(str(i))
            try:plan=plan_retime(previous,hit,end,offset,length,source_hit=pin,asset_end=length)
            except ValueError as exc:
                if i not in preview_uniform:
                    error = TempoFitError(message+'；'+str(exc)+'，应换切点或动作。',
                                          phrase=i,move=no,start=previous,end=end,hit=hit,length=length)
                    if not collect_fit_errors:
                        raise error from exc
                    fit_errors.append(error)
                    previous=end
                    continue
                # Local preview only: drop this phrase's source landmark, not the rate or source bounds.
                leg=_leg(previous,used,offset,length-offset);rate=leg['base'];sample=offset+(hit-previous)*rate
                plan=dict(legs=[leg],sourceStart=offset,sourceEnd=length,sourceHit=sample,hitKind='preview-relaxed',
                          sourceHitShift=sample-(pin if pin is not None else source_hit),
                          average=rate,minRate=rate,maxRate=rate)
            source_end=plan['sourceEnd'];source_hit=plan['sourceHit']
        ratio=lambda t:min(1.,t/length)
        moves.append([no,end,hit,ratio(offset),ratio(source_hit),ratio(source_end),lead,'无',0,blend,note])
        plans.append(plan);previous=end
    if fit_errors:
        first = fit_errors[0]
        if len(fit_errors)>1:
            first.details = {**first.details,'issues':[dict(e.details,message=str(e)) for e in fit_errors]}
            first.args = (f'有 {len(fit_errors)} 句素材放不下；首处：{first}',)
        raise first
    result={**score,'moves':moves}
    if bounded:result['retimePlans']=plans
    return result


def resolve_tempo(answer, catalog):
    """Validate the authored time spans before a score can be accepted."""
    bank = {(c['id'], c['take']): c for c in catalog}
    native = []
    for i, move in enumerate(answer['moves']):
        blend = 0 if not i else round(1 - .5*(move['speed']-1)/9, 2)
        native.append([move['move'], move['end'], move['hit'], 0, move['lead'], blend, move['idea']])
    return expand({'moves': native}, catalog, bank, bounded=True, collect_fit_errors=True)
