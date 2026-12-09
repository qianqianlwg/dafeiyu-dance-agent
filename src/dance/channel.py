"""Per-song retry order for text choreography."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DanceChannels:
    primary: object
    fallback: object

    def active(self):
        return self.primary

    def retry_after(self, attempt):
        return {1: self.primary, 2: self.fallback}.get(attempt)
