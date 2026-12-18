"""Asynchronous bridge to a single local selection worker."""

from importlib.util import find_spec
import json
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from wordlens.capture.policy import Result, TIMEOUT, UNAVAILABLE


def reader_problem(folder: Path) -> str:
    """Report missing worker files only when a capture is requested."""
    for filename in ("worker.py", "windows.py", "clipboard.py", "policy.py"):
        if not (folder / filename).is_file():
            return f"Missing wordlens/capture/{filename}. Copy it into the project folder."
    if sys.platform == "win32":
        for module in ("win32gui", "win32api", "win32process", "win32clipboard", "comtypes"):
            if find_spec(module) is None:
                return f"Missing {module}. Run scripts/Setup-WordLens.cmd once."
    return ""


class SelectionClient(QObject):
    finished = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(Path(__file__).resolve().parents[2]))
        self.process.setProgram(sys.executable)
        self.process.setArguments(["-B", "-u", "-m", "wordlens.capture.worker"])
        self.process.readyReadStandardOutput.connect(self._receive)
        self.process.errorOccurred.connect(self._failed)
        self.process.finished.connect(self._failed)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._timeout)
        self.busy = False

    def request(self, hwnd, owner, allow_copy):
        if self.busy:
            return
        self.busy = True
        start = self.process.state() == QProcess.ProcessState.NotRunning
        self.timer.start(8000 if start else 3500)
        if start:
            self.process.readAllStandardOutput()
            self.process.start()
        request = dict(hwnd=hwnd, owner=owner, allow_copy=allow_copy)
        if self.process.write((json.dumps(request) + "\n").encode("ascii")) < 0:
            self._failed()

    def _receive(self):
        while self.process.canReadLine():
            line = bytes(self.process.readLine())
            if self.busy:
                try:
                    result = Result(**json.loads(line))
                except (ValueError, TypeError):
                    self._failed()
                else:
                    self._complete(result)

    def _complete(self, result):
        self.busy = False
        self.timer.stop()
        self.finished.emit(result)

    def _failed(self, *_):
        if self.busy:
            self._complete(Result(status=UNAVAILABLE))

    def _timeout(self):
        self.process.kill()
        self._complete(Result(status=TIMEOUT))

    def shutdown(self):
        self.timer.stop()
        self.busy = False
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.closeWriteChannel()
            if not self.process.waitForFinished(1800):
                self.process.kill()
                self.process.waitForFinished(500)
