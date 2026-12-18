from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock
import json
import sys

import pytest

from wordlens.capture.worker import serve
from wordlens.capture.policy import (
    CHANGED, COPY_OFF, EMPTY, MAX_CHARS, PROTECTED, TOO_LONG, UNAVAILABLE, UNSUPPORTED,
    Result, capture, normalize,
)
from wordlens.capture.windows import read_range


@pytest.mark.parametrize(("raw", "clean"), [
    ('  “Ephemeral,”  ', 'Ephemeral'), ("don't", "don't"),
    ("well-known", "well-known"), ("a   short\tphrase", "a short phrase"),
    ("cafe\u0301", "café"), ("\t", ""), ("...", ""),
    ("first\nsecond", ""), ("a" * 81, ""), ("one two three four five six", ""),
    ("hello@sample.com", ""), ("12345", ""), ("abc\u202edef", ""),
])
def test_normalize(raw, clean):
    assert normalize(raw, "Manual").text == clean


def backend(text):
    reader = Mock()
    reader.foreground.return_value = 11
    reader.focus.return_value.CurrentIsPassword = False
    reader.selected.return_value = text
    reader.may_copy.return_value = True
    return reader


def test_direct_selection_before_clipboard():
    reader = backend(" ephemeral. ")
    assert capture(reader, 11, 22, True) == Result("ephemeral", "Windows selection")
    reader.copy.assert_not_called()


@pytest.mark.parametrize(("raw", "expected"), [("", EMPTY), ("x"*81, TOO_LONG)])
def test_empty_and_oversized_selection_never_triggers_copy(raw, expected):
    reader = backend(raw)
    assert capture(reader, 11, 22, True).status == expected
    reader.copy.assert_not_called()


def test_password_never_read():
    reader = backend("dummy")
    reader.focus.return_value.CurrentIsPassword = True
    assert capture(reader, 11, 22, True).status == PROTECTED
    reader.selected.assert_not_called()
    reader.copy.assert_not_called()


def test_foreground_change_and_unavailable_focus():
    reader = backend("outdated")
    reader.foreground.side_effect = [11, 99, 11]
    assert capture(reader, 11, 22, True).status == CHANGED
    reader.focus.return_value = None
    assert capture(reader, 11, 22, True).status == UNAVAILABLE
    reader.copy.assert_not_called()


def test_only_use_fallback_with_permission_and_supported_target():
    reader = backend(None)
    assert capture(reader, 11, 22, False).status == COPY_OFF
    reader.may_copy.return_value = False
    assert capture(reader, 11, 22, True).status == UNSUPPORTED
    reader.copy.assert_not_called()
    reader.may_copy.return_value = True
    reader.copy.return_value = Result("chosen", "Clipboard fallback")
    assert capture(reader, 11, 22, True).text == "chosen"


def test_uia_request_is_bounded_and_disjoint_ranges_rejected():
    element = Mock()
    pattern = element.GetCurrentPattern.return_value.QueryInterface.return_value
    selection = pattern.GetSelection.return_value
    selection.Length = 1
    region = selection.GetElement.return_value
    region.GetText.return_value = "valid"
    uia = SimpleNamespace(IUIAutomationTextPattern=object)
    assert read_range(element, uia) == "valid"
    region.GetText.assert_called_once_with(MAX_CHARS + 1)
    selection.Length = 2
    with pytest.raises(ValueError):
        read_range(element, uia)
    selection.Length = 0
    assert read_range(element, uia) == ""
    element.GetCurrentPattern.return_value = None
    assert read_range(element, uia) is None


def test_worker_recovers_and_never_prints_provider_errors():
    reader = backend("word")
    reader.selected.side_effect = [RuntimeError("private data"), "word"]
    out = StringIO()
    serve(reader, ['{"hwnd":11,"owner":22,"allow_copy":false}'] * 2, out)
    assert "private data" not in out.getvalue()
    first, second = map(json.loads, out.getvalue().splitlines())
    assert first["text"] == "" and second["text"] == "word"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows UI Automation")
