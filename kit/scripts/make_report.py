#!/usr/bin/env python3
"""Build report.html from an audit folder (audit.json + raw.json + images/).

Usage:
    python3 kit/scripts/make_report.py audits/<handle>/<date> [--open]

Uses only Python's standard library. The report opens from disk; no server.
"""

import argparse
import base64
import html
import json
import statistics
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = KIT_ROOT / "kit" / "report-template.html"

VERDICT_STYLE = {
    "Pass": ("b-pass", "✓"),
    "Weak": ("b-weak", "!"),
    "Fail": ("b-fail", "✕"),
    "Not enough data": ("b-ned", "?"),
}
OVERALL = {
    "Yes": ("yes", "✓", "Yes"),
    "Not yet": ("notyet", "!", "Not yet"),
    "No": ("no", "✕", "No"),
}

e = lambda s: html.escape(str(s if s is not None else ""))


def badge(verdict: str) -> str:
    cls, icon = VERDICT_STYLE.get(verdict, ("b-ned", "?"))
    return f'<span class="badge {cls}"><span class="dot" aria-hidden="true">{icon}</span>{e(verdict)}</span>'


def fmt_int(n) -> str:
    return "—" if n is None else f"{n:,}"


def nice_date(iso: str) -> str:
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return f"{d.day} {d.strftime('%b %Y')}"  # portable: no %-d (fails on Windows)
    except Exception:
        return iso or ""


def embed(path: Path) -> str:
    """Return the image as a data: URI so report.html works on its own (moved, emailed, previewed)."""
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


CHECK_IDS = [f"A{i}" for i in range(1, 10)] + [f"B{i}" for i in range(1, 7)] + \
            [f"C{i}" for i in range(1, 4)] + [f"D{i}" for i in range(1, 4)] + \
            [f"E{i}" for i in range(1, 5)] + ["F1", "F2"]


def validate_audit(path: Path) -> str:
    """Return a plain error message, or '' if audit.json is usable."""
    try:
        audit = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return "audit.json was not written."
    except json.JSONDecodeError as err:
        return f"audit.json is not valid JSON ({err})."
    try:
        checks = [c for s in "ABCDEF" for c in audit["sections"][s]["checks"]]
        ids = [c["id"] for c in checks]
        bad = [c["id"] for c in checks if c["verdict"] not in VERDICT_STYLE]
        no_fix = [c["id"] for c in checks if c["verdict"] in ("Weak", "Fail") and not c.get("fix")]
        overall = audit["verdict"]["can_bring_clients"]
        fixes = audit["top_fixes"]
    except (KeyError, TypeError) as err:
        return f"audit.json is missing a part: {err}."
    missing = [i for i in CHECK_IDS if i not in ids]
    if missing:
        return "audit.json is missing checks: " + ", ".join(missing)
    if bad:
        return "audit.json has unknown verdicts on: " + ", ".join(bad)
    if no_fix:
        return "audit.json has Weak or Fail checks without a fix: " + ", ".join(no_fix)
    if overall not in OVERALL:
        return f"audit.json overall verdict must be Yes, Not yet or No (got {overall!r})."
    if not 1 <= len(fixes) <= 3:
        return "audit.json needs 1 to 3 top fixes."
    return ""


