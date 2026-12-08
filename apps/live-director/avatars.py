"""Stable local role numbers; authorized output is narrower than the rehearsal catalog."""


def role(asset, name, group, *, renderer='deck', live=False, credit='本机试演 · 未开放直播换模'):
    return dict(asset=asset, name=name, group=group, renderer=renderer, live=live, credit=credit)


AVATARS = {
    '001': role('bluefish-vrm', '蓝色大肥鱼', '大肥鱼系列', renderer='vrm', live=True, credit='模型：水原镜 · 非商业'),
    '002': role('fish-girl', '大肥鱼 · 少女版', '大肥鱼系列'),
    '003': role('bluefish-vrc', '蓝色大肥鱼 · VRC', '大肥鱼系列'),
    '004': role('bluefish-b10-white', '大肥鱼 B · 蓝白精修 10（鲸鱼发饰／黑丝）', '大肥鱼系列',
                renderer='vrm', live=True, credit='原模型：水原镜 · 仅限非商业使用'),
    '005': role('bluefish-b14-white', '大肥鱼 B · 蓝鲸水手服 14（白袜）', '大肥鱼系列',
                renderer='vrm', live=True, credit='原模型：水原镜 · 仅限非商业使用'),
    '010': role('dsv7', 'DeepSeek · V7', 'AI 拟人'),
    **{f'{i:03d}': role(asset, name, 'AI 拟人', live=True, credit='原作：ZipZipPipe · CC BY-NC-SA 4.0')
       for i, (asset, name) in enumerate((
           ('claude-v3', 'Claude · V3'), ('gpt-v2', 'GPT · V2'), ('gemini-v2', 'Gemini · V2'),
           ('glm-v1', 'GLM · V1'), ('grok-v1', 'Grok · V1'), ('qwen-v1', 'Qwen · V1'),
           ('kimi-v1', 'Kimi · V1'), ('minimax-v2', 'MiniMax · V2'), ('doubao-v2', '豆包 · V2'),
       ), 11)},
    **{f'{i:03d}': role(asset, name, '游戏角色', renderer='mmd', live=True, credit='游戏角色 · 按原包使用规则')
       for i, (asset, name) in enumerate((
           ('genshin-mitia', '原神 · 米提亚'), ('genshin-furina', '原神 · 芙宁娜'),
           ('genshin-furina-ousia', '原神 · 芙宁娜（荒）'), ('genshin-linnea', '原神 · 莉奈娅'),
           ('genshin-valeri', '原神 · 瓦列里'), ('genshin-zibai', '原神 · 兹白'),
           ('aha-mmd', '崩铁 · 阿哈（本体）'), ('aha-skin-mmd', '崩铁 · 阿哈（皮肤）'),
           ('genshin-hutao', '原神 · 胡桃（经典）'), ('genshin-raiden', '原神 · 雷电将军'),
           ('genshin-zhongli', '原神 · 钟离'), ('genshin-ganyu', '原神 · 甘雨'), ('genshin-xiao', '原神 · 魈'),
           ('genshin-keqing', '原神 · 刻晴'), ('genshin-venti', '原神 · 温迪'),
           ('genshin-kazuha', '原神 · 枫原万叶'), ('genshin-neuvillette', '原神 · 那维莱特'),
           ('genshin-arlecchino', '原神 · 阿蕾奇诺（仆人）'), ('genshin-wanderer', '原神 · 流浪者（散兵）'),
           ('zzz-miyabi', '绝区零 · 星见雅'), ('zzz-ellen', '绝区零 · 艾莲（女仆）'),
           ('zzz-ellen-alt', '绝区零 · 艾莲（校服）'), ('zzz-nicole', '绝区零 · 妮可'),
           ('zzz-astra', '绝区零 · 耀嘉音'), ('zzz-evelyn', '绝区零 · 伊芙琳'),
           ('zzz-burnice', '绝区零 · 柏妮思'), ('zzz-caesar', '绝区零 · 凯撒'),
           ('zzz-harumasa', '绝区零 · 浅羽悠真'),
       ), 101)},
    **{f'{i:03d}': role(asset, name, '其他本机角色')
       for i, (asset, name) in enumerate((
           ('human', '林 · 真人'), ('ts-sotai', 'TS 4.0 · 素体'), ('porcelain', '青瓷 · QL-01'),
           ('copper', '绯弦 · FX-02'), ('classic', '弦仔 · RX-02'), ('mini', '初代 · 五轴'),
       ), 201)},
}
TRIAL_VRMS = {
    'bluefish-b10-white.vrm': 'bluefish-b10-white/bluefish-b10-white.vrm',
    'bluefish-b14-white.vrm': 'bluefish-b14-white/bluefish-b14-white.vrm',
}
PACKED_AVATARS = frozenset(a['asset'] + '.js' for a in AVATARS.values()
                           if a['renderer'] == 'deck' and (a['group'] != '其他本机角色' or a['asset'] == 'ts-sotai'))
GAME_AVATARS = frozenset(a['asset'] for a in AVATARS.values() if a['renderer'] == 'mmd')
GAME_SUFFIXES = frozenset({'.pmx', '.bmp', '.png', '.tga', '.jpg', '.jpeg'})
DECK_SCRIPTS = frozenset({'views.bundle.js', 'mmd-avatars.bundle.js', 'mmd-spring-worker.bundle.js'})
REHEARSAL_TAKE = '20261206T085701Z-4e42c03afd'
