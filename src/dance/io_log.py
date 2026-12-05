"""Local, per-attempt JSONL trace. Never includes request/response auth headers."""
import json
from datetime import datetime, timezone


class AttemptLog:
    def __init__(self, path, secret=None):
        self.path = path
        self.secret = secret
        self.file = None
        self.error = None

    def _redact(self, line):
        if self.secret:
            # Check literal and JSON-escaped forms of the configured API key.
            escaped = json.dumps(self.secret,ensure_ascii=False)[1:-1]
            for secret in {self.secret,escaped}:
                if secret:
                    line = line.replace(secret,'[REDACTED]')
        return line

    def __call__(self, event, **data):
        if self.error:
            return
        try:
            if self.file is None:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                self.file = self.path.open('x',encoding='utf-8',newline='\n',buffering=1)
            # surrogateescape retains the original bytes of even malformed SSE lines.
            # JSON escapes those code points, so the log remains readable UTF-8.
            safe = {k:self._redact(v.decode('utf-8',errors='surrogateescape') if isinstance(v,bytes) else v)
                      if isinstance(v,(str,bytes)) else v for k,v in data.items()}
            row = dict(at=datetime.now(timezone.utc).isoformat(timespec='milliseconds'),event=event,**safe)
            text = self._redact(json.dumps(row,ensure_ascii=False,separators=(',',':')))
            text = text.encode('utf-8',errors='backslashreplace').decode('utf-8')
            self.file.write(text+'\n')
            self.file.flush()
        except OSError as e:
            self.error = type(e).__name__
            self.close()

    def close(self):
        if self.file is not None:
            try:
                self.file.close()
            except OSError as e:
                self.error = self.error or type(e).__name__
            finally:
                self.file = None
