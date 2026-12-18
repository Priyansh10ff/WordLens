"""Simulated clipboard only. These tests never read the desktop clipboard."""

from unittest.mock import Mock

import pytest

from wordlens.capture.clipboard import copy_selection
from wordlens.capture.policy import CLIPBOARD_BUSY, CHANGED, RESTORE_ERROR, Result


class Clipboard:
    def __init__(self, original="original"):
        self.text = original
        self.formats = [1, 7, 13, 16] if original is not None else []
        self.owner = 20
        self.sequence = 1
        self.locked = False

    def OpenClipboard(self, hwnd):
        assert not self.locked
        self.locked = True

    def CloseClipboard(self):
        assert self.locked
        self.locked = False

    def EnumClipboardFormats(self, current):
        return dict(zip([0] + self.formats, self.formats + [0]))[current]

    def GetClipboardData(self, fmt):
        assert self.locked and fmt == 13
        return self.text

    def IsClipboardFormatAvailable(self, fmt):
        return fmt in self.formats

    def GetClipboardSequenceNumber(self):
        return self.sequence

    def GetClipboardOwner(self):
        return self.owner

    def EmptyClipboard(self):
        assert self.locked
        self.text = None
        self.formats = []
        self.sequence += 1

    def SetClipboardText(self, text, fmt):
        assert self.locked and fmt == 13
        self.formats = [13]
        self.text = text
        self.sequence += 1

    def copy(self):
        assert not self.locked
        self.sequence += 1
        self.text = "chosen!"
        self.formats = [13, 50000]
        return True


def attempt(cb, send=None, focused=lambda: True):
    return copy_selection(cb, 10, send or cb.copy, focused, lambda hwnd: hwnd == 20, timeout=0)


@pytest.mark.parametrize("prior", [None, "", "chosen!", "saved text"])
def test_restore_plain_or_empty(prior):
    cb = Clipboard(prior)
    assert attempt(cb) == Result("chosen", "Clipboard fallback")
    assert cb.text == prior and not cb.locked


@pytest.mark.parametrize("fmt", [2, 15, 49000])
def test_image_file_or_rich_content_skipped(fmt):
    cb = Clipboard()
    cb.formats.append(fmt)
    send = Mock()
    assert attempt(cb, send).status == CLIPBOARD_BUSY
    send.assert_not_called()
    assert not cb.locked


def test_no_new_copy_never_returns_stale_text():
    cb = Clipboard()
    assert not attempt(cb, lambda: True).text
    assert cb.text == "original"


def test_changed_ownership_never_restored():
    cb = Clipboard()
    cb.owner = 99
    assert not attempt(cb).text
    assert cb.text == "chosen!"


def test_changed_before_copy_is_preserved():
    cb = Clipboard()
    send = Mock()
    assert attempt(cb, send, cb.copy).status == CLIPBOARD_BUSY
    send.assert_not_called()
    assert cb.text == "chosen!"


def test_target_switch_restores_previous_text():
    cb = Clipboard()
    assert attempt(cb, focused=Mock(side_effect=[True, False])).status == CHANGED
    assert cb.text == "original"


def test_restore_failure_is_visible():
    cb = Clipboard()
    cb.SetClipboardText = Mock(side_effect=OSError("unavailable"))
    assert attempt(cb).status == RESTORE_ERROR
    assert not cb.locked
