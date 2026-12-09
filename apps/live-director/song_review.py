"""Recording-specific evidence and a frozen, reviewed lyric projection for playback."""
import hashlib
import json
import math

from broadcast_review import ALLOW, BLOCK, UNAVAILABLE
from integrations import DANCE, Failure, LIBRARY_AUDIO, MAX_LYRICS_BYTES, TAKE, TRACK, UNKNOWN, atomic_json, inspect_lrc, local_file
from music_artwork import song_source
from music_lyrics import clip_lines, lyrics as source_caption

POLICY_VERSION = 1
UNAVAILABLE_LYRICS = {'status': 'unavailable', 'lines': []}
REVIEW_REQUIRED = '这首歌需重新审核，未播放'


class SongReview:
    def __init__(self, data, review):
        self.root = data / 'broadcast-reviews'
        self.review = review

    def require(self, metadata, lyric, duration):
        decision = self.review.song(metadata, lyric, duration)
        if decision == ALLOW:
            return
        if decision == BLOCK:
            raise Failure('song_not_suitable', '这首歌不安排上直播')
        if decision == UNAVAILABLE:
            raise Failure('song_review_unavailable', '适播审核暂不可用，这首先不安排')
        raise Failure('song_review_required', '这首歌的版本或歌词未能确认适播，先不安排')

    def _require_source(self, source, duration, **metadata):
        lyric = UNKNOWN
        full = duration if type(duration) in (int, float) and math.isfinite(duration) and duration > 0 else None
        if source is not None:
            try:
                sidecar = source.with_suffix('.lrc').resolve(strict=True)
                if sidecar.is_relative_to((DANCE/'assets/music').resolve()) and sidecar.is_file():
                    with sidecar.open('rb') as f:
                        lyric = inspect_lrc(f.read(MAX_LYRICS_BYTES + 1), full)
            except (OSError, ValueError, RuntimeError):
                pass
        self.require(dict(source_title=source.stem if source else None, **metadata), lyric, full)
        return lyric

    def require_track(self, track_id, track):
        root = (DANCE/'assets/music').resolve()
        source = None
        if TRACK.fullmatch(track_id):
            for candidate in root.rglob('*'):
                if (candidate.suffix.lower() in LIBRARY_AUDIO
                        and hashlib.sha256(candidate.relative_to(root).as_posix().encode()).hexdigest()[:12] == track_id
                        and candidate.is_file() and candidate.resolve().is_relative_to(root)):
                    source = candidate
                    break
        self._require_source(source, track.get('duration'), title=track.get('title'))

    @staticmethod
    def _audio_identity(take_id):
        audio = local_file(DANCE/'assets/runs', f'{take_id}/audio.m4a')
        stat = audio.stat()
        return [stat.st_size, stat.st_mtime_ns]

    def approve_take(self, take_id, take):
        start, duration, full = (take.get(k) for k in ('start', 'duration', 'sourceSeconds'))
        identity = self._audio_identity(take_id)
        lyric = self._require_source(song_source(take_id), full, title=take.get('title'),
                                     artist=take.get('artist'), song_title=take.get('song_title'))
        if identity != self._audio_identity(take_id):
            raise Failure('song_review_required', '音乐文件在审核时发生变化，请重新申请')
        timing_ok = (all(type(n) in (int, float) and math.isfinite(n) for n in (start, duration, full))
                     and 0 <= start < full and 0 < duration and start + duration <= full + .1)
        lines = clip_lines([(at/1000, text) for at, text in lyric.lines], start, duration) if timing_ok else []
        atomic_json(self.root / f'{take_id}.json', dict(policy=POLICY_VERSION, audio=identity,
                    lyrics=dict(status='ok' if lines else 'unavailable', lines=lines,
                                source='reviewed_lrc', clipStart=start, clipDuration=duration)))

    def _approved(self, take_id):
        if not isinstance(take_id, str) or not TAKE.fullmatch(take_id):
            return None
        try:
            item = json.loads((self.root / f'{take_id}.json').read_text('utf-8'))
            if (item.get('policy') == POLICY_VERSION and item.get('audio') == self._audio_identity(take_id)
                    and isinstance(item.get('lyrics'), dict)):
                return item
        except (AttributeError, Failure, OSError, ValueError):
            pass
        return None

    def approved(self, take_id):
        return self._approved(take_id) is not None

    def lyrics(self, take_id):
        item = self._approved(take_id)
        if item is not None:
            return item['lyrics']
        # Old or operator-arranged performances keep playing; only gate their optional subtitle output.
        caption = source_caption(take_id)
        lines = caption.get('lines', [])
        if lines and self.review.caption('\n'.join(row['text'] for row in lines)) == ALLOW:
            return caption
        return UNAVAILABLE_LYRICS
