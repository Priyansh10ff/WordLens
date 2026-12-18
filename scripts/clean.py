"""Retire unmodified files from older releases and clear generated caches."""

from hashlib import sha256
from pathlib import Path
import sys


# Previous release checksums use LF line endings, including for Windows commands.
MOVED = {
    "main.py": [
        "wordlens/__main__.py",
        [
            "1c77eb265fee845d8c7a2f5ddb2cb443360fc36ce196d07a1d400bbe0977304c",
            "27d62e4d3a8e154cac28b138c74a936d8b954bced963ad5913e38a7344af25af",
            "a05260e210c7f7bf46e04c9fcb403aa46498dda495d2529e36ed33f9433d438a"
        ]
    ],
    "Setup-WordLens.cmd": [
        "scripts/Setup-WordLens.cmd",
        [
            "2b9e69873a7ec0fa9fc59b75a09c9f54eb087b28dcaba4cb5d9efeb25674ec46"
        ]
    ],
    "Test-WordLens.cmd": [
        "scripts/Test-WordLens.cmd",
        [
            "78c8e5fb2780972f97a670513e4abf349acad9900863b757757157f59c375d86",
            "b9f934d68482f9bd71a09d6b70f2158b1db6768ec0ed0af4494e3e3197789a83"
        ]
    ],
    "requirements.txt": [
        "requirements/runtime.txt",
        [
            "27718ccacd909331c033c4c063a4ea49fcd83bf0d6d8d66375ea60ce25638e1b",
            "dbba7400db180ab0a3fda7db65182c8c6526d10cff6b24d7ee0aa945f4a95d9b"
        ]
    ],
    "requirements-dev.txt": [
        "requirements/dev.txt",
        [
            "11b0006f4e3d389726c8528c5b6797083f14aeaf1ea854cb961f975ad0ae3b39"
        ]
    ],
    "wordlens/selection.py": [
        "wordlens/capture/policy.py",
        [
            "53bcd4188d007c768f159b3b87152c66e1f53e92c9b7357fa08c3e3f40a905be"
        ]
    ],
    "wordlens/selection_client.py": [
        "wordlens/capture/client.py",
        [
            "5f38106e2bea89e6126d2b8be56b89bc18a3962e0615563915ed41e228257a94",
            "69a255a1370d9591e4c3d5ec6b826835d128900c9df2ec7b5482378b5b3e143a"
        ]
    ],
    "wordlens/windows_reader.py": [
        "wordlens/capture/windows.py",
        [
            "5ee747b667f7f364a9a9ae7987b421c591225ea881a5eabe7751445734b968df"
        ]
    ],
    "wordlens/reader.py": [
        "wordlens/capture/worker.py",
        [
            "86e5e0127ee50579a6b7713d8381c3ac13fdbf53468996a1076b116bc2b0ed2a"
        ]
    ],
    "wordlens/clipboard.py": [
        "wordlens/capture/clipboard.py",
        [
            "281bd020e4bd42a0be9695932fc479449ec7ad02aa4b22f7618dc3527859e14c"
        ]
    ]
}

def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def local(root, path):
    """Do not traverse directory links, junctions or external targets."""
    path = Path(path)
    if path.is_absolute() or ".." in path.parts:
        return False
    current = root
    for part in path.parts:
        current = current / part
        if linked(current):
            return False
    return True


def clean(root):
    required = [item[0] for item in MOVED.values()]
    required += [
        "Start-WordLens.cmd", "wordlens/__init__.py", "wordlens/capture/__init__.py",
        "wordlens/ui/startup.py", "wordlens/ui/mark.svg", "wordlens/hotkey.py",
        "wordlens/diagnostics.py", "wordlens/session.py",
    ]
    for name in required:
        if not local(root, name) or not (root / name).is_file() or not (root / name).stat().st_size:
            raise ValueError(f"Missing or unsafe replacement {name}. No cleanup performed.")
    if ("-m wordlens" not in (root / "Start-WordLens.cmd").read_text()
            or "wordlens.capture.client" not in (root / "wordlens/ui/startup.py").read_text(encoding="utf-8")):
        raise ValueError("The updated launcher is missing. No cleanup performed.")

    removed = 0
    for old, (_, checksums) in MOVED.items():
        path = root / old
        if not local(root, old) or not path.is_file():
            continue
        if sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() not in checksums:
            print(f"Kept locally changed file {old}")
            continue
        path.unlink()
        print(f"Removed previous copy of {old}")
        removed += 1

    # Limit cache cleanup to known directories. Preserve unrelated files.
    caches = [Path(base) / "__pycache__" for base in
              (".", "scripts", "wordlens", "wordlens/ui", "wordlens/capture", "tests")]
    for cache in caches:
        if not local(root, cache) or not (root / cache).is_dir():
            continue
        for path in (root / cache).glob("*.pyc"):
            if path.is_file() and not linked(path):
                path.unlink()
    pytest = Path(".pytest_cache")
    tag = pytest / "CACHEDIR.TAG"
    if (local(root, tag) and (root / tag).is_file()
            and (root / tag).read_bytes().startswith(b"Signature: 8a477f597d28d172789f06886806bc55")):
        for filename in (".gitignore", "README.md", "CACHEDIR.TAG", "v/cache/nodeids",
                         "v/cache/stepwise", "v/cache/lastfailed"):
            relative = pytest / filename
            if local(root, relative) and (root / relative).is_file():
                (root / relative).unlink()
        caches.extend([pytest / "v/cache", pytest / "v", pytest])
    for folder in caches:
        path = root / folder
        if local(root, folder) and path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    print(f"Cleanup complete. Retired {removed} older project files.")


if __name__ == "__main__":
    try:
        clean(Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as error:
        print(error)
        sys.exit(1)
