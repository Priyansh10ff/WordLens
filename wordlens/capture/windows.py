"""UI Automation and optional copy support, used only in a separate Windows process."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from time import monotonic, sleep

from wordlens.capture.clipboard import copy_selection
from wordlens.capture.policy import MAX_CHARS, Result


EDIT, LINK, TEXT, CUSTOM, GROUP, DOCUMENT, PANE = 50004, 50005, 50020, 50025, 50026, 50030, 50033
CONTENT = {LINK, TEXT, CUSTOM, GROUP, PANE}
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe"}


def automation():
    # The worker owns its COM apartment. Import comtypes after setting the model.
    import sys
    sys.coinit_flags = 0
    import comtypes.client

    path = Path(os.environ["SystemRoot"]) / "System32" / "UIAutomationCore.dll"
    uia = comtypes.client.GetModule(str(path))
    client = comtypes.client.CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
    return client, uia


def read_range(element, uia, pattern_id=10014):
    pattern = element.GetCurrentPattern(pattern_id)
    if not pattern:
        return None
    ranges = pattern.QueryInterface(uia.IUIAutomationTextPattern).GetSelection()
    if not ranges:
        return None
    if ranges.Length == 0:
        return ""
    if ranges.Length != 1:
        raise ValueError("Multiple disjoint selections")
    return ranges.GetElement(0).GetText(MAX_CHARS + 1) or ""


class KeyInput(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", ctypes.c_size_t)]


class MouseInput(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG),
                ("data", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class Data(ctypes.Union):
    _fields_ = [("key", KeyInput), ("mouse", MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("kind", wintypes.DWORD), ("data", Data)]


def send_copy():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    send = user32.SendInput
    send.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
    send.restype = wintypes.UINT
    # Send the four events in a single batch. Do not alter held modifiers.
    keys = [(0x11, 0), (0x43, 0), (0x43, 2), (0x11, 2)]
    batch = (Input * 4)(*(Input(1, Data(key=KeyInput(vk, 0, flags))) for vk, flags in keys))
    return send(len(batch), batch, ctypes.sizeof(Input)) == len(batch)


def executable_name(pid):
    import win32api
    # Query limited process information only for the optional copy allowlist.
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        query = ctypes.WinDLL("kernel32").QueryFullProcessImageNameW
        query.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                          ctypes.POINTER(wintypes.DWORD)]
        query.restype = wintypes.BOOL
        path = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(path))
        if query(int(handle), 0, path, ctypes.byref(length)):
            return Path(path.value).name.lower()
        return ""
    finally:
        handle.Close()


class WindowsReader:
    def __init__(self):
        self.client, self.uia = automation()
        import win32gui
        import win32process
        import comtypes
        self.gui = win32gui
        self.pid = lambda hwnd: win32process.GetWindowThreadProcessId(hwnd)[1]
        self.com_error = comtypes.COMError

    def foreground(self):
        return self.gui.GetForegroundWindow()

    def focus(self, hwnd):
        element = self.client.GetFocusedElement()
        if element and element.CurrentProcessId == self.pid(hwnd):
            return element
        return None

    def _range(self, element):
        # Some providers expose only TextPattern2. An empty selection is final.
        for pattern_id in (10014, 10024):
            try:
                value = read_range(element, self.uia, pattern_id)
            except self.com_error:
                continue
            if value is not None:
                return value
        return None

    def _document(self, node, pid):
        walker = self.client.ControlViewWalker
        for _ in range(12):
            if not node or node.CurrentProcessId != pid:
                break
            if node.CurrentIsPassword:
                raise ValueError("Protected ancestor")
            if node.CurrentControlType == DOCUMENT:
                return self._range(node)
            if node.CurrentControlType == EDIT:
                break
            node = walker.GetParentElement(node)
        return None

    def selected(self, element):
        text = self._range(element)
        if text is not None or element.CurrentControlType not in CONTENT:
            return text
        pid = element.CurrentProcessId
        try:
            text = self._document(element, pid)
        except self.com_error:
            text = None
        if text is not None or element.CurrentControlType not in (GROUP, PANE, CUSTOM):
            return text

        # Browsers can leave focus on the surrounding pane. Resolve only the
        # document under the cursor within this same foreground window.
        try:
            hwnd = self.foreground()
            if self.pid(hwnd) != pid or executable_name(pid) not in BROWSERS:
                return None
            point = self.gui.GetCursorPos()
            target = self.gui.WindowFromPoint(point)
            if not target or self.gui.GetAncestor(target, 2) != hwnd:
                return None
            hit = self.client.ElementFromPoint(self.uia.tagPOINT(*point))
            return self._document(hit, pid)
        except (self.com_error, AttributeError, TypeError, OSError):
            return None

    def may_copy(self, element, hwnd):
        kind = element.CurrentControlType
        name = executable_name(self.pid(hwnd))
        if name in BROWSERS:
            return kind in CONTENT or kind in (EDIT, DOCUMENT)
        return name == "notepad.exe" and kind in (EDIT, TEXT, DOCUMENT)

    def copy(self, element, hwnd, owner):
        import win32api
        import win32clipboard

        keys = (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x43)

        def held():
            return any(win32api.GetAsyncKeyState(k) & 0x8000 for k in keys)

        def same_target():
            if self.foreground() != hwnd:
                return False
            current = self.focus(hwnd)
            return bool(current and not current.CurrentIsPassword
                        and self.client.CompareElements(element, current))

        pid = self.pid(hwnd)
        deadline = monotonic() + 0.75
        while held():
            if monotonic() >= deadline:
                return Result(status="Release the shortcut keys and try again.")
            sleep(0.015)
        return copy_selection(
            win32clipboard, owner,
            lambda: self.foreground() == hwnd and not held() and send_copy(),
            same_target,
            lambda target: bool(target and self.pid(target) == pid),
        )
