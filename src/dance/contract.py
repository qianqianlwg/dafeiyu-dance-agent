"""One response schema and one set of natural-language instructions for both entry points."""
from itertools import groupby
import math
import re

SOUND = '简述这一舞句实际听到的音乐能量、鼓点、人声、乐器、留白及其变化；不编造听不清的重音。不写动作。'
IDEA = '结合这一句的音乐状态，说明动作幅度、身体、脚步和重心怎样处理，怎么接上一句、怎么交给下一句；首句写起势，末句写收束。不要只复述动作素材怎么动。速度评分只填在 speed，不在这里重复。'
SPEED = '动作速度填一个 1–10 的整数：1 最慢，10 最快。按本句的音乐状态和实际选中动作的原速表现给分；不是播放倍率，也不代表幅度。'
MOVE_ID = '从本次过审动作目录原样复制编号，填字符串并保留前导零；例如 010 号填 "010"，不填动作名称或裸数字。'
FIELDS = {'move':('string',MOVE_ID), 'end':('number','这句在选段内的结束秒'),
          'hit':('number','这句内音乐重音的片内秒'), 'lead':('string','领拍部位'),
          'speed':('integer',SPEED), 'name':('string','优先使用常见中文专业动作名或专业技术类型'),
          'sound':('string',SOUND), 'idea':('string',IDEA)}


def object_of(fields):
    return dict(type='object',properties=fields,required=list(fields),additionalProperties=False)


def schema(auto):
    out = {}
    if auto:
        out.update(
            heard=dict(type='boolean',description='能从 MP3 听到可用原声则填 true；否则填 false，不编造选段或舞句。'),
            start=dict(type='integer',description='选段在完整原曲中的起始整秒；未听到原曲填 0。'),
            end=dict(type='integer',description='选段在完整原曲中的结束整秒，不是片内时间；未听到原曲填 0。'),
            duration=dict(type='integer',description='选段长度（整秒）等于顶层 end - start；听到原声时为 30–60 秒，未听到原曲填 0。'))
    row = {k:dict(type=t,description=d) for k,(t,d) in FIELDS.items()}
    row['speed'].update(minimum=1,maximum=10)
    out.update(style=dict(type='string',description='用简短名称概括编舞舞风。'+('未听到原曲时填空字符串。' if auto else '')),
               moves=dict(type='array',description='按片内时间排序的舞句；最后一句 end 等于选段长度。'+('未听到原曲时填空数组。' if auto else ''),
                          items=object_of(row)))
    return object_of(out)


def move_code(no):
    return f'{no:03d}'


def decode_model_score(answer, catalog):
    """Check model-facing IDs against the snapshot, then convert to internal integers."""
    if isinstance(answer,dict) and answer.get('heard') is False:
        raise ValueError('模型报告未听到原曲（heard=false），没有可用舞谱')
    if not isinstance(answer,dict) or not isinstance(answer.get('moves'),list):
        raise ValueError('没有返回符合约定的舞谱 JSON')
    allowed = {move_code(c['no']):c['no'] for c in catalog}
    rows = []
    for i,row in enumerate(answer['moves'],1):
        code = row.get('move') if isinstance(row,dict) else None
        if not isinstance(code,str) or code not in allowed:
            raise ValueError(f'第 {i} 句的 move 必须是本次已审目录中的原样编号字符串')
        rows.append({**row,'move':allowed[code]})
    return {**answer,'moves':rows}


def description(text, arm):
    if arm == 'v1':
        regex = r'^(?:[小中大]幅度\s*·\s*)?整体[慢中快]速(?:[，,]\s*)?|^[小中大]幅度(?=[，,]|$)[，,]?'
        text = '｜'.join(t for p in text.split('｜') if (t := re.sub(regex,'',p.strip()).strip()))
    else:
        text = re.sub(r'(^|[。！？；]\s*)[小中大]幅度(?:[，,][^。！？；]*)?(?:[。！？；]|$)',r'\1',text)
        text = re.sub(r'(^|[。！？；]\s*)整体[慢中快]速(?:[，,]\s*|[。！？；]|$)',r'\1',text)
    return re.sub(r'^([^｜]+)｜\s*\d+(?:\.\d+)?\s*秒(?:[。.]?\s*｜?)',r'\1｜',text,count=1).strip('｜ ')


