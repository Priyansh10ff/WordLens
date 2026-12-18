"""Regression tests for copy-in updates and task separation."""

from pathlib import Path
from unittest.mock import Mock
import logging

from wordlens.__main__ import main, startup_error
from wordlens.capture.client import reader_problem

ROOT = Path(__file__).resolve().parents[1]


def test_launcher_only_starts_the_app():
    start = (ROOT / "Start-WordLens.cmd").read_text().lower()
    assert "pythonw.exe" in start and "-m wordlens" in start
    for token in ("extract", "pip ", "pytest", "--check", "requirements", "reader.py"):
        assert token not in start
    setup = (ROOT / "scripts/Setup-WordLens.cmd").read_text().lower()
    tests = (ROOT / "scripts/Test-WordLens.cmd").read_text().lower()
    assert "pip install" in setup and "pytest" not in setup
    assert "pytest" in tests and "pip install" not in tests


def test_no_diagnostics_on_normal_start(monkeypatch):
    check = Mock(side_effect=AssertionError("unexpected check"))
    run = Mock(return_value=0)
    monkeypatch.setattr("wordlens.diagnostics.check_runtime", check)
    monkeypatch.setattr("wordlens.ui.startup.run", run)
    assert main([]) == 0
    check.assert_not_called()
    run.assert_called_once()


def test_missing_source_reports_path(caplog):
    with caplog.at_level(logging.ERROR):
        assert startup_error(ModuleNotFoundError(name="wordlens.hotkey")) == 1
        assert "wordlens/hotkey.py" in caplog.text
        assert startup_error(FileNotFoundError(2, "missing", "wordlens/ui/mark.svg")) == 1
        assert "wordlens/ui/mark.svg" in caplog.text


def test_missing_worker_is_named(tmp_path):
    for filename in ("worker.py", "windows.py", "clipboard.py", "policy.py"):
        assert f"wordlens/capture/{filename}" in reader_problem(tmp_path)
        (tmp_path / filename).touch()
