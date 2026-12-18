"""Per-user startup lock and shortcut preference."""

from pathlib import Path

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths

from wordlens.hotkey import Shortcut


def config_folder() -> Path:
    root = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    folder = Path(root) / "WordLens"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def acquire_lock(folder: Path) -> QLockFile | None:
    lock = QLockFile(str(folder / "session.lock"))
    lock.setStaleLockTime(0)
    if lock.tryLock(0):
        return lock
    if lock.error() == QLockFile.LockError.LockFailedError:
        return None
    raise OSError(f"Cannot create the WordLens lock in {folder}")


def preferences(folder: Path) -> QSettings:
    return QSettings(str(folder / "shortcuts.ini"), QSettings.Format.IniFormat)


def load_shortcut(settings: QSettings) -> Shortcut:
    try:
        return Shortcut.parse(str(settings.value("shortcut", "Ctrl+M")))
    except ValueError:
        return Shortcut()