def prompt_blocks(catalog, arm, pages, *, full_seconds, manual=None, policy=''):
    if arm not in {'v1','choreo'}:
        raise ValueError('动作卡版本无效')
    if manual is None:
        clock = (f'附件是完整原曲（约 {full_seconds:.2f} 秒）。听完整首歌，在同一次回答中选一个连续 30–60 秒的原曲区间，'
                 '尽量覆盖中等情绪起势、推向高潮、回落或乐句收束；不要硬凑结构。填写 heard: true、原曲起止整秒 start、end 以及 duration = end - start。'
                 '若没有听到可用原声，不要编造；返回 {"heard":false,"start":0,"end":0,"duration":0,"style":"","moves":[]}。'
                 '顶层 start 和 end 是原曲时间；moves 从你选中的区间开头算作 0 秒。')
    else:
        clock = f'附件是指定音乐片段，长度 {manual[1]} 秒，无需再选段。moves 从附件开头 0 秒计时。'
    rows = []
    key = lambda c: (c['group'].casefold(),c['speedScore'],c['speedOrder'],c['seconds'],c['no'])
    for group, cards in groupby(sorted(catalog,key=key), lambda c:c['group']):
        rows.append(f'【类别：{group}】')
        for c in cards:
            seconds = math.floor(c['seconds']*100+1e-7)/100
            desc = description(c['descriptions'].get(arm,''),arm)
            rows.append(f"{move_code(c['no'])} 号。动作快慢：{c['speedScore']}/10。动作时长：{seconds:.2f} 秒。"+(f'\n{desc}' if desc else ''))
    page_info = '；'.join(f"{p['start']/15:.2f}–{p['end']/15:.2f}s [{','.join(map(move_code,p['ids']))}]" for p in pages)
    shared = f'''你是单人舞编舞。随后有两个媒体附件：第一个是唯一需要听的 MP3 音乐，第二个是无声的动作图鉴，只用于看动作。不要把图鉴无声当成原曲无声。

{policy}
每句先听当前音乐状态，再判断动作原速、重音密度和幅度，最后核对前后实际切点的支撑脚、重心、方向和收势。高潮仍在时别突然降能量，听到减弱、留白或收尾时主动收小动作；不要做等长动作拼盘。优先全身、清楚的步伐和换重，不靠细小手势。只有在都满足音乐、时长和衔接的候选间随机选，不按列表位置默认选；有意呼应的动作可复用。
动作从素材开头原速播放，每句只用一个素材；时长不能超过动作卡时长，留少量余量。第一句从片内 0 秒起，下一句从前句 end 开始，最后一句的 end 必须等于目标片长。hit 取该句范围内的音乐重音，不另填播放速度倍率或交接时长。
动作图鉴每页 3×3，从左上到右下编号如下；片段是原速示意，不表示完整时长：{page_info}

{chr(10).join(rows)}'''
    output = f'''仅返回一个 JSON 对象，含舞风 style 和 moves{('，以及 heard/start/end/duration' if manual is None else '')}。moves 逐句按时间直接输出，不要另外的听感列表或构想。每条仅有：{ '；'.join(f'{k}（{v[1]}）' for k,v in FIELDS.items()) }。'''
    example = ('单句示例（只说明字段格式，不指定选招或时间；实际只选本次已审目录中的编号）：\n'
               '{"move":"010","end":2.20,"hit":0.48,"lead":"右脚","speed":3,"name":"侧向换重步",'
               '"sound":"低频鼓点落下，随后留出半拍。","idea":"右侧沉身换重，收脚留出转向。"}')
    return shared, f'{clock}\n\n{output}\n{example}'


def make_prompt(catalog, arm, pages, *, full_seconds, manual=None, policy=''):
    return '\n\n'.join(prompt_blocks(catalog, arm, pages, full_seconds=full_seconds, manual=manual, policy=policy))


def validate(answer, catalog, full_seconds, manual=None):
    auto = manual is None
    if auto and isinstance(answer,dict) and answer.get('heard') is False:
        raise ValueError('模型报告未听到原曲（heard=false），没有可用舞谱')
    if not isinstance(answer,dict) or set(answer) != set(schema(auto)['required']):
        raise ValueError('没有返回符合约定的舞谱 JSON')
    if auto:
        start, end, duration = (answer[k] for k in ('start','end','duration'))
        if (answer['heard'] is not True or any(type(x) is not int for x in (start,end,duration))
                or not 30 <= duration <= 60 or end-start != duration or not 0 <= start < end <= full_seconds):
            raise ValueError('选段必须为原曲范围内的连续 30–60 整秒')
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
        if not isinstance(row,dict) or set(row)!=set(FIELDS):
            raise ValueError(f'第 {i} 句字段不符合约定')
        if type(row['move']) is not int or row['move'] not in allowed:
            raise ValueError(f'第 {i} 句不在本次已审动作池')
        if type(row['speed']) is not int or not 1<=row['speed']<=10:
            raise ValueError(f'第 {i} 句的 speed 必须是 1–10 的整数')
        end,hit = row['end'],row['hit']
        if (not all(type(x) in (int,float) and math.isfinite(x) for x in (end,hit)) or
            not previous+0.10-1e-8<=end<=duration or not previous<=hit<=end):
            raise ValueError(f'第 {i} 句的片内时间或重音无效')
        for k in ('lead','name','sound','idea'):
            if not isinstance(row[k],str) or not row[k].strip() or '\n' in row[k] or '\r' in row[k] or len(row[k])>500:
                raise ValueError(f'第 {i} 句的 {k} 必须是非空单行文本')
        previous = end
    if previous != duration:
        raise ValueError('末句没有准确覆盖音乐片段')
    return start,duration
