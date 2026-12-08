"""One response schema and one set of natural-language instructions for both entry points."""
from itertools import groupby
import math
import re
from string import Template

SELECTION_TYPES = {'heard':'boolean','start':'integer','end':'integer'}
SCORE_TYPES = {'style':'string','moves':'array'}
MIN_SEGMENT_SECONDS = 30
MAX_SEGMENT_SECONDS = 60
FIRST_CLIMAX_FIELDS = ('climaxStart','climaxEnd','selectionReason')
FIRST_CLIMAX_RULE = (
    '从原曲开头按顺序找第一段完整、明显的高潮，不选全曲最响的峰值，也不跳到后来重复或升调的副歌。'
    '高潮是一段持续的抬升，要有进入和收束；结合人声、伴奏、节奏和重复结构判断，别把孤立重拍或每个副歌都算高潮。'
    '从高潮开始前10–20秒起步，到高潮结束后10–20秒结束，两边优先约15秒，再就近选完整乐句的整秒切点。'
    '总长30–60整秒，原曲 start/end 都是整秒。若只放不下前后留量，先缩短留量，保留第一段高潮。若高潮本身跨过60秒，或没有任何60秒整秒区间能完整容纳它，就围绕它的入口选段，至少包括入口和后续高潮主体，并解释为何不能完整容纳；不把它改报成别的高潮。'
    '若全曲没有可辨认的完整高潮，按第一个有清楚起伏的完整乐段取段，并说明证据不足，不编造高潮。'
)

MOVE_TYPES = {'move':'string','end':'number','hit':'number','lead':'string',
              'speed':'integer','name':'string','sound':'string','idea':'string'}


_PROMPT_PUNCT = str.maketrans({
    '，': ',', '、': ',', '。': '.', '；': ';', '：': ':',
    '！': '!', '？': '?', '（': '(', '）': ')',
    '【': None, '】': None, '［': '[', '］': ']',
    '–': '-', '—': '-', '－': '-', '　': ' ',
})


def prompt_punctuation(text):
    # Keep the clause boundary without sending a decorative card separator.
    text = re.sub(r'([.!?。！？])?[ \t]*[|｜]+[ \t]*',
                  lambda m: (m[1] or '.') + ' ', text)
    return text.translate(_PROMPT_PUNCT)


def object_of(fields, required):
    return dict(type='object',properties=fields,required=list(required))


def schema(auto, prompt):
    fields = prompt['fields']
    out = {k:dict(type=t,description=prompt_punctuation(fields['selection'][k]))
           for k,t in SELECTION_TYPES.items()} if auto else {}
    row = {k:dict(type=t,description=prompt_punctuation(fields['move'][k])) for k,t in MOVE_TYPES.items()}
    row['speed'].update(minimum=1,maximum=10)
    out.update({k:dict(type=t,description=prompt_punctuation(fields['score'][k]+(fields['no_audio'][k] if auto else '')))
                for k,t in SCORE_TYPES.items()})
    out['moves']['items'] = object_of(row, ('move','end','hit'))
    return object_of(out, (*SELECTION_TYPES,'moves') if auto else ('moves',))


def move_code(no):
    return f'{no:03d}'


SCORE_FRAME = 1/30
TIME_EPS = 1e-8
DEFAULT_SPEED = 5
DISPLAY_FIELDS = ('lead','name','sound','idea')


def display_text(value, limit):
    return ' '.join(value.split())[:limit] if isinstance(value,str) else ''


def finite_seconds(value):
    return type(value) in (int,float) and -math.inf < value < math.inf


def normalized_speed(value):
    if isinstance(value,str) and re.fullmatch(r'[0-9]{1,2}(?:\.0+)?',value.strip()):
        value = int(value.strip().split('.')[0])
    if type(value) in (int,float) and 1<=value<=10 and int(value)==value:
        return int(value)
    return None


