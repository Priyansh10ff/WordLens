from hashlib import sha256
from pathlib import Path
import shutil

import pytest

from scripts import clean


def tree(root):
    package = Path(__file__).resolve().parents[1]
    for name in ("Start-WordLens.cmd",):
        shutil.copy2(package / name, root / name)
    for name in ("wordlens", "scripts", "requirements"):
        shutil.copytree(package / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))


def test_cleanup_preserves_changes_and_removes_only_recognized_files(tmp_path, monkeypatch):
    tree(tmp_path)
    previous = b"previous\n"
    monkeypatch.setitem(clean.MOVED, "main.py", ("wordlens/__main__.py", [sha256(previous).hexdigest()]))
    old = tmp_path / "main.py"
    old.write_bytes(b"previous\r\n")
    protected = ["wordlens/clipboard.py", ".git/config", ".venv/local", "notes.txt",
                 "__pycache__/notes.txt", ".pytest_cache/v/cache/local.json"]
    for name in protected:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("preserve")
    cache = tmp_path / "__pycache__/old.pyc"
    cache.touch()
    clean.clean(tmp_path)
    clean.clean(tmp_path)
    assert not old.exists() and not cache.exists()
    for name in protected:
        assert (tmp_path / name).read_text() == "preserve"


def test_partial_update_does_not_remove_any_files(tmp_path):
    tree(tmp_path)
    (tmp_path / "wordlens/capture/client.py").unlink()
    cache = tmp_path / "__pycache__/old.pyc"
    cache.parent.mkdir()
    cache.touch()
    with pytest.raises(ValueError, match="client.py"):
        clean.clean(tmp_path)
    assert cache.exists()
