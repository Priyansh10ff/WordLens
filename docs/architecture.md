# WordLens architecture

## Current startup path

The entry point parses arguments and configures console logging. Normal startup reads version labels directly from the runtime. Only the explicit diagnostic command runs the in-memory SQLite check. Start-WordLens.cmd opens the existing environment directly. `scripts/Setup-WordLens.cmd` handles environment creation and dependencies. `scripts/Test-WordLens.cmd` runs diagnostics and tests separately. Selection worker files are checked on first use so a missing worker does not prevent manual entry. The desktop path takes a per-user file lock, restores the preferred shortcut and binds it to the main window handle. Closing the window releases the registered combination. An application shutdown hook repeats cleanup safely.

## Maintenance

The root launcher runs the package with `pythonw -B -m wordlens`. The input reader runs separately as `wordlens.capture.worker`. Both start in the project root. Setup, diagnostics and cleanup remain separate user actions.

The cleanup utility recognizes ten legacy paths. It checks the replacement files and compares each obsolete file against the SHA-256 digests of earlier releases after normalizing line endings. It preserves local edits and avoids symlinks and junctions. Cache removal is confined to known project directories.

## Global shortcut

- `wordlens/hotkey.py` uses Windows RegisterHotKey with MOD_NOREPEAT. It reserves the new combination before releasing the old one. If a conflict occurs, the previous binding remains active.
- A matching WM_HOTKEY message must carry the current registration ID and key combination. The window emits a Qt signal and updates the session counter without activating or restoring the window.
- `wordlens/session.py` uses QLockFile and QSettings. The diagnostic path performs no registration and acquires no session lock.
- The portable tests inject a fake Windows API. The integration test uses a separate Windows process with a native hidden window and a temporary configuration directory.

## Selection pipeline

1. The main window records the current foreground handle on activation. A QProcess worker starts on demand and exchanges JSON lines through local pipes. A second request cannot overlap a pending read.
2. The worker initializes COM on its own thread and requests the focused UI Automation element. It checks the foreground process and the password flag. At most 81 characters are requested to detect the 80-character limit. The reader tries TextPattern and TextPattern2. It checks document ancestors of links, text and containers. For supported browser panes without a range, a cursor hit test can locate the document in the same foreground window and process. Password elements are excluded.
3. A known empty range ends the attempt. Only an unavailable range may enter the opt-in copy path. That path verifies the application and control type, waits for modifier release and checks the clipboard format before sending Ctrl+C.
4. The copy path checks for a new sequence number and the source process. It verifies the sequence again under the clipboard lock before attempting restoration. Clipboard management is best effort, especially with delayed renderers or simultaneous copies.
5. Manual and extracted text pass through the same normalization functions. The UI renders plain text and shows the source. While editing a manual entry, the user can supersede a pending capture. The worker is stopped on exit or after a timeout.

## Planned responsibilities

Keep Windows-specific code isolated from the dictionary. Add each module when its phase begins.

| Component | Responsibility |
| --- | --- |
| Lookup service | Try the exact word before considering normalized forms. Return separate senses in a stable order. |
| Storage | Read dictionary data locally and keep user edits separate from distribution files. |
| Presentation | Display the selected sense and its Hinglish explanation together. Keep Windows and SQL calls out of widgets. |
| Data preparation | Validate source licences, reject duplicate identifiers, and review Hinglish explanations before bundling. |

A selection lookup should begin only on explicit user action. Ignore protected inputs. Make clipboard fallback optional and avoid replacing clipboard data if another program has changed it. Offer manual search when selection is unavailable. Keep selected text out of diagnostic logs.

## Proposed storage model

These are design notes for later phases. Phase 2 creates no tables or database files.

| Store | Table | Keys and purpose |
| --- | --- | --- |
| Dictionary | words | Stable word ID, display text and indexed normalized form |
| Dictionary | meanings | Stable sense ID, word ID, part of speech, definition and display order |
| Dictionary | hinglish | Sense ID, reviewed explanation and review status |
| Dictionary | examples | Example ID, sense ID and sentence |
| Dictionary | relations | Source sense, target sense and relation type such as synonym or antonym |
| Dictionary | word_forms | Indexed surface form and word ID |
| Dictionary | metadata | Dataset version, provenance and attribution |
| User | bookmarks | Bookmark ID, stable sense ID, word snapshot and saved date |
| User | history | Lookup ID, word ID and timestamp when history is enabled |
| User | custom_meanings | Sense ID and personal explanation |
| User | collections, collection_items | Collection IDs and bookmark membership |
| User | review_progress | Bookmark ID, next review and interval |
| User | settings | Preference key and value |

A word such as “bank” may describe a financial institution or land beside a river. Link each Hinglish explanation to a sense so these meanings stay separate. Dictionary upgrades should preserve stable IDs and flag missing references for review. Across separate files, check references in application code.

## Visual guidelines

Use the system UI typeface, 14 px body text, 20 px branding and 27 px setup headings. Use 8 px spacing increments for major groups, a 12 px card radius and visible keyboard focus. The light palette uses indigo `#5045CE`, ink `#1A2139`, muted text `#55617A` and canvas `#F7F8FC`. Later popup work will account for dark mode, display scaling and monitor boundaries.

## Dependencies and data

- [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) supplies Qt Widgets and SVG support. Before binary distribution, review the [Qt licensing options](https://www.qt.io/licensing/) and notices for the exact modules, plugins and bundled libraries.
- [comtypes](https://pypi.org/project/comtypes/) and [pywin32](https://pypi.org/project/pywin32/) provide Windows COM and Win32 access. The runtime dependency file restricts both packages to Windows.
- [pytest](https://docs.pytest.org/en/stable/license.html) is an MIT-licensed development dependency. Keep test tooling out of the application bundle.
- [Princeton WordNet](https://wordnet.princeton.edu/license-and-commercial-use) is a proposed English source. Preserve its copyright, terms and disclaimer if the data is incorporated. No data is included in this phase.
- The Hinglish collection needs a documented source and editorial review for each imported batch. No AI service or model is required to run the app.