def decode_model_score(answer, catalog, *, manual=None, warnings=None, selection_flag='heard', first_climax=False):
    """Normalize the model output before the existing playback safety checks."""
    if isinstance(answer,dict) and answer.get('heard') is False:
        raise ValueError('模型报告未听到原曲（heard=false），没有可用舞谱')
    if not isinstance(answer,dict) or not isinstance(answer.get('moves'),list):
        raise ValueError('没有返回符合约定的舞谱 JSON')
    allowed = {c['no']:c for c in catalog}
    style = display_text(answer.get('style'),100) or '未标注舞风'
    result = {'style':style,'moves':[]}
    if manual is not None:
        target = manual[1]
    else:
        start,end = (answer.get(k) for k in ('start','end'))
        target = end-start if type(start) is int and type(end) is int else None
        result.update({selection_flag:answer.get(selection_flag)},start=start,end=end,duration=target)
        if first_climax:
            result.update(climaxStart=answer.get('climaxStart'),climaxEnd=answer.get('climaxEnd'),
                          selectionReason=display_text(answer.get('selectionReason'),500))
    rows = result['moves']; previous = 0.; frame_fixes = 0; default_speeds = 0
    for i,row in enumerate(answer['moves'],1):
        code = row.get('move') if isinstance(row,dict) else None
        if isinstance(code,str) and re.fullmatch(r'[0-9]{1,32}',code.strip()):
            code = int(code.strip())
        if type(code) is not int or code not in allowed:
            raise ValueError(f'第 {i} 句不在本次已审动作池')
        end,hit = row.get('end'),row.get('hit')
        if (i==len(answer['moves']) and finite_seconds(end) and finite_seconds(target)
                and end>previous and abs(end-target)<=SCORE_FRAME+TIME_EPS and end!=target):
            end = target
            frame_fixes += 1
        if (finite_seconds(end) and finite_seconds(hit) and end>previous and not previous<=hit<=end):
            clamp = max(previous,min(end,hit))
            if abs(clamp-hit)<=SCORE_FRAME+TIME_EPS:
                hit = clamp
                frame_fixes += 1
        speed = normalized_speed(row.get('speed'))
        if speed is None:
            speed = DEFAULT_SPEED
            default_speeds += 1
        display = {k:display_text(row.get(k),500) for k in DISPLAY_FIELDS}
        display['name'] = display['name'] or display_text(allowed[code].get('title'),500) or f'动作 {move_code(code)}'
        rows.append(dict(move=code,end=end,hit=hit,speed=speed,**display))
        if finite_seconds(end):
            previous = end
    if warnings is not None:
        if frame_fixes:
            warnings.append(f'已对齐 {frame_fixes} 处一帧以内的时间偏差')
        if default_speeds:
            warnings.append(f'{default_speeds} 句未提供有效速度评分，blend 按默认速度 {DEFAULT_SPEED} 计算')
    return result


def description(text, arm):
    if arm == 'v1':
        regex = r'^(?:[小中大]幅度\s*·\s*)?整体[慢中快]速(?:[，,]\s*)?|^[小中大]幅度(?=[，,]|$)[，,]?'
        text = '｜'.join(t for p in text.split('｜') if (t := re.sub(regex,'',p.strip()).strip()))
    else:
        text = re.sub(r'(^|[。！？；]\s*)[小中大]幅度(?:[，,][^。！？；]*)?(?:[。！？；]|$)',r'\1',text)
        text = re.sub(r'(^|[。！？；]\s*)整体[慢中快]速(?:[，,]\s*|[。！？；]|$)',r'\1',text)
    return re.sub(r'^([^｜]+)｜\s*\d+(?:\.\d+)?\s*秒(?:[。.]?\s*｜?)',r'\1｜',text,count=1).strip('｜ ')


def compact_v1(text):
    """Use the main action and pose fields of recognized short cards."""
    fields = text.split('｜')
    if len(fields) not in (3,4) or not all(fields) or not fields[-1].startswith('起'):
        return text
    main, poses = fields[-2:]
    # Keep a standalone cue unless its exact content is already conveyed in the main action.
    cue = fields[1] if len(fields) == 4 else ''
    if cue == '双腕靠近时短促' and '双腕短促靠近' in main:
        cue = ''
    main = main.replace('身体向左侧移并回到原位','向左侧移后回位')
    poses = poses.replace('起止姿态相同：','起收均为：')
    return '｜'.join(part for part in (main,poses,cue) if part)


