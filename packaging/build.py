"""Builds the double-click download for the computer it runs on, with Python and everything the game needs inside.

    pip install . pyinstaller
    python packaging/build.py

The result is in dist/: Quill-and-Dice-<version>-<system>.zip (Windows, Mac) or .tar.gz (Linux). It opens the game
in the browser (`quill --browser`). GitHub builds all three when a release is published (.github/workflows/
downloads.yml). Left out: the copy of the Claude CLI inside claude-agent-sdk (hundreds of MB); players who use the
Claude CLI have their own `claude` command, which the game uses first.
"""

from __future__ import annotations

import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAME = "Quill-and-Dice"


def version() -> str:
    return re.search(r'__version__ = "(.+?)"', (ROOT / "quill" / "__init__.py").read_text()).group(1)


def system() -> str:
    return {"win32": "Windows", "darwin": "Mac"}.get(sys.platform, "Linux") + "-" + platform.machine().lower()


def main() -> None:
    dist, work = ROOT / "dist", ROOT / "build" / "pyinstaller"
    mac = sys.platform == "darwin"
    PyInstaller.__main__.run([
        str(HERE / "quill_app.py"), "--name", NAME, "--onedir", "--noconfirm", "--clean",
        "--distpath", str(dist), "--workpath", str(work), "--specpath", str(work),
        # Textual and Rich load parts of themselves by name (widgets, Unicode tables), so PyInstaller can't see them
        "--collect-submodules", "quill", "--collect-data", "quill",
        "--collect-submodules", "textual", "--collect-data", "textual",
        "--collect-submodules", "rich",
        "--collect-data", "textual_serve",  # (the web page and its fonts)
        "--hidden-import", "claude_agent_sdk",  # (its code only: not its data, the bundled CLI)
        # On a Mac it's an app with no Terminal window. On Windows a small window says where the game is running
        # (and closing it stops the game); on Linux it's started from a terminal or the file manager.
        *(["--windowed", "--osx-bundle-identifier", "io.github.reveler-hub.quill-and-dice"] if mac else []),
    ])
    built = dist / (f"{NAME}.app" if mac else NAME)
    archive = dist / f"{NAME}-{version()}-{system()}"
    if mac:  # (ditto keeps the app's links and signature, which Python's zip would break)
        out = f"{archive}.zip"
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(built), out], check=True)
    elif sys.platform == "linux":
        out = shutil.make_archive(str(archive), "gztar", dist, built.name)
    else:
        out = shutil.make_archive(str(archive), "zip", dist, built.name)
    print(f"Built {out} ({Path(out).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
