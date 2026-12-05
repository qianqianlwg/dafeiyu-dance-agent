"""Import the required Studio20 assets once; source files are never changed."""
import argparse
import csv
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dance.storage import ASSETS, dump, sha

REPLAYS = ('20261205T091205Z-1177ebdf6f', '20261205T091205Z-307f12bd79')
AUDIO = {'.mp3', '.m4a', '.wav', '.flac', '.aac', '.ogg', '.opus'}
REPLAY_FILES = ('record.json', 'audio.m4a', 'motion.json', 'replay.js', 'archived-arrays.js',
                'execution-score.json', 'model-score.json', 'phrases.json', 'music-plan.json',
                'direction.json', 'choreography-request.json')


def copy(src, dst, *, preserve=False):
    if preserve and dst.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    if sha(src) != sha(dst):
        raise RuntimeError(f'复制后哈希不同：{dst.name}')


def files(source, dest, allowed, *, music=False):
    for f in source.rglob('*'):
        rel = f.relative_to(source)
        if f.is_file() and f.suffix.lower() in allowed and not (
            music and any('试听' in p or 'preview' in p.lower() for p in rel.parts)
        ):
            copy(f, dest / rel)


def run(source, cards):
    work = source / '02_编舞与渲染/工程/work'
    sys.path.insert(0, str(work / 'deck'))
    import agent_boot  # Set up the source's read-only catalog resolver.
    import onepass
    import move_review

    from dance_agent import motion_measurements
    entries, bank = move_review.entries(), onepass.cards()
    by_no = {}
    if cards:
        with cards.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                no = int(row['编号'])
                if no in by_no:
                    raise ValueError('动作卡编号重复')
                by_no[no] = row
    motions = ASSETS / 'motions'
    result = []
    for no, c in sorted(entries.items()):
        key = c['id'], c['take']
        b = bank[key]
        original = move_review.N.BANK / b['file']
        target = f'clips/{no:03d}.npz'
        copy(original, motions / target)
        length = (b['frames']-1) / b['fps']
        row = by_no.get(no)
        descriptions = {}
        if row and (row['动作 ID'], row['版本']) == key and abs(float(row['时长（秒）']) - length) <= .006:
            descriptions = {k: row[v].strip() for k,v in (('v1','V1 · 简卡版'),('choreo','编舞版')) if row[v].strip()}
        score, order = motion_measurements.speed_rank(b)
        result.append({**c, 'fps': b['fps'], 'frames': b['frames'], 'hitFrame': b['hitFrame'],
                       'file': target, 'source': b['source'], 'clipSha256': sha(original),
                       'researchOnly': bool(b.get('researchOnly')), 'descriptions': descriptions,
                       'speedScore': score, 'speedOrder': order, 'seconds': length})
    dump(motions / 'catalog.json', {'format': 'agentdance-library/1', 'clips': result})
    copy(move_review.N.review_file(), motions / 'review-decisions.json', preserve=True)
    copy(move_review.N.BANK / 'withdrawals.json', motions / 'withdrawals.json')
    characters = ASSETS / 'characters'
    copy(work / 'studio20/raw.glb', characters / 'rig.glb')
    site = source / '01_调度台/站点/studio20'
    copy(site / 'avatar.js', characters / 'avatar.js')
    for filename in ('ROCKETBOX-LICENSE.txt','ROCKETBOX-NOTICE.md','AVATAR-STUDIO-LICENSE.txt'):
        copy(site / filename, characters / filename)
    files(source / '05_角色模型/已适配/舞台资源', characters / 'avatars', {'.js','.txt','.md'})
    files(source / '05_角色模型/非商用本机测试/国产游戏角色', characters / 'games',
          {'.pmx','.png','.bmp','.tga','.jpg','.jpeg','.txt','.md'})
    files(source / '03_音乐库/原曲', ASSETS / 'music', AUDIO, music=True)
    for name in ('ffmpeg.exe','LICENSE'):
        copy(source / '09_工具与配置/ffmpeg' / name, ASSETS / ('ffmpeg.exe' if name.endswith('.exe') else 'ffmpeg-LICENSE.txt'))
    for run_id in REPLAYS:
        src = source / '06_编舞记录/调度记录' / run_id
        dst = ASSETS / 'runs' / run_id
        for name in REPLAY_FILES:
            copy(src / name, dst / name)
        for path in (src / 'agent').glob('request-*.json'):
            copy(path, dst / 'receipts' / path.name)
        copy(source / '06_编舞记录/音乐选段' / run_id / 'receipt.json', dst / 'receipts/selection.json')
    inventory = move_review.inventory()
    print(f"Imported {len(result)} motion assets, {sum(i['reviewed'] and i['enabled'] for i in inventory)} explicitly approved, "
          f"{sum(bool(i['descriptions']) for i in result)} matched text cards, {len(REPLAYS)} replays.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--cards', type=Path, help='Optional Terra CSV; only ID/version/duration matches are used')
    args = parser.parse_args()
    run(args.source.resolve(), args.cards)
