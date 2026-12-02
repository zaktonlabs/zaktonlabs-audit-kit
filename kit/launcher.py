#!/usr/bin/env python3
"""ZaktonLabs Channel Audit: the launcher window.

Type a channel, press Run audit. The launcher:
  1. fetches public data (kit/scripts/fetch_channel.py)
  2. asks Claude Code, headless, to apply kit/checks.md and write audit.json
  3. builds report.html (kit/scripts/make_report.py) and opens it

Uses only Python's standard library (tkinter). No web server.
"""

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import ttk

KIT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = KIT_ROOT / "kit" / "scripts"
AUDITS = KIT_ROOT / "audits"
ENV_FILE = KIT_ROOT / ".env"
PROMPT_FILE = KIT_ROOT / "kit" / "audit-prompt.md"
CLAUDE_TIMEOUT = 15 * 60  # seconds

sys.path.insert(0, str(SCRIPTS))
import make_report  # noqa: E402

STAGES = ["Fetching channel data", "Checking the channel (2–5 minutes)", "Writing the report"]


# ---------- helpers (no UI) ----------

def has_api_key() -> bool:
    if not ENV_FILE.exists():
        return False
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("YOUTUBE_API_KEY="):
            return bool(line.split("=", 1)[1].strip().strip('"').strip("'"))
    return False


