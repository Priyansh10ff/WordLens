"""Selection policy shared by the Windows reader and manual entry."""

import re
import unicodedata
from dataclasses import dataclass

MAX_CHARS = 80
MAX_WORDS = 5
EMPTY = "Select a word first, or type one below."
UNAVAILABLE = "Selection unavailable. Type a word below."
PROTECTED = "Protected field. Selection skipped."
CHANGED = "The active window changed. Select the word again."
TOO_LONG = f"Select up to {MAX_WORDS} words and {MAX_CHARS} characters."
UNSUPPORTED = "This control does not support selection. Type a word below."
COPY_OFF = "Direct selection failed. Enable clipboard fallback below and try again."
CLIPBOARD_BUSY = "Clipboard left untouched. Type a word below."
TIMEOUT = "The app took too long to respond. Try again or type a word."
RESTORE_ERROR = "Clipboard restoration failed. Check the clipboard before pasting."


@dataclass(frozen=True)
class Result:
    text: str = ""
    status: str = EMPTY


def normalize(text: str, source: str) -> Result:
    if len(text) > MAX_CHARS:
        return Result(status=TOO_LONG)
    value = unicodedata.normalize("NFC", text).strip()
    if any(c in value for c in "\r\n\u2028\u2029"):
        return Result(status=TOO_LONG)
    value = " ".join(value.split())
    value = value.strip(" \t.,!?:;()[]{}<>“”‘’\"'«»…—–")
    if not value:
        return Result()
    if len(value.split()) > MAX_WORDS:
        return Result(status=TOO_LONG)
    if (not any(c.isalpha() for c in value)
            or not re.fullmatch(r"[\w .’'‐‑+-]+", value)):
        return Result(status="Choose a word or short phrase.")
    return Result(value, source)


def capture(reader, hwnd, owner, allow_copy):
    """Only the unsupported path may use copy. A known empty range stops here."""
    if not hwnd or hwnd == owner or reader.foreground() != hwnd:
        return Result(status=CHANGED)
    focus = reader.focus(hwnd)
    if not focus:
        return Result(status=UNAVAILABLE)
    if focus.CurrentIsPassword:
        return Result(status=PROTECTED)
    text = reader.selected(focus)
    if reader.foreground() != hwnd:
        return Result(status=CHANGED)
    if text is not None:
        return normalize(text, "Windows selection")
    if not reader.may_copy(focus, hwnd):
        return Result(status=UNSUPPORTED)
    if not allow_copy:
        return Result(status=COPY_OFF)
    return reader.copy(focus, hwnd, owner)
