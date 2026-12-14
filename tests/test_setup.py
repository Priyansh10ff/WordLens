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
        [sys.executable, str(ROOT / "main.py"), *args],
        cwd=tmp_path, capture_output=True, text=True, timeout=20,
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
    from main import main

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


def test_setup_window(app):
    from PySide6.QtWidgets import QLabel, QPushButton

    from wordlens.diagnostics import check_runtime
    from wordlens.ui.startup import StartupWindow

    info = check_runtime()
    window = StartupWindow(info)
    window.show()
    app.processEvents()
    assert window.isVisible()
    assert window.windowTitle() == "WordLens"
    pixmap = window.windowIcon().pixmap(40, 40)
    assert not pixmap.isNull()
    image = pixmap.toImage()
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(8, 8).alpha() > 0
    labels = {label.text() for label in window.findChildren(QLabel)}
    assert "Setup complete" in labels
    for name, version in info.rows():
        assert {name, version} <= labels
    window.findChild(QPushButton).click()
    app.processEvents()
    assert not window.isVisible()
