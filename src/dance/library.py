"""Review state is an overlay; an in-flight request holds an explicit snapshot."""
from functools import lru_cache
from hashlib import sha256
from threading import RLock
from pathlib import Path
from tempfile import TemporaryDirectory

from .contract import description, move_code
from .storage import ASSETS, child, dump, read


class Library:
    def __init__(self, assets=ASSETS):
        self.root = assets / 'motions'
        self.lock = RLock()

    def _overlay(self, name):
        path = self.root / name
        return {(c['id'], c['take']): c for c in read(path)['clips']} if path.is_file() else {}

    def inventory(self):
        with self.lock:
            decisions = self._overlay('review-decisions.json')
            withdrawn = self._overlay('withdrawals.json')
            result = []
            for c in read(self.root / 'catalog.json')['clips']:
                key = c['id'], c['take']
                approved = decisions.get(key, {}).get('enabled') is True and key not in withdrawn
                result.append({**c, 'withdrawn': key in withdrawn, 'reviewed': key in decisions and key not in withdrawn,
                               'enabled': approved})
            return result

    def public(self):
        return [{**{k: c[k] for k in ('no','id','title','take','group','seconds','scope','withdrawn','reviewed','enabled')},
                 'source': c['source'].get('dataset',''), 'record': c['source'].get('record',''),
                 'credit': c['source'].get('credit',''), 'research': c['researchOnly']} for c in self.inventory()]

    def approved(self):
        # Research-only entries stay reviewable, but are not silently sent out.
        entries = [c for c in self.inventory() if c['enabled'] and not c['researchOnly'] and c['scope'] == 'full']
        sidecar = self.root / 'card-details-en.json'
        translations = read(sidecar)['translations'] if sidecar.is_file() else {}
        for c in entries:
            c['path'] = child(self.root, c['file'])
            english = {}
            for arm, text in c.get('descriptions',{}).items():
                translated = translations.get(f"{move_code(c['no'])}:{arm}",{})
                digest = sha256(description(text,arm).encode()).hexdigest()
                if translated.get('sha256') == digest and translated.get('text'):
                    english[arm] = translated['text']
            if english:
                c['descriptionsEn'] = english
        return entries

    def change(self, no, enabled):
        if type(no) is not int or (enabled is not None and type(enabled) is not bool):
            raise ValueError('审核参数不正确')
        with self.lock:
            c = next((c for c in self.inventory() if c['no'] == no), None)
            if not c or c['withdrawn']:
                raise ValueError('找不到动作，或此前已下架')
            key = c['id'], c['take']
            items = self._overlay('review-decisions.json')
            if enabled is None:
                items.pop(key, None)
            else:
                items[key] = dict(id=key[0], take=key[1], enabled=enabled)
            dump(self.root / 'review-decisions.json', dict(format='dance-move-review/1', clips=list(items.values())))
        return dict(no=no, reviewed=enabled is not None, enabled=enabled is True)

    def motion(self, no):
        c = next((c for c in self.inventory() if c['no'] == no), None)
        if not c:
            raise FileNotFoundError('找不到动作')
        path = child(self.root, c['file'])
        return preview(path, path.stat().st_mtime_ns)


@lru_cache(maxsize=24)
def preview(path: Path, stamp):
    from .rig import adapt, np
    with np.load(path, allow_pickle=False) as z, TemporaryDirectory(prefix='dance-preview-') as temp:
        folder = Path(temp)
        dump(folder / 'direction.json', {})
        adapt(folder, {'q': z['q'], 'root': z['root']})
        return read(folder / 'motion.json')
