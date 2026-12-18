"""Short-lived clipboard fallback. No clipboard listener or clipboard history."""

from contextlib import contextmanager
from time import monotonic, sleep

from wordlens.capture.policy import (
    CHANGED, CLIPBOARD_BUSY, RESTORE_ERROR, Result, normalize,
)

try:
    from pywintypes import error as Win32Error
except ImportError:  # Portable tests use a fake clipboard.
    Win32Error = OSError

# Standard text, OEM text, Unicode text and locale. Preserve only plain text.
PLAIN_FORMATS = {1, 7, 13, 16}
UNICODE = 13


@contextmanager
def opened(clipboard, owner):
    deadline = monotonic() + 0.12
    while True:
        try:
            clipboard.OpenClipboard(owner)
            break
        except (OSError, Win32Error):
            if monotonic() >= deadline:
                raise
            sleep(0.01)
    try:
        yield
    finally:
        clipboard.CloseClipboard()


def snapshot(clipboard):
    formats = set()
    current = clipboard.EnumClipboardFormats(0)
    while current:
        formats.add(current)
        current = clipboard.EnumClipboardFormats(current)
    if not formats:
        return None
    if not formats <= PLAIN_FORMATS or UNICODE not in formats:
        raise ValueError("Non-text clipboard")
    prior = clipboard.GetClipboardData(UNICODE)
    if not isinstance(prior, str) or len(prior) > 262144:
        raise ValueError("Unsupported clipboard size")
    return prior


def copy_selection(clipboard, owner, send, still_focused, owns_copy, timeout=0.6):
    try:
        with opened(clipboard, owner):
            prior = snapshot(clipboard)
            before = clipboard.GetClipboardSequenceNumber()
    except (OSError, Win32Error, TypeError, ValueError):
        return Result(status=CLIPBOARD_BUSY)

    if not still_focused():
        return Result(status=CHANGED)
    if clipboard.GetClipboardSequenceNumber() != before:
        return Result(status=CLIPBOARD_BUSY)
    if not send():
        return Result(status="Copy unavailable. Type a word below.")

    deadline = monotonic() + timeout
    while True:
        changed = clipboard.GetClipboardSequenceNumber()
        if changed != before:
            break
        if monotonic() >= deadline:
            return Result(status="No fresh copy received. Check the clipboard or type a word.")
        sleep(0.01)

    # Check ownership and restore within one lock, so a later copy cannot be erased.
    try:
        with opened(clipboard, owner):
            if (clipboard.GetClipboardSequenceNumber() != changed
                    or not owns_copy(clipboard.GetClipboardOwner())):
                return Result(status="Clipboard changed elsewhere. Its latest contents were kept.")
            if not clipboard.IsClipboardFormatAvailable(UNICODE):
                return Result(status="No text was copied. Check the clipboard before pasting.")
            try:
                text = clipboard.GetClipboardData(UNICODE)
            finally:
                stable = clipboard.GetClipboardSequenceNumber() == changed
                if stable:
                    clipboard.EmptyClipboard()
                    if prior is not None:
                        clipboard.SetClipboardText(prior, UNICODE)
            if not stable:
                return Result(status=CLIPBOARD_BUSY)
    except (OSError, Win32Error, TypeError, ValueError):
        return Result(status=RESTORE_ERROR)
    if not still_focused():
        return Result(status=CHANGED)
    return normalize(text, "Clipboard fallback")
