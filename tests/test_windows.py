"""Verify real Windows message delivery separately from Qt's offscreen tests."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 integration")
def test_windows_shortcut(tmp_path):
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, QT_QPA_PLATFORM="windows", PYTHONPATH=str(root))
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), str(tmp_path)],
        cwd=root,
        env=env, text=True, capture_output=True, timeout=20,
    )
    if result.returncode == 77:
        pytest.skip("All temporary test combinations were unavailable")
    assert result.returncode == 0, result.stdout + result.stderr


def windows_probe(folder):
    import ctypes
    from ctypes import wintypes
    from time import monotonic

    from PySide6.QtWidgets import QApplication
    from wordlens.diagnostics import check_runtime
    from wordlens.hotkey import WindowsAPI, WM_HOTKEY
    from wordlens.session import preferences
    from wordlens.ui.startup import StartupWindow

    app = QApplication(["WordLens test"])
    settings = preferences(folder)
    settings.setValue("shortcut", "Ctrl+Alt+Shift+0")
    window = StartupWindow(check_runtime(), settings)
    binding = window.binding
    try:
        for key in "123456789":
            if binding.active:
                break
            window.key.setCurrentText(key)
            window.apply()
        if not binding.active:
            if "already in use" in window.error.text():
                return 77
            raise RuntimeError(window.error.text())
        hwnd = int(window.winId())
        shortcut = binding.active
        post = ctypes.WinDLL("user32", use_last_error=True).PostMessageW
        post.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        post.restype = wintypes.BOOL
        if not post(hwnd, WM_HOTKEY, binding.token, shortcut.message_data):
            raise ctypes.WinError(ctypes.get_last_error())
        end = monotonic() + 2
        while not window.count and monotonic() < end:
            app.processEvents()
        assert window.count == 1, "The Windows message did not reach the Qt window"
        binding.close()
        other = WindowsAPI(hwnd)
        other.register(0x5500, shortcut)
        other.unregister(0x5500)
        return 0
    finally:
        binding.close()
        window.close()


if __name__ == "__main__":
    sys.exit(windows_probe(Path(sys.argv[1])))
