"""Phase 0 setup confirmation. No keyboard or clipboard access."""

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wordlens import __version__
from wordlens.diagnostics import RuntimeInfo

STYLE = """
QWidget { background: #f7f8fc; color: #1a2139; font-size: 14px; }
QLabel#brand { font-size: 20px; font-weight: 700; }
QLabel#phase { color: #5045ce; font-size: 12px; font-weight: 700; }
QLabel#title { font-size: 27px; font-weight: 700; }
QLabel#description, QLabel#version { color: #55617a; }
QFrame#versions { background: white; border: 1px solid #dce0ed; border-radius: 12px; }
QFrame#versions QLabel { background: white; }
QLabel#number { color: #36435c; font-weight: 600; }
QPushButton { background: #5045ce; color: white; font-weight: 600;
              padding: 10px 24px; border-radius: 8px; border: 2px solid #5045ce; }
QPushButton:hover { background: #4036b4; }
QPushButton:focus { border-color: #241d78; }
"""


def _window_icon() -> QIcon:
    """Render the bundled mark without relying on SVG icon plugin discovery."""
    path = Path(__file__).with_name("mark.svg")
    renderer = QSvgRenderer(QByteArray(path.read_bytes()))
    if not renderer.isValid():
        raise ValueError(f"Invalid WordLens icon: {path}")

    icon = QIcon()
    for size in (16, 24, 32, 40, 48, 64, 80, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        with QPainter(pixmap) as painter:
            renderer.render(painter)
        icon.addPixmap(pixmap)
    return icon


class StartupWindow(QWidget):
    def __init__(self, info: RuntimeInfo) -> None:
        super().__init__()
        self.setWindowTitle("WordLens")
        icon = _window_icon()
        self.setWindowIcon(icon)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(434)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(10)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icon.pixmap(40, 40))
        header.addWidget(logo)
        header.addWidget(QLabel("WordLens", objectName="brand"))
        header.addStretch()
        header.addWidget(QLabel("PHASE 0", objectName="phase"))
        layout.addLayout(header)
        layout.addSpacing(12)
        layout.addWidget(QLabel("Setup complete", objectName="title"))
        description = QLabel(
            "The desktop window and in-memory database are working. "
            "Word lookup and shortcuts are planned for later phases.",
            objectName="description",
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        layout.addSpacing(6)

        panel = QFrame(objectName="versions")
        grid = QGridLayout(panel)
        grid.setContentsMargins(18, 16, 18, 16)
        grid.setVerticalSpacing(12)
        for row, (name, version) in enumerate(info.rows()):
            grid.addWidget(QLabel(name), row, 0)
            grid.addWidget(QLabel(version, objectName="number"), row, 1, Qt.AlignRight)
        layout.addWidget(panel)
        layout.addSpacing(8)
        footer = QHBoxLayout()
        footer.addWidget(QLabel(f"v{__version__}", objectName="version"))
        footer.addStretch()
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.close)
        footer.addWidget(close_button)
        layout.addLayout(footer)


def run(info: RuntimeInfo) -> int:
    app = QApplication(["WordLens"])
    app.setApplicationVersion(__version__)
    window = StartupWindow(info)
    window.show()
    return app.exec()
