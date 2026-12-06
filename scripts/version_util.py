"""Version helper for release.bat (decimal rollover 0-9 per component)."""

from pathlib import Path
import re
import sys

INIT_FILE = Path(__file__).resolve().parent.parent / "lampflow" / "__init__.py"
VERSION_RE = re.compile(r'__version__\s*=\s*"([^"]+)"')


def get_version() -> str:
    text = INIT_FILE.read_text(encoding="utf-8")
    m = VERSION_RE.search(text)
    if not m:
        raise SystemExit("Could not find __version__ in lampflow/__init__.py")
    return m.group(1)


def next_version(ver: str) -> str:
    major, minor, patch = (int(x) for x in ver.split("."))
    patch += 1
    if patch > 9:
        patch = 0
        minor += 1
    if minor > 9:
        minor = 0
        major += 1
    return f"{major}.{minor}.{patch}"


def set_version(new_ver: str) -> None:
    text = INIT_FILE.read_text(encoding="utf-8")
    updated = VERSION_RE.sub(f'__version__ = "{new_ver}"', text, count=1)
    INIT_FILE.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "get"
    if cmd == "get":
        print(get_version())
    elif cmd == "next":
        print(next_version(get_version()))
    elif cmd == "set" and len(sys.argv) > 2:
        set_version(sys.argv[2])
        print(sys.argv[2])
    else:
        raise SystemExit("Usage: version_util.py [get|next|set X.Y.Z]")
