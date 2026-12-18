"""Registration lifecycle and matching without grabbing the user's keyboard."""

import ctypes
from ctypes import wintypes
from unittest.mock import Mock

import pytest

from wordlens.hotkey import Hotkey, Shortcut, WindowsAPI, WM_HOTKEY
from wordlens.session import acquire_lock, load_shortcut, preferences


def test_binding_flags_and_cleanup(monkeypatch):
    dll = Mock()
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: dll, raising=False)
    binding = Hotkey(WindowsAPI(123))
    binding.bind(Shortcut())
    binding.bind(Shortcut())
    dll.RegisterHotKey.assert_called_once_with(123, binding.token, 0x4002, 0x4D)
    binding.close()
    binding.close()
    dll.UnregisterHotKey.assert_called_once_with(123, binding.token)


def test_change_then_ignore_old_messages():
    api = Mock()
    binding = Hotkey(api)
    binding.bind(Shortcut())
    old = binding.token
    binding.bind(Shortcut("Ctrl+Shift", "D"))
    api.unregister.assert_called_once_with(old)
    msg = wintypes.MSG()
    msg.message, msg.wParam, msg.lParam = WM_HOTKEY, old, (68 << 16) | 6
    assert not binding.matches(ctypes.addressof(msg))
    msg.wParam = binding.token
    assert binding.matches(ctypes.addressof(msg))
    msg.lParam = 0
    assert not binding.matches(ctypes.addressof(msg))
    msg.lParam, msg.message = (68 << 16) | 6, 0x100
    assert not binding.matches(ctypes.addressof(msg))
    binding.close()
    assert not binding.matches(ctypes.addressof(msg))


def test_rollback_when_release_fails():
    api = Mock()
    binding = Hotkey(api)
    binding.bind(Shortcut())
    original = binding.token
    api.unregister.side_effect = [OSError("failed release"), None, None]
    with pytest.raises(OSError):
        binding.bind(Shortcut("Ctrl+Alt", "7"))
    assert binding.token == original and binding.active == Shortcut()
    assert api.unregister.call_args.args == (api.register.call_args.args[0],)
    binding.close()


def test_session_lock(tmp_path):
    first = acquire_lock(tmp_path)
    assert first is not None
    assert acquire_lock(tmp_path) is None
    first.unlock()
    second = acquire_lock(tmp_path)
    assert second is not None
    second.unlock()


def test_fallback_for_invalid_preference(tmp_path):
    settings = preferences(tmp_path)
    settings.setValue("shortcut", "Ctrl+Unknown")
    assert load_shortcut(settings) == Shortcut()
    assert str(Shortcut.parse("Ctrl+Alt+Shift+9")) == "Ctrl+Alt+Shift+9"