def prompt_blocks(catalog, arm, *, full_seconds, prompt, manual=None, structured=False):
    if arm not in {'v1','choreo'}:
        raise ValueError('动作卡版本无效')
    auto = manual is None
    clock = (Template(prompt['selection']['auto']).substitute(full_seconds=f'{full_seconds:.2f}') if auto else
             Template(prompt['selection']['manual']).substitute(seconds=manual[1]))
    rows = [prompt['catalog']['header']]
    group_line = Template(prompt['catalog']['group'])
    card_line = Template(prompt['catalog']['card'])
    language = prompt['catalog'].get('description_language','en')
    compact = prompt['catalog'].get('compact_v1',False)
    if language not in {'zh','en'}:
        raise ValueError('动作卡详情语言须为 zh 或 en')
    key = lambda c: (c['group'].casefold(),c['speedScore'],c['speedOrder'],c['seconds'],c['no'])
    for group, cards in groupby(sorted(catalog,key=key), lambda c:c['group']):
        rows.append(group_line.substitute(group=group))
        for c in cards:
            seconds = math.floor(c['seconds']*100+1e-7)/100
            english = c.get('descriptionsEn',{}).get(arm) if language == 'en' else None
            desc = english or description(c['descriptions'].get(arm,''),arm)
            if compact and arm == 'v1' and not english:
                desc = compact_v1(desc)
            label = f'{seconds:.2f}'.removesuffix('0')
            rows.append(card_line.substitute(move=move_code(c['no']),speed=c['speedScore'],seconds=label,
                                             description=f'\n{desc}' if desc else ''))
    shared = Template(prompt['shared']).substitute(system=prompt['system'],catalog='\n'.join(rows))
    output = prompt['output']
    move_fields = '；'.join(f"{k}（{prompt['fields']['move'][k]}）" for k in MOVE_TYPES)
    instruction = Template(output['sdk_instruction'] if structured else output['instruction']).substitute(move_fields=move_fields,
                  selection_fields=output['selection_fields'] if auto else '')
    return prompt_punctuation(shared), prompt_punctuation(f"{clock}\n\n{instruction}\n{output['example']}")


def make_prompt(catalog, arm, *, full_seconds, prompt, manual=None):
    return '\n\n'.join(prompt_blocks(catalog, arm, full_seconds=full_seconds, prompt=prompt, manual=manual))


class ScoreClockError(ValueError):
    def __init__(self, message, code, **details):
        super().__init__(message)
        self.details = dict(code=code,**details)


def coverage_error(answer, duration):
    end = answer['moves'][-1]['end']
    if end != duration:
        gap = round(duration-end,6)
        return ScoreClockError(f'末句没有准确覆盖音乐片段：末句 end={end:g} 秒，须覆盖到 {duration:g} 秒（差 {gap:g} 秒）。如末句素材不够，不能硬拉，改切点、换动作或补一句。',
                               'score_coverage_gap',phrase=len(answer['moves']),end=end,
                               expectedEnd=duration,missingSeconds=gap)
    return None


