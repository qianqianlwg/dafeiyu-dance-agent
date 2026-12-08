"""Persist broadcast card layout; this never changes live tool switches."""
import json
import re

from integrations import Failure, atomic_json


DEFAULT = dict(title='点舞规则和互动', dance='弹幕发：想看日不落', avatar='弹幕发「换模 001」',
               interaction='直接发弹幕聊天', font=100, width=34, top=22, right=7)
TEXT_LIMITS = dict(title=16, dance=90, avatar=90, interaction=90)
RANGES = dict(font=(80,145), width=(29,52), top=(22,57), right=(3,19))
BUILTINS = frozenset({'player','queue','rules','caption'})
CARD_RANGES = dict(x=(0,78), y=(0,92), w=(22,100), font=(70,170), opacity=(30,100))
CARD_KEYS = frozenset({'id','x','y','w','font','opacity','theme','visible'})


def validate_cards(cards):
    if not isinstance(cards, list) or not 4 <= len(cards) <= 12:
        raise Failure('invalid_input', '最多可添加 8 张自定义卡片')
    result, ids = [], set()
    for item in cards:
        if not isinstance(item, dict) or not isinstance(cid := item.get('id'), str) or cid in ids:
            raise Failure('invalid_input', '卡片编号无效或重复')
        ids.add(cid)
        custom = cid not in BUILTINS
        if (custom and not re.fullmatch(r'text-[a-f0-9]{8}', cid)) or item.keys() != (CARD_KEYS | {'title','text'} if custom else CARD_KEYS):
            raise Failure('invalid_input', '卡片内容不符合格式')
        for key, (low, high) in CARD_RANGES.items():
            v = item[key]
            if type(v) is not int or not low <= v <= high:
                raise Failure('invalid_input', '卡片位置或尺寸超出范围')
        if item['x'] + item['w'] > 100 or type(item['visible']) is not bool or item['theme'] not in ('pearl','ink','rose'):
            raise Failure('invalid_input', '卡片样式或位置无效')
        card = item.copy()
        if custom:
            for key, limit in (('title',24),('text',140)):
                v = card[key]
                if not isinstance(v,str) or len(v.strip()) > limit or (key == 'text' and not v.strip()):
                    raise Failure('invalid_input', '请填写有效的自定义卡片文案')
                card[key] = v.strip()
        result.append(card)
    if not BUILTINS <= ids:
        raise Failure('invalid_input', '系统组件不能删除，可将其隐藏')
    return result


def validate(value):
    if not isinstance(value, dict) or value.keys() not in (DEFAULT.keys(),DEFAULT.keys() | {'cards'}):
        raise Failure('invalid_input', '规则卡设置不完整')
    out = {}
    for key, limit in TEXT_LIMITS.items():
        text = value[key]
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= limit:
            raise Failure('invalid_input', '请填写有效的规则卡文案')
        out[key] = text.strip()
    for key, (low, high) in RANGES.items():
        number = value[key]
        if type(number) is not int or not low <= number <= high:
            raise Failure('invalid_input', '规则卡尺寸或字号超出范围')
        out[key] = number
    if 'cards' in value:
        out['cards'] = validate_cards(value['cards'])
    return out


def load(path):
    try:
        return validate(json.loads(path.read_text('utf-8')))
    except (OSError, ValueError, Failure):
        return DEFAULT.copy()


def save(path, value):
    settings = validate(value)
    atomic_json(path, settings)
    return settings
