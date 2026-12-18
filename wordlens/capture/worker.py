"""Windows worker. One line per request, no persistent capture or text logs."""

from dataclasses import asdict
import json
import sys

from wordlens.capture.policy import Result, UNAVAILABLE, capture
from wordlens.capture.windows import WindowsReader


def serve(reader, requests, replies):
    for line in requests:
        try:
            result = capture(reader, **json.loads(line))
        except Exception:
            # Providers can disappear during a read. Do not print raw provider data.
            result = Result(status=UNAVAILABLE)
        print(json.dumps(asdict(result)), file=replies, flush=True)


if __name__ == "__main__":
    backend = WindowsReader()
    if "--check" in sys.argv:
        import win32api
        import win32clipboard
        from ctypes import sizeof
        from wordlens.capture.windows import Input
        assert sizeof(Input) == 40
        assert backend.uia.IUIAutomationTextPattern
        print("Selection reader ready")
    else:
        serve(backend, sys.stdin, sys.stdout)