def build(folder: Path) -> Path:
    audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    raw = json.loads((folder / "raw.json").read_text(encoding="utf-8"))
    ch, videos = raw["channel"], raw["videos"]
    fetched = datetime.fromisoformat(raw["fetched_at"])

    longs = [v for v in videos if not v["likely_short"]]
    shorts = [v for v in videos if v["likely_short"]]
    med = {
        False: statistics.median([v["views"] for v in longs]) if longs else 0,
        True: statistics.median([v["views"] for v in shorts]) if shorts else 0,
    }
    all_checks = [c for s in audit["sections"].values() for c in s["checks"]]
    passed = sum(c["verdict"] == "Pass" for c in all_checks)

    parts = []

    # Header
    parts.append(f"""
<div class="header">
  <div>
    <div class="eyebrow">ZaktonLabs Channel Audit</div>
    <h1>{e(ch['title'])}</h1>
    <div class="muted"><a href="{e(ch['url'])}">{e(ch['handle'])}</a> · Audited {e(nice_date(audit['audit_date']))}</div>
  </div>
  <div class="small muted">Data used: {', '.join(k for k, v in audit['data_used'].items() if v) or 'public'}</div>
</div>""")
    banner = folder / "images" / "banner.jpg"
    if banner.exists():
        parts.append('<div class="banner" role="img" aria-label="Channel banner" style="background-image:url(\'' + embed(banner) + '\')"></div>')

    # Verdict
    cls, icon, word = OVERALL.get(audit["verdict"]["can_bring_clients"], OVERALL["No"])
    warn = f'<div class="warning-note">⚠ {e(audit["data_warning"])}</div>' if audit.get("data_warning") else ""
    parts.append(f"""
<div class="card verdict {cls}">
  <div class="stripe"></div>
  <div class="body">
    <div class="q">Can this channel bring in clients?</div>
    <div class="a"><span class="icon" aria-hidden="true">{icon}</span>{word}</div>
    <p class="summary">{e(audit['verdict']['summary'])}</p>
    {warn}
  </div>
</div>""")

    # Stat tiles
    subs = ch.get("subscribers")
    parts.append(f"""
<div class="tiles">
  <div class="card tile"><div class="k">Subscribers</div><div class="v">{fmt_int(subs)}</div><div class="s">public count</div></div>
  <div class="card tile"><div class="k">Videos checked</div><div class="v">{len(videos)}</div><div class="s">{len(longs)} long · {len(shorts)} Shorts</div></div>
  <div class="card tile"><div class="k">Typical long video</div><div class="v">{fmt_int(round(med[False]))}</div><div class="s">median views</div></div>
  <div class="card tile"><div class="k">Checks passed</div><div class="v">{passed} / {len(all_checks)}</div><div class="s">{len(audit.get('not_enough_data', []))} need more data</div></div>
</div>""")

    # Top fixes
    fixes = "".join(f"""
  <div class="card fix">
    <div class="n">{i}</div>
    <div><div class="tag">{e(f['check'])} · {e(next((c['name'] for c in all_checks if c['id'] == f['check']), ''))}</div><p>{e(f['fix'])}</p></div>
  </div>""" for i, f in enumerate(audit["top_fixes"], 1))
    parts.append(f'<section><h2>Fix these first</h2><div class="fixes">{fixes}</div></section>')

    # Scorecard
    rows = []
    for key, sec in audit["sections"].items():
        counts = {k: sum(c["verdict"] == k for c in sec["checks"]) for k in VERDICT_STYLE}
        cells = "".join(f'<td class="num{" zero" if counts[k] == 0 else ""}">{counts[k]}</td>' for k in VERDICT_STYLE)
        rows.append(f'<tr><td class="sec"><span>{e(key)}</span>{e(sec["name"])}</td>{cells}</tr>')
    heads = "".join(f"<th>{badge(k)}</th>" for k in VERDICT_STYLE)
    parts.append(f"""
<section><h2>Scorecard</h2>
<div class="card scroll"><table class="score"><thead><tr><th>Section</th>{heads}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</section>""")

    # Checks by section
    secs = []
    for key, sec in audit["sections"].items():
        checks = []
        for c in sec["checks"]:
            fx = f'<p class="fx"><b>Fix:</b> {e(c["fix"])}</p>' if c.get("fix") else ""
            ned = " ned" if c["verdict"] == "Not enough data" else ""
            checks.append(f"""
  <div class="check{ned}">
    <div>{badge(c['verdict'])}<div class="id">{e(c['id'])}</div></div>
    <div><h3>{e(c['name'])}</h3><p class="ev">{e(c['evidence'])}</p>{fx}</div>
  </div>""")
        secs.append(f"""
<details class="card sec" open>
  <summary><span>{e(key)} · {e(sec['name'])}</span><span class="small muted">{len(sec['checks'])} checks <span class="chev">›</span></span></summary>
  {''.join(checks)}
</details>""")
    parts.append(f'<section><h2>Every check, with evidence</h2>{"".join(secs)}</section>')

    # Videos
    vmax = max([v["views"] for v in videos] or [1]) or 1
    vrows = []
    for v in videos:
        age = max((fetched - datetime.fromisoformat(v["published_at"].replace("Z", "+00:00"))).days, 1)
        local = folder / "images" / f"thumb_{v['id']}.jpg"
        src = embed(local) if local.exists() else (v.get("thumbnail_url") or "")
        is_out = v["views"] >= 3 * med[v["likely_short"]] and med[v["likely_short"]] > 0
        pct = max(v["views"] / vmax * 100, 0.5)
        pills = f'<span class="pill">{"Short" if v["likely_short"] else "Long"}</span>'
        if is_out:
            pills += '<span class="pill out">Outlier</span>'
        pills = f'<div class="pills">{pills}</div>'
        vrows.append(f"""
<tr>
  <td><a href="{e(v['url'])}"><img src="{e(src)}" alt="" loading="lazy"></a></td>
  <td><a class="t" href="{e(v['url'])}">{e(v['title'])}</a><div class="small muted">{e(nice_date(v['published_at']))}</div></td>
  <td>{pills}</td>
  <td><div class="viewbar" title="{v['views']:,} views"><div class="track"><div class="fill" style="width:{pct:.1f}%"></div></div><span class="val">{v['views']:,}</span></div></td>
  <td class="num">{v['views'] / age:.1f}</td>
</tr>""")
    parts.append(f"""
<section><h2>Videos</h2>
<p class="small muted">Outlier = at least 3× the median views of the same type (long median {fmt_int(round(med[False]))}, Shorts median {fmt_int(round(med[True]))}).</p>
<div class="card scroll"><table class="vtable">
<thead><tr><th></th><th>Video</th><th>Type</th><th>Views</th><th class="num">Views / day</th></tr></thead>
<tbody>{''.join(vrows)}</tbody></table></div>
</section>""")

    # Unlock
    if audit.get("unlock_notes"):
        parts.append(f"""
<section><div class="card unlock"><h2>Unlock {len(audit.get('not_enough_data', []))} more checks</h2>
<p class="muted" style="margin:0">{e(audit['unlock_notes'])}</p></div></section>""")

    parts.append(f"""
<footer>
  <span>Suggested re-audit: {e(nice_date(audit.get('reaudit_date', '')))}</span>
  <span>ZaktonLabs Channel Audit Kit v{e(audit.get('kit_version', ''))} · Public data from YouTube Data API, fetched {e(nice_date(raw['fetched_at']))}</span>
</footer>""")

    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", e(f"{ch['title']} · Channel Audit")).replace("{{BODY}}", "\n".join(parts))
    out = folder / "report.html"
    out.write_text(page, encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build report.html for one audit.")
    parser.add_argument("folder", help="audits/<handle>/<date>")
    parser.add_argument("--open", action="store_true", help="open the report when done")
    args = parser.parse_args()
    folder = Path(args.folder)
    if not folder.is_absolute():
        folder = KIT_ROOT / folder
    if not (folder / "raw.json").exists():
        sys.exit(f"Missing raw.json in {folder}")
    problem = validate_audit(folder / "audit.json")
    if problem:
        sys.exit(f"Can't build the report: {problem}")
    out = build(folder)
    print(f"Saved: {out.relative_to(KIT_ROOT)}")
    if args.open:
        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    main()
