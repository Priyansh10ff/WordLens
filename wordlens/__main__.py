"""Start the desktop app or run explicit diagnostics."""

import argparse
import logging
from pathlib import Path
import sys


def startup_error(error: Exception) -> int:
    if isinstance(error, ModuleNotFoundError) and error.name:
        name = error.name
        if name == "wordlens" or name.startswith("wordlens."):
            path = name.replace(".", "/")
            path += "/__init__.py" if name in {"wordlens", "wordlens.ui"} else ".py"
            message = f"Missing project file: {path}\nCopy it into {Path(__file__).resolve().parents[1]}."
        else:
            message = f"Missing Python module: {name}\nRun scripts/Setup-WordLens.cmd once."
    elif isinstance(error, FileNotFoundError) and error.filename:
        message = f"Missing file: {error.filename}"
    else:
        message = str(error) or type(error).__name__
    if sys.platform == "win32" and sys.stderr is None:
        from ctypes import windll
        windll.user32.MessageBoxW(None, message, "WordLens could not start", 0x10)
    else:
        logging.error("WordLens could not start. %s", message)
    return 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    try:
        from wordlens import __version__
    except ImportError as error:
        if not Path(__file__).with_name("__init__.py").is_file():
            error = FileNotFoundError(2, "Missing package", "wordlens/__init__.py")
        return startup_error(error)

    parser = argparse.ArgumentParser(description="Start WordLens.")
    parser.add_argument("--check", action="store_true", help="check dependencies and exit")
    parser.add_argument("--version", action="version", version=f"WordLens {__version__}")
    args = parser.parse_args(argv)
    try:
        from wordlens.diagnostics import check_runtime, runtime_info
        from wordlens.ui.startup import run

        if args.check:
            for name, version in check_runtime().rows():
                print(f"{name} {version}")
            print("WordLens setup check passed.")
            return 0
        return run(runtime_info())
    except Exception as error:
        return startup_error(error)


if __name__ == "__main__":
    sys.exit(main())
