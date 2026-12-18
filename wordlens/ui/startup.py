"""Selection preview, manual entry and global shortcut controls."""

import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, QTime, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QComboBox,
    QLineEdit,
    QMessageBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wordlens import __version__
from wordlens.diagnostics import RuntimeInfo
from wordlens.hotkey import KEYS, MODIFIERS, Hotkey, Shortcut, WindowsAPI
from wordlens.capture.policy import COPY_OFF, MAX_CHARS, Result, normalize
from wordlens.capture.client import SelectionClient, reader_problem
from wordlens.session import acquire_lock, config_folder, load_shortcut, preferences

STYLE = """
QWidget { background: #f7f8fc; color: #1a2139; font-size: 14px; }
QLabel#brand { font-size: 20px; font-weight: 700; }
QLabel#phase { color: #5045ce; font-size: 12px; font-weight: 700; }
QLabel#title { font-size: 27px; font-weight: 700; }
QLabel#description, QLabel#version { color: #55617a; }
QFrame#versions { background: white; border: 1px solid #dce0ed; border-radius: 12px; }
QFrame#versions QLabel { background: white; }
QLabel#selection { color: #201975; font-size: 22px; font-weight: 600; }
QLineEdit { background: white; border: 1px solid #c7ccde; border-radius: 7px; padding: 9px; }
QLineEdit:focus { border: 1px solid #5045ce; }
QLabel#number { color: #5045ce; font-size: 32px; font-weight: 700; }
QLabel#active { color: #08735b; font-size: 13px; font-weight: 600; }
QLabel#error { color: #a13428; }
QComboBox { background: white; border: 1px solid #c7ccde; border-radius: 7px;
            padding: 8px; min-width: 54px; }
QComboBox:focus { border: 1px solid #5045ce; }
QComboBox QAbstractItemView { selection-background-color: #5045ce; selection-color: white; }
QPushButton#fallback { text-align: left; background: #eeedff; color: #4036b4;
                       border: 1px solid #c2bfed; padding: 8px 12px; }
QPushButton#fallback:checked { background: #dcf6ee; color: #07563e; border-color: #68ae9c; }
QPushButton#fallback:focus { border: 2px solid #5045ce; }
QPushButton#close { background: #ebeafa; color: #4036b4; border-color: #ebeafa; }
QPushButton#close:hover { background: #dfdef7; }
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
    activated = Signal()

    def __init__(self, info: RuntimeInfo, settings: QSettings, api_factory=WindowsAPI, reader=None):
        super().__init__()
        self.binding = None
        self.settings = settings
        self.count = 0
        self.reader = reader
        self.reader_ready = False
        self.pending = False
        self.setWindowTitle("WordLens")
        icon = _window_icon()
        self.setWindowIcon(icon)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(482)
        self.setMinimumHeight(632)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 26, 28, 24)
        layout.setSpacing(10)

        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icon.pixmap(40, 40))
        header.addWidget(logo)
        header.addWidget(QLabel("WordLens", objectName="brand"))
        header.addStretch()
        header.addWidget(QLabel("PHASE 2", objectName="phase"))
        layout.addLayout(header)
        layout.addSpacing(8)
        layout.addWidget(QLabel("Selected text", objectName="title"))
        description = QLabel(
            "Highlight a word in another app and press your shortcut. "
            "The latest selection appears here.",
            objectName="description",
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        panel = QFrame(objectName="versions")
        panel.setMinimumHeight(82)
        panel_layout = QHBoxLayout(panel)
        panel_layout.setContentsMargins(18, 16, 18, 16)
        state = QVBoxLayout()
        self.status = QLabel("Inactive", objectName="active")
        self.last = QLabel("Waiting for the first press", objectName="description")
        state.addWidget(self.status)
        state.addWidget(self.last)
        panel_layout.addLayout(state)
        panel_layout.addStretch()
        self.counter = QLabel("0", objectName="number")
        self.counter.setAccessibleName("Shortcut presses")
        panel_layout.addWidget(self.counter)
        layout.addWidget(panel)
        layout.addSpacing(6)
        self.selection = QLabel("No word selected", objectName="selection")
        self.selection.setTextFormat(Qt.TextFormat.PlainText)
        self.selection.setWordWrap(True)
        self.selection.setAccessibleName("Selection preview")
        self.source = QLabel("Up to 5 words and 80 characters", objectName="description")
        self.source.setWordWrap(True)
        layout.addWidget(self.selection)
        layout.addWidget(self.source)
        manual_row = QHBoxLayout()
        self.manual = QLineEdit()
        self.manual.setPlaceholderText("Type a word or short phrase")
        self.manual.setAccessibleName("Manual word entry")
        self.manual.setMaxLength(MAX_CHARS + 1)
        self.use_word = QPushButton("Use word")
        self.use_word.clicked.connect(self.enter_word)
        self.manual.returnPressed.connect(self.enter_word)
        self.manual.textEdited.connect(self.cancel_preview)
        manual_row.addWidget(self.manual)
        manual_row.addWidget(self.use_word)
        layout.addLayout(manual_row)
        layout.addSpacing(4)
        layout.addWidget(QLabel("Global shortcut"))
        row = QHBoxLayout()
        self.modifier = QComboBox()
        self.modifier.setAccessibleName("Modifier keys")
        self.modifier.addItems(list(MODIFIERS))
        self.key = QComboBox()
        self.key.setAccessibleName("Letter or digit")
        self.key.addItems(list(KEYS))
        saved = load_shortcut(settings)
        self.modifier.setCurrentText(saved.modifier)
        self.key.setCurrentText(saved.key)
        self.apply_button = QPushButton("Apply")
        self.apply_button.clicked.connect(self.apply)
        row.addWidget(self.modifier, 3)
        row.addWidget(self.key, 1)
        row.addWidget(self.apply_button)
        layout.addLayout(row)
        self.error = QLabel(objectName="error")
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        self.fallback = QPushButton(objectName="fallback")
        self.fallback.setCheckable(True)
        self.fallback.setChecked(settings.value("clipboardFallback", False, type=bool))
        self.refresh_fallback()
        self.fallback.toggled.connect(self.save_fallback)
        layout.addWidget(self.fallback)
        note = QLabel("When enabled, WordLens can use Ctrl+C in supported apps. "
                      "Copies may appear in clipboard history.",
                      objectName="description")
        note.setWordWrap(True)
        layout.addWidget(note)
        footer = QHBoxLayout()
        version = QLabel(f"v{__version__}", objectName="version")
        version.setToolTip("\n".join(f"{key} {value}" for key, value in info.rows()))
        footer.addWidget(version)
        footer.addStretch()
        self.close_button = QPushButton("Close", objectName="close")
        self.close_button.clicked.connect(self.close)
        footer.addWidget(self.close_button)
        layout.addLayout(footer)

        if self.reader is not None:
            self.reader.finished.connect(self.show_capture)
        self.activated.connect(self.record_press)
        self.binding = Hotkey(api_factory(int(self.winId())))
        self.apply()

    def apply(self):
        shortcut = Shortcut(self.modifier.currentText(), self.key.currentText())
        self.error.hide()
        try:
            self.binding.bind(shortcut)
        except OSError as exc:
            code = getattr(exc, "winerror", None) or exc.errno
            reason = "is already in use" if code == 1409 else f"is unavailable (error {code})"
            self.error.setText(f"{shortcut} {reason}. Choose another shortcut and click Apply.")
            self.error.show()
            if not self.binding.active:
                self.status.setStyleSheet("color: #a13428;")
                self.status.setText("No active shortcut")
                self.last.setText("Choose a different combination")
            return
        self.status.setStyleSheet("")
        self.status.setText(f"Active   ·   {shortcut}")
        if not self.count:
            self.last.setText("Waiting for the first press")
        self.settings.setValue("shortcut", str(shortcut))
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            self.error.setText("The shortcut works, but its setting could not be saved.")
            self.error.show()

    def nativeEvent(self, event_type, message):
        if (self.binding and bytes(event_type) == b"windows_generic_MSG"
                and self.binding.matches(int(message))):
            self.activated.emit()
            return True, 0
        return False, 0

    def record_press(self):
        self.count += 1
        self.counter.setText(str(self.count))
        self.last.setText("Last press at " + QTime.currentTime().toString("HH:mm:ss"))

        if self.reader is None or self.reader.busy:
            return
        if not self.reader_ready:
            problem = reader_problem(Path(__file__).resolve().parents[1] / "capture")
            if problem:
                self.render(Result(status=problem))
                return
            self.reader_ready = True
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        owner = int(self.winId())
        self.manual.clear()
        if not hwnd or hwnd == owner:
            self.render(Result(status="Select text in another app, or type a word below."))
            return
        self.pending = True
        self.selection.setToolTip("")
        self.selection.setText("Reading selection…")
        self.source.setText("Waiting for the active app")
        allow = self.fallback.isChecked() and str(self.binding.active) != "Ctrl+C"
        self.reader.request(hwnd, owner, allow)

    def refresh_fallback(self):
        state = "On" if self.fallback.isChecked() else "Off"
        self.fallback.setText(f"Clipboard fallback   ·   {state}")

    def save_fallback(self, enabled):
        self.refresh_fallback()
        self.settings.setValue("clipboardFallback", enabled)
        self.settings.sync()

    def cancel_preview(self, *_):
        self.pending = False

    def enter_word(self):
        self.cancel_preview()
        self.render(normalize(self.manual.text(), "Manual entry"))

    def show_capture(self, result):
        if self.pending:
            self.pending = False
            self.render(result)

    def render(self, result):
        label = result.text or "No word selected"
        self.selection.setToolTip(result.text)
        self.selection.setText(self.selection.fontMetrics().elidedText(
            label, Qt.TextElideMode.ElideRight, max(400, self.width() - 60)))
        if result.status == COPY_OFF and str(self.binding.active) == "Ctrl+C":
            self.source.setText("Choose a shortcut other than Ctrl+C to use clipboard fallback.")
        else:
            self.source.setText(result.status)

    def closeEvent(self, event):
        self.binding.close()
        if self.reader is not None:
            self.reader.shutdown()
        super().closeEvent(event)


def run(info: RuntimeInfo) -> int:
    if sys.platform != "win32":
        print("Global shortcuts require Windows. Use --check for diagnostics.", file=sys.stderr)
        return 1
    app = QApplication(["WordLens"])
    app.setApplicationVersion(__version__)
    folder = config_folder()
    lock = acquire_lock(folder)
    if lock is None:
        QMessageBox.information(None, "WordLens", "WordLens is already running. Check the taskbar.")
        return 0
    try:
        reader = SelectionClient(app)
        window = StartupWindow(info, preferences(folder), reader=reader)
        app.aboutToQuit.connect(reader.shutdown)
        app.aboutToQuit.connect(window.binding.close)
        window.show()
        return app.exec()
    finally:
        lock.unlock()