def validate_climax_window(answer, full_seconds, *, max_seconds=MAX_SEGMENT_SECONDS):
    a,b=answer['climaxStart'],answer['climaxEnd']
    if not answer['selectionReason']:
        raise ValueError('需要说明第一段高潮的依据，或说明为什么无法确认高潮')
    if a is None and b is None:
        return
    start,end=answer['start'],answer['end']
    if not all(finite_seconds(x) for x in (a,b)) or not 0<=a<b<=full_seconds:
        raise ValueError('高潮起止必须是原曲绝对秒；无法辨认时两个值都填 null')
    if math.ceil(b)-math.floor(a)>max_seconds:
        if not start<=a<end or end-start!=max_seconds or a-start>20:
            raise ValueError(f'第一段高潮超过可完整容纳的 {max_seconds} 秒，请选满 {max_seconds} 整秒，包含它的入口，前留不超过 20 秒')
        return
    if not start<=a<b<=end:
        raise ValueError('选段须完整包含第一段高潮；总长放不下时先缩短前后留量')
    # Require both handles when possible. If constrained by the track or the
    # length limits, accept edits near the best achievable total deviation.
    def penalty(head,tail):
        return sum(max(0,10-x,x-20) for x in (head,tail))
    options=[]
    for l in range(max(0,math.ceil(b)-max_seconds),math.floor(a)+1):
        lo=max(math.ceil(b),l+MIN_SEGMENT_SECONDS)
        hi=min(math.floor(full_seconds),l+max_seconds)
        if lo<=hi:
            r=max(lo,min(hi,round(b+15)))
            options.append(penalty(a-l,r-b))
    p=penalty(a-start,end-b)
    if p>min(options)+1e-8:
        raise ValueError(f'你标的第一段高潮是 {a}–{b} 秒，但前留 {a-start:g} 秒、后留 {end-b:g} 秒；请在曲长和总长允许时让两边各留 10–20 秒，并同步调整片内舞谱。')


def validate(answer, catalog, full_seconds, manual=None, *, require_full_coverage=True, selection_flag='heard', first_climax=False, max_seconds=MAX_SEGMENT_SECONDS):
    auto = manual is None
    if auto and isinstance(answer,dict) and answer.get('heard') is False:
        raise ValueError('模型报告未听到原曲（heard=false），没有可用舞谱')
    required = set(SCORE_TYPES) | ({selection_flag,'start','end','duration'} if auto else set())
    if auto and first_climax:
        required.update(FIRST_CLIMAX_FIELDS)
    if not isinstance(answer,dict) or set(answer) != required:
        raise ValueError('没有返回符合约定的舞谱 JSON')
    if auto:
        start, end, duration = (answer[k] for k in ('start','end','duration'))
        if (answer[selection_flag] is not True or any(type(x) is not int for x in (start,end,duration))
                or not MIN_SEGMENT_SECONDS <= duration <= max_seconds or end-start != duration or not 0 <= start < end <= full_seconds):
            raise ValueError(f'选段必须为原曲范围内的连续 {MIN_SEGMENT_SECONDS}–{max_seconds} 整秒')
        if first_climax:
            validate_climax_window(answer,full_seconds,max_seconds=max_seconds)
    else:
        start,duration = manual
    if not isinstance(answer['style'],str) or not answer['style'].strip() or len(answer['style'])>100:
        raise ValueError('舞风字段无效')
    moves = answer['moves']
    if not isinstance(moves,list) or not 1<=len(moves)<=240:
        raise ValueError('必须有非空舞句列表')
    allowed = {c['no'] for c in catalog}
    previous = 0.
    for i,row in enumerate(moves,1):
        if not isinstance(row,dict) or set(row)!=set(MOVE_TYPES):
            raise ValueError(f'第 {i} 句字段不符合约定')
        if type(row['move']) is not int or row['move'] not in allowed:
            raise ValueError(f'第 {i} 句不在本次已审动作池')
        if type(row['speed']) is not int or not 1<=row['speed']<=10:
            raise ValueError(f'第 {i} 句的 speed 必须是 1–10 的整数')
        end,hit = row['end'],row['hit']
        if (not all(finite_seconds(x) for x in (end,hit)) or
            not previous+0.10-1e-8<=end<=duration or not previous<=hit<=end):
            raise ScoreClockError(f'第 {i} 句的片内时间或重音无效：须满足起点加 0.10 ≤ end ≤ 片长，且起点 ≤ hit ≤ end。',
                                  'invalid_move_clock',phrase=i,start=previous,
                                  end=end if finite_seconds(end) else None,
                                  hit=hit if finite_seconds(hit) else None,expectedEnd=duration)
        for k in ('lead','name','sound','idea'):
            if not isinstance(row[k],str) or '\n' in row[k] or '\r' in row[k] or len(row[k])>500:
                raise ValueError(f'第 {i} 句的 {k} 必须是单行文本')
        previous = end
    if require_full_coverage and (error := coverage_error(answer,duration)):
        raise error
    return start,duration
