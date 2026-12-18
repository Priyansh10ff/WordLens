# WordLens

WordLens is a Windows desktop utility for reading in English. Highlight a word in another app and press **Ctrl + M** to preview it in WordLens without moving the active window.

**Phase 2 · Text selection**

This build captures words and short phrases locally. Dictionary definitions and Hinglish explanations are planned for later phases.

## Start WordLens

Double-click **Start-WordLens.cmd** in the project root. Keep WordLens open or minimized while reading. Closing the window releases the shortcut.

For a new installation, use 64-bit Windows with [Python 3.12 or 3.13](https://www.python.org/downloads/windows/) and the Python launcher. Run [Setup-WordLens.cmd](scripts/Setup-WordLens.cmd) once. Installing missing packages requires internet access. Normal use is offline.

## Update an existing Phase 2 project

Close WordLens before applying changes. The project root is the folder containing `Start-WordLens.cmd`. Keep your existing virtual environment, Git repository and local preferences.

After applying this folder update, double-click **scripts → Clean-WordLens.cmd** once. The utility removes recognized old copies from the previous layout and clears generated Python and pytest caches. Locally modified legacy files are listed and kept. Review those edits before committing. A second cleanup is safe. No dependency changes are required for this update.

## Verify selection

1. Open WordLens alongside Chrome or Notepad. Check the active shortcut shown in WordLens.
2. Select **ephemeral** and press the shortcut while the source app still has focus. The preview should say **ephemeral** with the source **Windows selection**.
3. If direct access fails in a supported app, click **Clipboard fallback · Off** to turn it on. Reselect the word and press the shortcut again. A successful copy is marked **Clipboard fallback**.
4. To enter a word yourself, type it into the manual field and press Enter.

A shortcut press increments the counter even when no selection is available. Wait for the current request to finish before switching windows. A failed read clears the previous preview.

| Input | Behaviour |
| --- | --- |
| `“Well-known,”` | Shows `Well-known` and keeps the internal hyphen |
| No highlighted text | Clears the old preview and asks for a selection |
| More than five words, over 80 characters or multiple lines | Requests a shorter selection |
| Image or scanned PDF | Use manual entry until OCR is available |

## Shortcuts and privacy

Choose a modifier combination and a letter or digit, then select **Apply**. If Windows rejects a shortcut, the previous binding stays active. Avoid common editing shortcuts. WordLens stores the accepted shortcut and fallback preference in the per-user Qt configuration folder under `WordLens/shortcuts.ini`.

WordLens uses [Windows UI Automation](https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomationtextpattern-getselection) on demand. It skips identified password fields. It keeps the preview and counter in memory and does not log captured text or send it to an external service.

**Clipboard fallback is optional and off by default.** It can send Ctrl+C in supported Chrome, Edge, Firefox and Notepad controls if a direct read is unavailable. It skips known empty selections and incompatible existing clipboard formats such as files, images and rich content. It attempts to restore plain text or an empty clipboard after verifying the copy's source and sequence number.

Clipboard restoration can fail if another app changes the clipboard or responds late. Clipboard history may retain a copy. Keep fallback off for sensitive material. Password detection depends on the source app.

## Project layout

| Location | Contents |
| --- | --- |
| [Start-WordLens.cmd](Start-WordLens.cmd) | Everyday Windows launcher |
| [wordlens/](wordlens/) | Application entry point, session settings, diagnostics and global shortcut |
| [wordlens/capture/](wordlens/capture/) | Worker, text validation, UI Automation and clipboard handling |
| [wordlens/ui/](wordlens/ui/) | Desktop window and icon |
| [requirements/](requirements/) | Runtime and development dependency pins |
| [scripts/](scripts/) | Setup, tests and cleanup |
| [tests/](tests/) | Automated checks |
| [docs/architecture.md](docs/architecture.md) | Runtime design, data model and dependency notes |

## Development

The normal launcher runs the desktop app directly. To check dependencies, run diagnostics and execute the suite, double-click [Test-WordLens.cmd](scripts/Test-WordLens.cmd).

The following PowerShell commands run the same diagnostics and tests from the project root.

```powershell
.\.venv\Scripts\python.exe -B -m wordlens --check
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

The suite includes portable tests and two Windows checks for shortcut message delivery and loading the selection reader. The tests use simulated clipboard contents. A physical shortcut press in a real application still needs manual verification.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Shortcut count rises but no word appears | Keep the source window focused. Try one word in Notepad, then try clipboard fallback in your browser. |
| Clipboard left untouched | WordLens could not safely preserve the current formats. Use manual entry. |
| Missing module or virtual environment | Run `scripts/Setup-WordLens.cmd` once. |
| Cleanup reports a missing replacement | Check the named path in the project root. Cleanup stops before deleting legacy files when a required replacement is missing. |
| WordLens is already running | Restore the existing window from the taskbar. |

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 0–1 | Desktop setup and global shortcut | Complete |
| 2 | Selection, manual entry and optional clipboard fallback | Windows verification pending |
| 3–5 | English dictionary, Hinglish explanations and grammatical forms | Planned |
| 6–9 | Storage, popup, pronunciation and system tray | Planned |
| 10–13 | Vocabulary, preferences, flashcards and optional OCR | Planned |
| 14–15 | Compatibility checks and distribution | Planned |

## Licensing

A project licence has not been selected. Third-party components retain their own terms. Review [dependency and data notes](docs/architecture.md#dependencies-and-data) before distribution.