def save_api_key(key: str) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    lines = [l for l in lines if not l.strip().startswith("YOUTUBE_API_KEY=")]
    lines.insert(0, f"YOUTUBE_API_KEY={key.strip()}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(ENV_FILE, 0o600)
    except OSError:
        pass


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


def past_audits() -> list:
    rows = []
    if not AUDITS.exists():
        return rows
    for report in AUDITS.glob("*/*/report.html"):
        folder = report.parent
        verdict = ""
        try:
            verdict = json.loads((folder / "audit.json").read_text(encoding="utf-8"))["verdict"]["can_bring_clients"]
        except Exception:
            pass
        rows.append(("@" + folder.parent.name, folder.name, verdict, report))
    rows.sort(key=lambda r: (r[1], r[0]), reverse=True)
    return rows


def describe_tool(name: str, inp: dict) -> str:
    target = str(inp.get("file_path") or inp.get("pattern") or "")
    base = Path(target).name
    if name == "Read":
        if base == "checks.md":
            return "Reading the audit rules"
        if base == "raw.json":
            return "Reading the channel's videos and About text"
        if base == "inputs.md":
            return "Reading your extra details"
        if base == "summary.json":
            return "Reading the numbers: medians, outliers, links"
        if base == "offer_page.json":
            return "Checking the offer page for proof of customers"
        if base == "banner.jpg":
            return "Looking at the banner"
        if base.startswith("thumb_"):
            return "Looking at thumbnails"
        return f"Reading {base}"
    if name in ("Write", "Edit") and base == "audit.json":
        return "Writing the verdicts"
    return ""


# ---------- the audit run (background thread) ----------

class AuditRun(threading.Thread):
    def __init__(self, channel: str, details: str, events: "queue.Queue"):
        super().__init__(daemon=True)
        self.channel, self.details, self.events = channel, details, events
        self.proc = None
        self.cancelled = False

    def emit(self, kind, *args):
        self.events.put((kind,) + args)

    def cancel(self):
        self.cancelled = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def run(self):
        try:
            self.emit("done", self._run())
        except Exception as err:  # show anything unexpected in the window
            self.emit("error", str(err) if not self.cancelled else "Cancelled.")

    def _run(self) -> Path:
        # 1. Fetch
        self.emit("stage", 0)
        self.proc = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "fetch_channel.py"), self.channel],
            cwd=KIT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        out, _ = self.proc.communicate()
        if self.cancelled:
            raise RuntimeError("Cancelled.")
        if self.proc.returncode != 0:
            raise RuntimeError(out.strip().splitlines()[-1] if out.strip() else "Fetching failed.")
        m = re.search(r"Saved: (.+raw\.json)", out)
        if not m:
            raise RuntimeError("Fetch finished but no raw.json was reported.")
        folder = (KIT_ROOT / m.group(1).strip()).parent
        for line in out.splitlines():
            if line.startswith(("Channel:", "Videos fetched:")):
                self.emit("note", line)
        if self.details.strip():
            (folder / "inputs.md").write_text(self.details.strip() + "\n", encoding="utf-8")

        # 1b. Summarise (numbers, income signals, offer page). A failure here never stops the audit.
        self.emit("note", "Working out the numbers and reading the offer page")
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "summarise.py"), str(folder)],
                                     cwd=KIT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        out, _ = self.proc.communicate()
        if self.cancelled:
            raise RuntimeError("Cancelled.")
        if self.proc.returncode != 0 or not (folder / "summary.json").exists():
            raise RuntimeError("Couldn't summarise the channel data: " + (out.strip().splitlines() or ["unknown error"])[-1])

        # A re-run on the same day starts clean, but keeps the old audit until the new one is good.
        audit, backup = folder / "audit.json", folder / "audit.previous.json"
        if audit.exists():
            audit.replace(backup)
        try:
            self._judge(folder)
        except Exception:
            if backup.exists() and make_report.validate_audit(audit):
                backup.replace(audit)
            raise
        if backup.exists():
            backup.unlink()

        # 3. Report
        self.emit("stage", 2)
        return make_report.build(folder)

    def _judge(self, folder: Path) -> None:
        # 2. Claude applies the checks
        self.emit("stage", 1)
        claude = find_claude()
        if not claude:
            raise RuntimeError("Claude Code isn't installed or can't be found. See README.md, step 1.")
        rel = folder.relative_to(KIT_ROOT).as_posix()
        prompt = PROMPT_FILE.read_text(encoding="utf-8").replace("{FOLDER}", rel)
        cmd = [claude, "-p", prompt,
               "--output-format", "stream-json", "--verbose",
               "--allowedTools", "Read", "Glob", "Write(audits/**)", "Edit(audits/**)",
               "--disallowedTools", "Bash", "WebFetch", "WebSearch", "Read(./.env)"]
        self.proc = subprocess.Popen(cmd, cwd=KIT_ROOT, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        started, result, last_lines = time.time(), None, []
        for line in self.proc.stdout:
            if time.time() - started > CLAUDE_TIMEOUT:
                self.proc.terminate()
                raise RuntimeError("Claude took longer than 15 minutes. Try again.")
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
                        text = describe_tool(item.get("name", ""), item.get("input", {}))
                        if text:
                            self.emit("note", text)
            elif ev.get("type") == "result":
                result = ev
        self.proc.wait()
        if self.cancelled:
            raise RuntimeError("Cancelled.")
        if result is None or result.get("is_error"):
            detail = (result or {}).get("result") or " ".join(last_lines) or "no output"
            if re.search(r"authenticat|log ?in|OAuth|API key", detail, re.I):
                raise RuntimeError("Claude Code isn't signed in. Open Terminal, type  claude  and press "
                                   "Return, sign in, then run the audit again.")
            raise RuntimeError(f"Claude Code stopped with an error: {detail}")
        problem = make_report.validate_audit(folder / "audit.json")
        if problem:
            raise RuntimeError(problem)


# ---------- the window ----------

class App:
    PAD = 18

    def __init__(self, root: tk.Tk):
        self.root, self.run, self.events = root, None, queue.Queue()
        root.title("Channel Audit")
        root.minsize(560, 600)
        style = ttk.Style()
        style.configure("Title.TLabel", font=("Helvetica", 22, "bold"))
        style.configure("Eyebrow.TLabel", font=("Helvetica", 11, "bold"))
        style.configure("Muted.TLabel", font=("Helvetica", 12))
        style.configure("Stage.TLabel", font=("Helvetica", 13))
        style.configure("Big.TEntry", padding=6)

        self.main = ttk.Frame(root, padding=self.PAD)
        self.main.pack(fill="both", expand=True)
        self.build_header()
        self.key_frame = self.build_key_setup()
        self.run_frame = self.build_run_area()
        self.build_past_audits()
        self.show_key_setup(not has_api_key())
        root.after(100, self.poll)

    # --- layout pieces ---

    def build_header(self):
        ttk.Label(self.main, text="ZAKTONLABS", style="Eyebrow.TLabel").pack(anchor="w")
        ttk.Label(self.main, text="Can this channel bring in clients?", style="Title.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(self.main, text="Type a YouTube channel and press Run audit. The report opens when it's done.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 14))

    def build_key_setup(self):
        f = ttk.LabelFrame(self.main, text=" First, add your YouTube API key ", padding=12)
        ttk.Label(f, text="The kit reads public channel data with a free YouTube Data API key.\n"
                          "README.md shows how to get one (about 5 minutes). It's saved only on this computer.",
                  style="Muted.TLabel", justify="left").pack(anchor="w")
        row = ttk.Frame(f)
        row.pack(fill="x", pady=(10, 0))
        self.key_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.key_var, show="•").pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Save key", command=self.on_save_key).pack(side="left", padx=(8, 0))
        return f

    def build_run_area(self):
        f = ttk.Frame(self.main)
        row = ttk.Frame(f)
        row.pack(fill="x")
        self.channel_var = tk.StringVar()
        self.entry = ttk.Entry(row, textvariable=self.channel_var, font=("Helvetica", 15), style="Big.TEntry")
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda e: self.on_run())
        self.run_btn = ttk.Button(row, text="Run audit", command=self.on_run, default="active")
        self.run_btn.pack(side="left", padx=(8, 0), ipady=4)
        ttk.Label(f, text="For example  @thehubfiles  or  youtube.com/@thehubfiles", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        # Optional details
        self.details_open = False
        self.details_btn = ttk.Button(f, text="▸ Add details (optional)", command=self.toggle_details)
        self.details_btn.pack(anchor="w", pady=(10, 0))
        self.details_box = ttk.Frame(f)
        ttk.Label(self.details_box, style="Muted.TLabel", justify="left",
                  text="Unlocks more checks. Write what you know, for example:\n"
                       "Offer: …   Ideal client: …   How I track enquiries: …   Hours per week: …\n"
                       "You can also paste transcripts of your top 2–3 videos, or YouTube Studio numbers.").pack(anchor="w")
        self.details_text = tk.Text(self.details_box, height=6, wrap="word", font=("Helvetica", 13),
                                    relief="solid", borderwidth=1, padx=6, pady=6)
        self.details_text.pack(fill="x", pady=(6, 0))

        # Progress
        self.progress = ttk.Frame(f)
        self.stage_labels = []
        for name in STAGES:
            lbl = ttk.Label(self.progress, text="○  " + name, style="Stage.TLabel")
            lbl.pack(anchor="w", pady=1)
            self.stage_labels.append(lbl)
        self.bar = ttk.Progressbar(self.progress, mode="indeterminate")
        self.bar.pack(fill="x", pady=(8, 4))
        self.note_var = tk.StringVar()
        ttk.Label(self.progress, textvariable=self.note_var, style="Muted.TLabel", wraplength=520,
                  justify="left").pack(anchor="w")
        self.cancel_btn = ttk.Button(self.progress, text="Cancel", command=self.on_cancel)
        self.cancel_btn.pack(anchor="e", pady=(6, 0))
        return f

    def build_past_audits(self):
        self.past_frame = ttk.Frame(self.main)
        self.past_frame.pack(side="bottom", fill="both", expand=True, pady=(18, 0))
        top = ttk.Frame(self.past_frame)
        top.pack(fill="x")
        ttk.Label(top, text="Past audits", font=("Helvetica", 15, "bold")).pack(side="left")
        ttk.Button(top, text="Change API key", command=lambda: self.show_key_setup(True)).pack(side="right")
        cols = ("channel", "date", "verdict")
        self.tree = ttk.Treeview(self.past_frame, columns=cols, show="headings", height=6, selectmode="browse")
        for c, w in zip(cols, (220, 120, 160)):
            self.tree.heading(c, text=c.capitalize() if c != "verdict" else "Can bring clients?", anchor="w")
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(6, 0))
        self.tree.bind("<Double-1>", self.on_open_past)
        self.tree.bind("<Return>", self.on_open_past)
        ttk.Label(self.past_frame, text="Double-click an audit to open its report.", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        self.reports = {}
        self.refresh_past()

    # --- state changes ---

    def show_key_setup(self, show: bool):
        self.key_frame.pack_forget()
        self.run_frame.pack_forget()
        if show:
            self.key_frame.pack(fill="x", before=self.past_frame)
        else:
            self.run_frame.pack(fill="x", before=self.past_frame)
            self.entry.focus_set()

    def toggle_details(self):
        self.details_open = not self.details_open
        if self.details_open:
            self.details_box.pack(fill="x", pady=(6, 0), after=self.details_btn)
            self.details_btn.configure(text="▾ Add details (optional)")
        else:
            self.details_box.pack_forget()
            self.details_btn.configure(text="▸ Add details (optional)")

    def refresh_past(self):
        self.tree.delete(*self.tree.get_children())
        self.reports = {}
        for handle, date, verdict, report in past_audits():
            iid = self.tree.insert("", "end", values=(handle, date, verdict or "—"))
            self.reports[iid] = report

    def set_stage(self, idx: int):
        for i, lbl in enumerate(self.stage_labels):
            mark = "✓" if i < idx else ("●" if i == idx else "○")
            lbl.configure(text=f"{mark}  {STAGES[i]}")

    def set_running(self, running: bool):
        state = "disabled" if running else "normal"
        self.run_btn.configure(state=state)
        self.entry.configure(state=state)
        if running:
            self.progress.pack(fill="x", pady=(14, 0))
            self.cancel_btn.configure(state="normal")
            self.bar.start(12)
        else:
            self.bar.stop()
            self.cancel_btn.configure(state="disabled")

    # --- events ---

    def on_save_key(self):
        key = self.key_var.get().strip()
        if len(key) < 20:
            self.key_var.set("")
            return
        save_api_key(key)
        self.key_var.set("")
        self.show_key_setup(False)

    def on_run(self):
        channel = self.channel_var.get().strip()
        if not channel or self.run:
            return
        self.set_stage(-1)
        self.note_var.set("")
        self.set_running(True)
        self.run = AuditRun(channel, self.details_text.get("1.0", "end"), self.events)
        self.run.start()

    def on_cancel(self):
        if self.run:
            self.note_var.set("Cancelling…")
            self.run.cancel()

    def on_open_past(self, _event=None):
        sel = self.tree.selection()
        if sel and sel[0] in self.reports:
            webbrowser.open(self.reports[sel[0]].as_uri())

    def poll(self):
        try:
            while True:
                kind, *args = self.events.get_nowait()
                if kind == "stage":
                    self.set_stage(args[0])
                elif kind == "note":
                    self.note_var.set(args[0])
                elif kind == "done":
                    self.set_stage(len(STAGES))
                    self.set_running(False)
                    self.note_var.set("Done. The report is open in your browser.")
                    self.run = None
                    self.refresh_past()
                    webbrowser.open(args[0].as_uri())
                elif kind == "error":
                    self.set_running(False)
                    self.note_var.set("⚠  " + args[0])
                    self.run = None
        except queue.Empty:
            pass
        self.root.after(150, self.poll)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
