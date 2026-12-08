"""Persist the preferred choreography channel across scheduler restarts."""
from threading import RLock
from .storage import dump, read


class DanceChannels:
    def __init__(self, primary, fallback, path):
        self.primary, self.fallback, self.path = primary, fallback, path
        self.lock = RLock()
        self.failures = 0
        if path.is_file():
            self.failures = read(path)['consecutivePrimaryFailures']

    def active(self):
        with self.lock:
            return self.fallback if self.failures >= 5 else self.primary

    def observe(self, provider, *, failed):
        with self.lock:
            if provider is not self.primary or self.failures >= 5:
                return {}
            n = self.failures + 1 if failed else 0
            if n != self.failures:
                dump(self.path, {'consecutivePrimaryFailures': n})
                self.failures = n
            return {'consecutivePrimaryFailures': n, 'promotedFallback': n >= 5}
