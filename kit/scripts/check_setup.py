#!/usr/bin/env python3
"""Check that this computer is ready to run audits.

Usage:
    python3 kit/scripts/check_setup.py

Prints one line per check (OK / MISSING) with what to do, then READY or NOT READY.
Never prints the YouTube key itself.
"""

import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]


def find_claude():
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    for p in (home / ".local/bin/claude", home / ".claude/local/claude",
              Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude"),
              home / "AppData/Roaming/npm/claude.cmd"):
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
    v = sys.version_info
    if v >= (3, 8):
        print(f"OK       Python {v.major}.{v.minor}")
    else:
        print(f"MISSING  Python 3.8 or newer (this is {v.major}.{v.minor}). Install it from https://www.python.org/downloads/")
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
        print("MISSING  YouTube API key. Claude will walk you through getting one and saving it in .env.")
        ready = False

    print("READY" if ready else "NOT READY")
    sys.exit(0 if ready else 1)


if __name__ == "__main__":
    main()
