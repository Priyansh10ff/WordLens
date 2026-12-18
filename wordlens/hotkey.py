"""One Win32 registration at a time, owned by the main Qt window."""

import ctypes
import logging
from ctypes import wintypes
from dataclasses import dataclass
from string import ascii_uppercase, digits

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFIERS = {"Ctrl": 2, "Ctrl+Shift": 6, "Ctrl+Alt": 3, "Alt+Shift": 5, "Ctrl+Alt+Shift": 7}
KEYS = ascii_uppercase + digits


@dataclass(frozen=True)
class Shortcut:
    modifier: str = "Ctrl"
    key: str = "M"

    def __post_init__(self):
        if self.modifier not in MODIFIERS or len(self.key) != 1 or self.key not in KEYS:
            raise ValueError("Unsupported shortcut")

    def __str__(self):
        return f"{self.modifier}+{self.key}"

    @classmethod
    def parse(cls, text: str):
        modifier, _, key = text.rpartition("+")
        return cls(modifier, key)

    @property
    def message_data(self):
        return (ord(self.key) << 16) | MODIFIERS[self.modifier]


class WindowsAPI:
    def __init__(self, hwnd: int):
        self.hwnd = hwnd
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.RegisterHotKey.argtypes = [
            wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT
        ]
        self.user32.RegisterHotKey.restype = wintypes.BOOL
        self.user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.UnregisterHotKey.restype = wintypes.BOOL

    def register(self, token, shortcut):
        flags = MODIFIERS[shortcut.modifier] | MOD_NOREPEAT
        if not self.user32.RegisterHotKey(self.hwnd, token, flags, ord(shortcut.key)):
            raise ctypes.WinError(ctypes.get_last_error())

    def unregister(self, token):
        if not self.user32.UnregisterHotKey(self.hwnd, token):
            raise ctypes.WinError(ctypes.get_last_error())


class Hotkey:
    """Keep the old binding active if Windows rejects a replacement."""

    def __init__(self, api):
        self.api = api
        self.active: Shortcut | None = None
        self.token = 0
        self._registered = set()

    def _release(self, token):
        self.api.unregister(token)
        self._registered.remove(token)

    def bind(self, shortcut: Shortcut):
        if shortcut == self.active:
            return
        token = next(i for i in range(0x5700, 0x6000) if i not in self._registered)
        self.api.register(token, shortcut)
        self._registered.add(token)
        if self.active is not None:
            try:
                self._release(self.token)
            except OSError:
                self._release(token)
                raise
        self.token, self.active = token, shortcut

    def matches(self, address: int) -> bool:
        if not self.active or not address:
            return False
        msg = wintypes.MSG.from_address(address)
        return (msg.message == WM_HOTKEY and msg.wParam == self.token
                and (msg.lParam & ~MOD_NOREPEAT) == self.active.message_data)

    def close(self):
        self.active = None
        for token in self._registered.copy():
            try:
                self._release(token)
            except OSError:
                logging.exception("Could not unregister WordLens shortcut")
