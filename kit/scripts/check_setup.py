#!/usr/bin/env python3
"""Check that this computer is ready to run the audit window.

Usage:
    python3 kit/scripts/check_setup.py

Prints one line per check (OK / MISSING) with what to do, and exits 0 only if the
window can run. The YouTube key is reported but not required: the window asks for it.
Never prints the key itself.
"""

import glob
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]


def python_with_tk():
    """Same search order as 'Run Audit.command'."""
    candidates = ["/Library/Frameworks/Python.framework/Versions/Current/bin/python3"]
    candidates += sorted(glob.glob("/Library/Frameworks/Python.framework/Versions/3.*/bin/python3"), reverse=True)
    candidates += [shutil.which("python3") or "", "/usr/bin/python3"]
    for py in candidates:
        if py and os.path.exists(py):
            try:
                r = subprocess.run([py, "-c", "import tkinter; print(tkinter.TkVersion)"],
                                   capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0:
                return py, r.stdout.strip()
    return None, None


def find_claude():
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    for p in (home / ".local/bin/claude", home / ".claude/local/claude",
              Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")):
        if p.exists():
            return str(p)
    return None


def claude_signed_in(claude: str):
    try:
        r = subprocess.run([claude, "auth", "status"], capture_output=True, text=True, timeout=30)
        return bool(json.loads(r.stdout).get("loggedIn"))
    except Exception:
        return None  # unknown (older Claude Code)


def key_present() -> bool:
    env = KIT_ROOT / ".env"
    if not env.exists():
        return False
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("YOUTUBE_API_KEY="):
            return len(line.split("=", 1)[1].strip().strip('"').strip("'")) >= 20
    return False


def main() -> None:
    ready = True
    print(f"Computer: {platform.system()} {platform.mac_ver()[0] or platform.release()}")

    if platform.system() != "Darwin":
        print("MISSING  Mac: the audit window runs on Mac for now. You can still run audits in this chat.")
        ready = False

    py, tk = python_with_tk()
    if py:
        note = "  (old Tk 8.5: works, but Python from python.org looks better)" if tk.startswith("8.5") else ""
        print(f"OK       Python with window support: {py} (Tk {tk}){note}")
    else:
        print("MISSING  Python with window support. Install Python from https://www.python.org/downloads/")
        ready = False

    claude = find_claude()
    if not claude:
        print("MISSING  Claude Code command. Install it: https://docs.claude.com/en/docs/claude-code/setup")
        ready = False
    else:
        signed = claude_signed_in(claude)
        if signed is True:
            print("OK       Claude Code command, signed in")
        elif signed is False:
            print("MISSING  Claude Code sign-in. Open Terminal, type  claude  and press Return, then sign in.")
            ready = False
        else:
            print("OK       Claude Code command (sign-in not checked)")

    if key_present():
        print("OK       YouTube API key saved in .env")
    else:
        print("LATER    YouTube API key: the audit window will ask for it the first time.")

    print("READY" if ready else "NOT READY")
    sys.exit(0 if ready else 1)


if __name__ == "__main__":
    main()
