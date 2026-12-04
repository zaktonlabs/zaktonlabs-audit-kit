#!/usr/bin/env python3
"""Run one full channel audit: numbers, judging, report.

Usage:
    python3 kit/scripts/run_audit.py @handle [--details-file notes.md]
    python3 kit/scripts/run_audit.py --folder audits/<handle>/<date>     (judge again, no new fetch)
    python3 kit/scripts/run_audit.py --report audits/<handle>/<date>     (step 4 only, after the chat judged)

Steps (each prints a line starting with its number):
  1/4  fetch public data          (fetch_channel.py)
  2/4  work out the numbers       (summarise.py)
  3/4  judge the 33 checks        (a separate, headless Claude Code run; keeps the chat short)
  4/4  build report.html, update the list of audits and open the report

Without the `claude` terminal command (or with --no-judge), it stops after step 2 and prints
"JUDGE <folder>": the chat then judges from kit/audit-prompt.md and finishes with --report.

Uses only Python's standard library.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = KIT_ROOT / "kit" / "scripts"
PROMPT_FILE = KIT_ROOT / "kit" / "audit-prompt.md"
CLAUDE_TIMEOUT = 15 * 60  # seconds

sys.path.insert(0, str(SCRIPTS))
import make_report  # noqa: E402


def say(text: str) -> None:
    print(text, flush=True)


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


def describe_tool(name: str, inp: dict) -> str:
    """A short plain line for what the judging run is doing, or '' to stay quiet."""
    base = Path(str(inp.get("file_path") or inp.get("pattern") or "")).name
    if name == "Read":
        return {"checks.md": "reading the audit rules",
                "summary.json": "reading the numbers",
                "raw.json": "reading the videos and About text",
                "offer_page.json": "checking the offer page for proof of customers",
                "inputs.md": "reading the owner's details",
                "banner.jpg": "looking at the banner",
                "trailer.jpg": "looking at the trailer"}.get(base, "looking at thumbnails" if base.startswith("thumb_") else "")
    if name in ("Write", "Edit") and base == "audit.json":
        return "writing the verdicts"
    return ""


def run_step(cmd: list, what: str) -> str:
    r = subprocess.run(cmd, cwd=KIT_ROOT, capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        last = out.strip().splitlines()[-1] if out.strip() else "no output"
        sys.exit(f"{what} failed: {last}")
    return out


def judge(folder: Path) -> None:
    claude = find_claude()
    rel = folder.relative_to(KIT_ROOT).as_posix()
    prompt = PROMPT_FILE.read_text(encoding="utf-8").replace("{FOLDER}", rel)
    cmd = [claude, "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--allowedTools", "Read", "Glob", "Write(audits/**)", "Edit(audits/**)",
           "--disallowedTools", "Bash", "WebFetch", "WebSearch", "Read(./.env)"]
    proc = subprocess.Popen(cmd, cwd=KIT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8")
    started, result, last_lines, last_note = time.time(), None, [], ""
    for line in proc.stdout:
        if time.time() - started > CLAUDE_TIMEOUT:
            proc.terminate()
            sys.exit("Judging took longer than 15 minutes. Try again.")
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            last_lines = (last_lines + [line])[-3:]
            continue
        if ev.get("type") == "assistant":
            for item in ev.get("message", {}).get("content", []):
                if item.get("type") == "tool_use":
                    note = describe_tool(item.get("name", ""), item.get("input", {}))
                    if note and note != last_note:
                        say(f"     · {note}")
                        last_note = note
        elif ev.get("type") == "result":
            result = ev
    proc.wait()
    if result is None or result.get("is_error"):
        detail = (result or {}).get("result") or " ".join(last_lines) or "no output"
        if re.search(r"authenticat|log ?in|OAuth|API key", detail, re.I):
            sys.exit("Claude Code isn't signed in. Open Terminal, type  claude  and press Return, sign in, "
                     "then run the audit again.")
        sys.exit(f"Judging stopped with an error: {detail}")
    problem = make_report.validate_audit(folder / "audit.json")
    if problem:
        sys.exit(problem)


def hand_to_chat(folder: Path) -> None:
    """No headless judging: set the old audit aside and tell the chat to judge."""
    audit, backup = folder / "audit.json", folder / "audit.previous.json"
    if audit.exists():
        # never let an unusable audit.json replace a good backup from an earlier, unfinished run
        if backup.exists() and make_report.validate_audit(audit):
            audit.unlink()
        else:
            audit.replace(backup)
    rel = folder.relative_to(KIT_ROOT).as_posix()
    say("3/4 Judging happens in this chat (no headless Claude Code run)")
    say(f"     Follow kit/audit-prompt.md, with {{FOLDER}} = {rel}")
    say(f"JUDGE {rel}")


def report(folder: Path, open_it: bool) -> None:
    say("4/4 Building the report ...")
    out = make_report.build(folder)
    make_report.build_index()
    say(f"Saved: {out.relative_to(KIT_ROOT)}")
    if open_it:
        webbrowser.open(out.as_uri())
    say("DONE")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one full channel audit.")
    parser.add_argument("channel", nargs="?", help="@handle or channel URL")
    parser.add_argument("--folder", help="audits/<handle>/<date>: judge this audit again, without fetching")
    parser.add_argument("--details-file", help="a text file with the owner's answers; saved as inputs.md")
    parser.add_argument("--report", help="audits/<handle>/<date>: check audit.json and build the report")
    parser.add_argument("--no-judge", action="store_true", help="stop before judging; the chat judges")
    parser.add_argument("--no-open", action="store_true", help="don't open the report when done")
    args = parser.parse_args()
    if sum(map(bool, (args.channel, args.folder, args.report))) != 1:
        sys.exit("Give one of: a channel (@handle), --folder audits/<handle>/<date>, or --report <the same>.")

    if args.report:
        folder = (KIT_ROOT / args.report).resolve()
        if not (folder / "raw.json").exists():
            sys.exit(f"No raw.json in {args.report}.")
        problem = make_report.validate_audit(folder / "audit.json")
        if problem:
            sys.exit(problem)
        (folder / "audit.previous.json").unlink(missing_ok=True)
        report(folder, not args.no_open)
        return

    if args.folder:
        folder = (KIT_ROOT / args.folder).resolve()
        if not (folder / "raw.json").exists():
            sys.exit(f"No raw.json in {args.folder}. Run the audit with a channel name first.")
        say("1/4 Using the data already fetched")
    else:
        say(f"1/4 Fetching public data for {args.channel} ...")
        out = run_step([sys.executable, str(SCRIPTS / "fetch_channel.py"), args.channel], "Fetching")
        m = re.search(r"Saved: (.+raw\.json)", out)
        if not m:
            sys.exit("Fetch finished but no raw.json was reported.")
        folder = (KIT_ROOT / m.group(1).strip()).parent
        for line in out.splitlines():
            if line.startswith(("Channel:", "Videos fetched:")):
                say("     " + line)
    if args.details_file:
        details = Path(args.details_file)
        if not details.is_absolute():
            details = KIT_ROOT / details
        text = details.read_text(encoding="utf-8").strip()
        if text:
            (folder / "inputs.md").write_text(text + "\n", encoding="utf-8")
        if details.parent == KIT_ROOT / "audits" and details.name.startswith("_"):
            details.unlink()  # a hand-over file from the chat; the details now live in inputs.md

    say("2/4 Working out the numbers and reading the offer page ...")
    run_step([sys.executable, str(SCRIPTS / "summarise.py"), str(folder)], "Working out the numbers")

    if args.no_judge or not find_claude():
        hand_to_chat(folder)
        return

    say("3/4 Judging the checks (2 to 3 minutes) ...")
    audit, backup = folder / "audit.json", folder / "audit.previous.json"
    if audit.exists():  # a re-run keeps the old audit until the new one is good
        audit.replace(backup)
    try:
        judge(folder)
    except SystemExit:
        if backup.exists() and make_report.validate_audit(audit):
            backup.replace(audit)
        raise
    if backup.exists():
        backup.unlink()

    report(folder, not args.no_open)


if __name__ == "__main__":
    main()
