"""Start WordLens or run its installation check."""

import argparse
import logging
import sys

from wordlens import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start WordLens.")
    parser.add_argument("--check", action="store_true", help="check dependencies and exit")
    parser.add_argument("--version", action="version", version=f"WordLens {__version__}")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

    try:
        from wordlens.diagnostics import check_runtime
        from wordlens.ui.startup import run
    except (ImportError, OSError) as error:
        logging.error(
            "Cannot load the desktop dependencies (%s). "
            "Run python -m pip install -r requirements-dev.txt in the project environment.",
            error,
        )
        return 1

    try:
        info = check_runtime()
        if args.check:
            for name, version in info.rows():
                print(f"{name} {version}")
            print("WordLens setup check passed.")
            return 0
        return run(info)
    except Exception:
        logging.exception("WordLens could not start.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
