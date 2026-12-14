# WordLens

An offline English and Hinglish dictionary for Windows, currently in development.

The goal is to let you select a word in a browser or document, press a shortcut, and read a short explanation without leaving the page. Hinglish entries will use conversational Hindi in Latin script.

## Phase 0 · Project setup

This build verifies the desktop environment. It opens a setup window and checks SQLite in memory. It does not register shortcuts, read selections, access the clipboard, or contain dictionary entries.

## Quick start

1. Install [Python 3.12 or 3.13 for Windows](https://www.python.org/downloads/windows/) (x64) with the Python launcher if needed.
2. In File Explorer, choose **Extract All**. Open the extracted WordLens folder and double-click **Start-WordLens.cmd**.
3. Wait for **5 passed** in the console and **Setup complete** in the desktop window. Click **Close** to exit.

The launcher creates or reuses a local `.venv`, installs missing dependencies, checks the runtime, runs the tests and opens WordLens. The first installation needs internet access. The app runs offline. If setup fails, the console stays open so you can read the error.

You can use the same launcher again. It leaves your Git history untouched. For version control, install [Git for Windows](https://git-scm.com/download/win) and use the Source Control panel in VS Code. The suggested initial commit is `chore: set up WordLens`.

## Optional manual setup

Skip this section if you used the launcher. Extract the source archive and open PowerShell in the directory containing `main.py` and `requirements-dev.txt`. Check the installed tools.

```powershell
py --version
git --version
```

Create the environment and install the runtime and test dependencies.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

These commands call the virtual environment directly, so PowerShell script activation is unnecessary. For a runtime-only installation, use `requirements.txt` instead.

### Run the app

```powershell
.\.venv\Scripts\python.exe main.py --check
.\.venv\Scripts\python.exe main.py
```

The first command prints the Python, Qt and SQLite versions followed by **WordLens setup check passed.** The second opens a window titled **WordLens**. Check that it says **Setup complete** and shows the same three versions. Select **Close** to exit. No background process is expected in this build.

### Test

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Expect **5 passed**. The suite checks the version command, in-memory setup check, invalid arguments, database error handling, and window rendering and dismissal. The GUI test runs offscreen. Manually opening the window verifies the desktop display.

## Commands and configuration

| Argument | Behaviour |
| --- | --- |
| No argument | Show the setup window |
| `--check` | Load desktop dependencies and run a SQLite query without opening a window |
| `--version` | Print the development version |
| `--help` | List supported arguments |

There are no API keys, accounts, configuration files, or active keyboard shortcuts. Startup errors go to the terminal. No persistent database is created.

## Project layout

| Path | Responsibility |
| --- | --- |
| [Start-WordLens.cmd](Start-WordLens.cmd) | Windows setup, verification and launch |
| [main.py](main.py) | Command-line options, startup and error reporting |
| [wordlens/diagnostics.py](wordlens/diagnostics.py) | Runtime checks and version information |
| [wordlens/ui/](wordlens/ui/) | Setup window, application mark and styling |
| [tests/](tests/) | Automated startup and UI checks |
| [docs/architecture.md](docs/architecture.md) | Module boundaries, database design and visual guidelines |
| [requirements.txt](requirements.txt) | Runtime dependency |
| [requirements-dev.txt](requirements-dev.txt) | Runtime and test dependencies |

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Development environment, diagnostics, desktop startup and tests | Implemented, Windows verification pending |
| 1 | Global shortcut and conflict handling | Next |
| 2 | Selected text retrieval and clipboard fallback | Planned |
| 3–5 | English dictionary, reviewed Hinglish meanings and word forms | Planned |
| 6–7 | Persistent storage and floating definition popup | Planned |
| 8–11 | Pronunciation, system tray, vocabulary and settings | Planned |
| 12–13 | Revision tools and optional OCR | Planned |
| 14–15 | Compatibility testing, performance and packaging | Planned |

## Troubleshooting

| Symptom | Resolution |
| --- | --- |
| The launcher reports an invalid environment | Close any running copy of WordLens, rename the project’s `.venv` folder to `.venv-old`, and run the launcher again. |
| PowerShell cannot find `py` | Try `python --version`. If it reports a supported interpreter, use `python -m venv .venv`. Otherwise install Python and reopen the terminal. |
| Multiple Python versions are installed | Choose the desired version explicitly, for example `py -3.12 -m venv .venv`. |
| Cannot find `main.py` or a requirements file | Run `Get-ChildItem` and open the extracted folder that contains both files. |
| Missing PySide6 or pytest | Repeat the development installation using the same virtual environment interpreter used to launch WordLens. |
| A dependency has no matching distribution | Confirm the interpreter is 64-bit CPython 3.12 or 3.13. Run `.\.venv\Scripts\python.exe -m pip install --upgrade pip` and retry. |
| An earlier build fails the window icon check | Copy the updated files into the project root and run the launcher again. The window now renders the bundled SVG directly. If the icon file is missing or damaged, restore `wordlens/ui/mark.svg` from the original archive. |
| Setup passes but the window fails to open | Launch from PowerShell and keep the error output. The command-line check does not initialize the native display. |
| Ctrl + M has no effect | Expected in Phase 0. Shortcut registration starts in Phase 1. |

## Development and licensing

Run the test suite before committing. Keep virtual environments, generated databases, local settings and build outputs out of Git.

A project licence has not been selected. Third-party packages retain their own terms. See [dependency and data notes](docs/architecture.md#dependencies-and-data) before bundling any binaries or dictionary data.
