"""Exercise the application from a clean working directory."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from wordlens import __version__

ROOT = Path(__file__).resolve().parents[1]


def invoke(tmp_path, *args):
    return subprocess.run(
        [sys.executable, "-B", "-m", "wordlens", *args],
        cwd=tmp_path, env=dict(os.environ, PYTHONPATH=str(ROOT)), capture_output=True, text=True, timeout=20,
    )


def test_version(tmp_path):
    result = invoke(tmp_path, "--version")
    assert result.returncode == 0
    assert result.stdout.strip() == f"WordLens {__version__}"


def test_check_without_writing_files(tmp_path):
    result = invoke(tmp_path, "--check")
    assert result.returncode == 0, result.stderr
    assert f"SQLite {sqlite3.sqlite_version}" in result.stdout
    assert "Qt 6." in result.stdout
    assert "WordLens setup check passed." in result.stdout
    assert not list(tmp_path.iterdir())


def test_invalid_flag(tmp_path):
    result = invoke(tmp_path, "--unknown")
    assert result.returncode == 2


def test_runtime_failure(monkeypatch, caplog):
    from wordlens.__main__ import main

    def fail():
        raise sqlite3.OperationalError("Simulated database failure")

    monkeypatch.setattr(sqlite3, "connect", fail)
    assert main(["--check"]) == 1
    assert "WordLens could not start" in caplog.text


@pytest.fixture(scope="module")
def app():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication(["WordLens tests"])


def test_setup_window(app, tmp_path):
    import ctypes
    from ctypes import wintypes
    from unittest.mock import Mock

    from wordlens.diagnostics import check_runtime
    from wordlens.session import load_shortcut, preferences
    from wordlens.ui.startup import StartupWindow

    api = Mock()
    window = StartupWindow(check_runtime(), preferences(tmp_path), lambda hwnd: api)
    window.show()
    app.processEvents()
    assert window.isVisible()
    assert window.windowTitle() == "WordLens"
    pixmap = window.windowIcon().pixmap(40, 40)
    assert not pixmap.isNull()
    image = pixmap.toImage()
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(8, 8).alpha() > 0
    assert "Ctrl+M" in window.status.text()

    msg = wintypes.MSG()
    msg.message, msg.wParam, msg.lParam = 0x0312, window.binding.token, (77 << 16) | 2
    window.showMinimized()
    app.processEvents()
    assert window.nativeEvent(b"windows_generic_MSG", ctypes.addressof(msg)) == (True, 0)
    assert window.counter.text() == "1"
    assert window.isMinimized()
    window.showNormal()
    window.modifier.setCurrentText("Ctrl+Shift")
    api.register.side_effect = OSError(1409, "Conflict")
    window.apply_button.click()
    assert "already in use" in window.error.text()
    assert str(load_shortcut(preferences(tmp_path))) == "Ctrl+M"
    assert "Ctrl+M" in window.status.text()
    api.register.side_effect = None
    window.apply_button.click()
    assert str(load_shortcut(preferences(tmp_path))) == "Ctrl+Shift+M"
    assert window.error.isHidden()
    window.close_button.click()
    app.processEvents()
    assert not window.isVisible()
    assert window.binding.active is None
    assert api.unregister.call_count == 2


def test_conflict_on_startup(app, tmp_path):
    from unittest.mock import Mock

    from wordlens.diagnostics import check_runtime
    from wordlens.session import preferences
    from wordlens.ui.startup import StartupWindow

    api = Mock()
    api.register.side_effect = [OSError(1409, "Conflict"), None]
    window = StartupWindow(check_runtime(), preferences(tmp_path), lambda hwnd: api)
    assert window.binding.active is None
    assert not window.error.isHidden()
    window.key.setCurrentText("7")
    window.apply_button.click()
    assert "Ctrl+7" in window.status.text()
    assert window.error.isHidden()
    window.close()


def test_capture_and_manual_entry(app, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from wordlens.diagnostics import check_runtime
    from wordlens.capture.policy import Result
    from wordlens.capture.client import SelectionClient
    from wordlens.session import preferences
    from wordlens.ui.startup import StartupWindow

    monkeypatch.setattr("wordlens.ui.startup.reader_problem", lambda folder: "")
    monkeypatch.setitem(sys.modules, "win32gui", SimpleNamespace(GetForegroundWindow=lambda: 987))
    client = SelectionClient()
    client.request = Mock()
    window = StartupWindow(check_runtime(), preferences(tmp_path), lambda hwnd: Mock(), client)
    window.showMinimized()
    window.activated.emit()
    client.request.assert_called_once_with(987, int(window.winId()), False)
    client.finished.emit(Result("Ephemeral", "Windows selection"))
    assert window.selection.text() == "Ephemeral"
    assert window.isMinimized()
    assert "Off" in window.fallback.text()
    window.fallback.click()
    assert "On" in window.fallback.text()
    assert preferences(tmp_path).value("clipboardFallback", type=bool)
    window.activated.emit()
    assert client.request.call_args.args[-1] is True
    client.finished.emit(Result())
    assert window.selection.text() == "No word selected"
    window.activated.emit()
    window.manual.setText("  Well-known! ")
    window.use_word.click()
    client.finished.emit(Result("stale", "Windows selection"))
    assert window.selection.text() == "Well-known"
    assert window.source.text() == "Manual entry"
    window.close()


def test_worker_round_trip_and_timeout(app):
    from PySide6.QtCore import QEventLoop, QTimer
    from wordlens.capture.client import SelectionClient
    from wordlens.capture.policy import TIMEOUT

    client = SelectionClient()
    loop = QEventLoop()
    results = []
    client.finished.connect(results.append)
    client.finished.connect(loop.quit)
    client.process.setArguments(["-u", "-c",
        "import sys,json,time; input(); print(json.dumps(dict(text='ok',status='test'))); "
        "input(); time.sleep(10)"])
    guard = QTimer()
    guard.setSingleShot(True)
    guard.timeout.connect(loop.quit)
    guard.start(6000)
    try:
        client.request(1, 2, False)
        loop.exec()
        assert results and results[0].text == "ok"
        client.request(1, 2, False)
        client.timer.start(50)
        loop.exec()
        assert results[-1].status == TIMEOUT
    finally:
        client.shutdown()