def test_windows_reader_loads():
    import subprocess
    result = subprocess.run([sys.executable, "-m", "wordlens.capture.worker", "--check"],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert "Selection reader ready" in result.stdout


def test_link_selection_can_come_from_document():
    from wordlens.capture.windows import WindowsReader

    reader = WindowsReader.__new__(WindowsReader)
    reader.com_error = OSError
    reader.client = Mock()
    reader.uia = SimpleNamespace(IUIAutomationTextPattern=object)
    link = Mock(CurrentProcessId=3, CurrentControlType=50005, CurrentIsPassword=False)
    link.GetCurrentPattern.return_value = None
    doc = Mock(CurrentProcessId=3, CurrentControlType=50030, CurrentIsPassword=False)
    reader.client.ControlViewWalker.GetParentElement.return_value = doc
    pattern = doc.GetCurrentPattern.return_value.QueryInterface.return_value
    ranges = pattern.GetSelection.return_value
    ranges.Length = 1
    ranges.GetElement.return_value.GetText.return_value = "selected"
    assert reader.selected(link) == "selected"
    doc.CurrentIsPassword = True
    with pytest.raises(ValueError):
        reader.selected(link)


def test_copy_allowlist_excludes_terminals(monkeypatch):
    from wordlens.capture.windows import WindowsReader
    reader = WindowsReader.__new__(WindowsReader)
    reader.pid = lambda hwnd: 10
    element = SimpleNamespace(CurrentControlType=50030)
    monkeypatch.setattr("wordlens.capture.windows.executable_name", lambda pid: "code.exe")
    assert not reader.may_copy(element, 1)
    monkeypatch.setattr("wordlens.capture.windows.executable_name", lambda pid: "chrome.exe")
    assert reader.may_copy(element, 1)
    element.CurrentControlType = 50000
    assert not reader.may_copy(element, 1)


def test_browser_pane_uses_document_under_cursor_only_in_active_window(monkeypatch):
    from wordlens.capture.windows import WindowsReader

    reader = WindowsReader.__new__(WindowsReader)
    reader.com_error = OSError
    reader.client = Mock()
    reader.client.ControlViewWalker.GetParentElement.return_value = None
    reader.gui = Mock()
    reader.gui.GetForegroundWindow.return_value = 7
    reader.gui.GetCursorPos.return_value = (10, 50)
    reader.gui.WindowFromPoint.return_value = 8
    reader.gui.GetAncestor.return_value = 7
    reader.pid = lambda hwnd: 3
    reader.uia = SimpleNamespace(IUIAutomationTextPattern=object, tagPOINT=lambda x,y: (x,y))
    monkeypatch.setattr("wordlens.capture.windows.executable_name", lambda pid: "chrome.exe")
    pane = Mock(CurrentProcessId=3, CurrentControlType=50033, CurrentIsPassword=False)
    pane.GetCurrentPattern.return_value = None
    doc = Mock(CurrentProcessId=3, CurrentControlType=50030, CurrentIsPassword=False)
    reader.client.ElementFromPoint.return_value = doc
    pattern = doc.GetCurrentPattern.return_value.QueryInterface.return_value
    ranges = pattern.GetSelection.return_value
    ranges.Length = 1
    ranges.GetElement.return_value.GetText.return_value = "ephemeral"
    assert reader.selected(pane) == "ephemeral"
    assert reader.may_copy(pane, 7)
    reader.gui.GetAncestor.return_value = 99
    assert reader.selected(pane) is None
    reader.client.ElementFromPoint.assert_called_once()
    reader.gui.GetAncestor.return_value = 7
    doc.CurrentProcessId = 32
    assert reader.selected(pane) is None


def test_secondary_text_pattern_and_empty_range_priority():
    from wordlens.capture.windows import WindowsReader

    reader = WindowsReader.__new__(WindowsReader)
    reader.uia = SimpleNamespace(IUIAutomationTextPattern=object)
    reader.com_error = OSError
    doc = Mock(CurrentControlType=50030)
    pattern = Mock()
    ranges = pattern.QueryInterface.return_value.GetSelection.return_value
    ranges.Length = 1
    ranges.GetElement.return_value.GetText.return_value = "chosen"
    doc.GetCurrentPattern.side_effect = [OSError(), pattern]
    assert reader.selected(doc) == "chosen"
    assert [c.args[0] for c in doc.GetCurrentPattern.call_args_list] == [10014, 10024]
    doc.GetCurrentPattern.side_effect = [pattern]
    ranges.Length = 0
    assert reader.selected(doc) == ""
