"""Check the installed runtime without creating personal files."""

import platform
import sqlite3
from contextlib import closing
from dataclasses import dataclass

from PySide6.QtCore import qVersion


@dataclass(frozen=True)
class RuntimeInfo:
    python: str
    qt: str
    sqlite: str

    def rows(self) -> tuple[tuple[str, str], ...]:
        return (("Python", self.python), ("Qt", self.qt), ("SQLite", self.sqlite))


def runtime_info() -> RuntimeInfo:
    """Read version labels for the window without opening a database."""
    return RuntimeInfo(platform.python_version(), qVersion(), sqlite3.sqlite_version)


def check_runtime() -> RuntimeInfo:
    with closing(sqlite3.connect(":memory:")) as connection:
        sqlite_version, = connection.execute("SELECT sqlite_version()").fetchone()
    return RuntimeInfo(platform.python_version(), qVersion(), sqlite_version)
