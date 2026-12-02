#!/usr/bin/env python3
"""Build report.html from an audit folder (audit.json + raw.json + summary.json + images/).

Usage:
    python3 kit/scripts/make_report.py audits/<handle>/<date> [--open]

The report has three tabs: Clients, Monetization, Growth. It opens from disk (no server),
works without internet (images are embedded), and prints all three tabs in order.
Audits made with kit v0.1 still open; their Monetization tab asks for a re-run.
Uses only Python's standard library.
"""

import argparse
import base64
import html
import json
import re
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
STATUS_STYLE = {  # section G
    "In use": ("b-pass", "✓"),
    "Likely": ("b-likely", ""),
    "Not seen": ("b-ned", "–"),
    "Can't tell": ("b-ned", "?"),
}
G1_STYLE = {
    "Likely qualifies": ("b-pass", "✓"),
    "Getting close": ("b-weak", "!"),
    "Not yet": ("b-ned", "–"),
    "Can't tell": ("b-ned", "?"),
}
OVERALL = {  # css class, icon, label
    "Yes, already does": ("yes", "✓", "Yes, already does"),
    "Set up, not proven": ("setup", "◐", "Set up, not proven"),
    "Not yet": ("notyet", "!", "Not yet"),
    "No": ("no", "✕", "No"),
    "Yes": ("yes", "✓", "Yes"),  # kit v0.1
}
CHANNEL_TYPES = ("Client channel", "Audience channel", "Not set up yet")
CHECK_IDS = [f"A{i}" for i in range(1, 10)] + [f"B{i}" for i in range(1, 7)] + \
            [f"C{i}" for i in range(1, 4)] + [f"D{i}" for i in range(1, 4)] + \
            [f"E{i}" for i in range(1, 5)] + ["F1", "F2"]
G_IDS = [f"G{i}" for i in range(1, 7)]

e = lambda s: html.escape(str(s if s is not None else ""))


def badge(label: str, styles=VERDICT_STYLE) -> str:
    cls, icon = styles.get(label, ("b-ned", "?"))
    return f'<span class="badge {cls}"><span class="dot" aria-hidden="true">{icon}</span>{e(label)}</span>'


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


def is_v2(audit: dict) -> bool:
    return str(audit.get("kit_version", "0.1")) >= "0.2"


# ---------- validation ----------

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
    if not 1 <= len(fixes) <= 3:
        return "audit.json needs 1 to 3 top fixes."
    if not is_v2(audit):
        if overall not in ("Yes", "Not yet", "No"):
            return f"audit.json overall verdict must be Yes, Not yet or No (got {overall!r})."
        return ""

    allowed = [k for k in OVERALL if k != "Yes"]
    if overall not in allowed:
        return "audit.json overall verdict must be one of: " + ", ".join(allowed) + f" (got {overall!r})."
    if audit.get("channel_type") not in CHANNEL_TYPES:
        return "audit.json channel_type must be one of: " + ", ".join(CHANNEL_TYPES)
    if not isinstance(audit.get("proof"), list):
        return "audit.json proof must be a list (empty if there is none)."
    if overall == "Yes, already does" and not audit["proof"]:
        return "audit.json says 'Yes, already does' but lists no proof."
    try:
        g = audit["sections"]["G"]["checks"]
    except (KeyError, TypeError):
        return "audit.json is missing section G (Monetization)."
    gmissing = [i for i in G_IDS if i not in [c.get("id") for c in g]]
    if gmissing:
        return "audit.json is missing monetization checks: " + ", ".join(gmissing)
    gbad = [c["id"] for c in g if c.get("status") not in STATUS_STYLE]
    if gbad:
        return "audit.json has unknown monetization statuses on: " + ", ".join(gbad)
    if audit.get("g1_verdict") not in G1_STYLE:
        return "audit.json g1_verdict must be one of: " + ", ".join(G1_STYLE)
    if len(audit.get("monetization_suggestions", [])) > 3:
        return "audit.json has more than 3 monetization suggestions."
    return ""


# ---------- report pieces ----------

# Checks hidden from the report while they have no data, because public data can't fill them (or, for A7,
# the kit can't check it yet). The owner box at the end of the Growth tab says what would.
HIDE_WHEN_NO_DATA = {"A7", "A8", "A9", "B2", "C3", "D1", "D2", "F1", "F2"}
OWNER_ITEMS = [  # (checks it unlocks, plain wording)
    ({"A8", "A9", "F1", "F2"},
     "<b>A few answers.</b> Do you send your videos to possible clients (messages, email, LinkedIn)? "
     "How do you know which videos bring enquiries? How many hours a week can you spend on the channel?{rhythm} "
     "Do you prefer being on camera, voiceover or screen recording?"),
    ({"B2", "C3", "D2"},
     "<b>Three numbers from YouTube Studio</b> (only the owner can sign in to see them): where views come from, "
     "how often people click a video after seeing its thumbnail, and where viewers stop watching."),
    ({"D1"},
     "<b>Transcripts of 1–3 long videos</b>, to check whether each video says what the viewer gets in its first "
     "15 seconds. YouTube only gives transcripts to the owner, so the kit can't fetch them. The owner can download "
     "them in YouTube Studio, or anyone can copy one from the video page (<i>…more → Show transcript</i>)."),
]


def owner_box(all_af: dict, hidden: set, summary: dict) -> str:
    """The 'owner information' card at the end of the Growth tab."""
    weeks = summary.get("uploads_per_week_last_8") or []
    rhythm = (f" (This channel posts about {round(sum(weeks) / len(weeks))} videos a week now; the hours show "
              "whether that pace can last.)") if weeks else ""
    items = [text.replace("{rhythm}", rhythm) for ids, text in OWNER_ITEMS if ids & hidden]
    extra = []
    if "A7" in hidden:
        extra.append("Not checked in this kit version: whether buyers search YouTube for this topic.")
    if not items and not extra:
        return ""
    lis = "".join(f"<li>{t}</li>" for t in items)
    body = (f"""<p>Some checks need information only the channel owner has, so they're left out of this report.
If you own this channel, or the owner shares this with you, type <b>add owner info</b> in the Claude chat.
Claude asks for each item, says where to find it, and runs the audit again.</p><ul>{lis}</ul>""" if items else "")
    body += "".join(f'<p class="small">{t}</p>' for t in extra)
    title = "Are you the owner, or can you ask them?" if items else "More you can add"
    return f'<section><div class="card unlock"><h2>{title}</h2><div class="muted">{body}</div></div></section>'

def check_rows(checks: list) -> str:
    out = []
    for c in checks:
        fx = f'<p class="fx"><b>Fix:</b> {e(c["fix"])}</p>' if c.get("fix") else ""
        ned = " ned" if c["verdict"] == "Not enough data" else ""
        out.append(f"""
  <div class="check{ned}">
    <div>{badge(c['verdict'])}<div class="id">{e(c['id'])}</div></div>
    <div><h3>{e(c['name'])}</h3><p class="ev">{e(c['evidence'])}</p>{fx}</div>
  </div>""")
    return "".join(out)


def section_block(key: str, sec: dict) -> str:
    return f"""
<details class="card sec" id="sec-{e(key)}" open>
  <summary><span>{e(key)} · {e(sec['name'])}</span><span class="small muted">{len(sec['checks'])} checks <span class="chev">›</span></span></summary>
  {check_rows(sec['checks'])}
</details>"""


def meter(label: str, value, target: int, shown: str, sub: str = "") -> str:
    met = value is not None and value >= target
    pct = 0 if value is None else min(value / target * 100, 100)
    tick = " ✓" if met else ""
    return f"""
  <div class="meter{' met' if met else ''}">
    <div class="row"><b>{e(label)}{tick}</b><span class="val">{e(shown)}</span></div>
    <div class="track" role="img" aria-label="{e(label)}: {e(shown)}"><div class="fill" style="width:{pct:.1f}%"></div></div>
    {f'<div class="s">{e(sub)}</div>' if sub else ''}
  </div>"""


def build(folder: Path) -> Path:
    audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    raw = json.loads((folder / "raw.json").read_text(encoding="utf-8"))
    summary_file = folder / "summary.json"
    summary = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.exists() else {}
    ch, videos = raw["channel"], raw["videos"]
    fetched = datetime.fromisoformat(raw["fetched_at"])
    v2 = is_v2(audit)

    longs = [v for v in videos if not v["likely_short"]]
    shorts = [v for v in videos if v["likely_short"]]
    med = {
        False: statistics.median([v["views"] for v in longs]) if longs else 0,
        True: statistics.median([v["views"] for v in shorts]) if shorts else 0,
    }
    # Checks only the owner can unlock are hidden while they lack data; the owner box lists them instead.
    all_af = {c["id"]: c for k, s in audit["sections"].items() if k in "ABCDEF" for c in s["checks"]}
    hidden = {i for i in HIDE_WHEN_NO_DATA if all_af.get(i, {}).get("verdict") == "Not enough data"}
    sections = {k: {**s, "checks": [c for c in s["checks"] if c["id"] not in hidden]}
                for k, s in audit["sections"].items() if k in "ABCDEF"}
    sections = {k: s for k, s in sections.items() if s["checks"]}  # e.g. F disappears until the owner adds info
    af_checks = [c for s in sections.values() for c in s["checks"]]
    passed = sum(c["verdict"] == "Pass" for c in af_checks)
    ned_left = sum(c["verdict"] == "Not enough data" for c in af_checks)  # rare now: e.g. a private trailer
    cols = [k for k in VERDICT_STYLE if k != "Not enough data" or ned_left]
    head, clients, money, growth = [], [], [], []

    # ----- header (above the tabs)
    used = ", ".join(k.replace("_", " ") for k, v in audit["data_used"].items() if v) or "public"
    head.append(f"""
<div class="header">
  <div>
    <div class="eyebrow">ZaktonLabs Channel Audit</div>
    <h1>{e(ch['title'])}</h1>
    <div class="muted"><a href="{e(ch['url'])}">{e(ch['handle'])}</a> · Audited {e(nice_date(audit['audit_date']))}</div>
  </div>
  <div class="small muted">Data used: {e(used)}</div>
</div>""")
    banner = folder / "images" / "banner.jpg"
    if banner.exists():
        head.append('<div class="banner" role="img" aria-label="Channel banner" style="background-image:url(\'' + embed(banner) + '\')"></div>')

    # ----- Clients tab
    cls, icon, word = OVERALL.get(audit["verdict"]["can_bring_clients"], OVERALL["No"])
    warn = f'<div class="warning-note">⚠ {e(audit["data_warning"])}</div>' if audit.get("data_warning") else ""
    ctype = f'<div class="type-pill">{e(audit["channel_type"])}</div>' if v2 else ""
    proof = ""
    if v2 and audit.get("proof"):
        items = "".join(f'<li><span class="src">{e(p.get("source"))}:</span> {e(p.get("evidence"))}</li>' for p in audit["proof"])
        proof = f'<div class="proof"><b>Proof of paying clients or customers</b><ul>{items}</ul></div>'
    clients.append(f"""
<div class="card verdict {cls}">
  <div class="stripe"></div>
  <div class="body">
    {ctype}
    <div class="q">Can this channel bring in clients?</div>
    <div class="a"><span class="icon" aria-hidden="true">{icon}</span>{e(word)}</div>
    <p class="summary">{e(audit['verdict']['summary'])}</p>
    {proof}
    {warn}
  </div>
</div>""")
    subs = ch.get("subscribers")
    clients.append(f"""
<div class="tiles">
  <div class="card tile"><div class="k">Subscribers</div><div class="v">{fmt_int(subs)}</div><div class="s">public count</div></div>
  <div class="card tile"><div class="k">Videos checked</div><div class="v">{len(videos)}</div><div class="s">{len(longs)} long · {len(shorts)} Shorts</div></div>
  <div class="card tile"><div class="k">Typical long video</div><div class="v">{fmt_int(round(med[False]))}</div><div class="s">median views</div></div>
  <div class="card tile"><div class="k">Checks passed</div><div class="v">{passed} / {len(af_checks)}</div><div class="s">{f"{ned_left} need more data" if ned_left else "checks public data can answer"}</div></div>
</div>""")
    fixes = "".join(f"""
  <div class="card fix">
    <div class="n">{i}</div>
    <div><div class="tag">{e(f['check'])} · {e(next((c['name'] for c in af_checks if c['id'] == f['check']), ''))}</div><p>{e(f['fix'])}</p></div>
  </div>""" for i, f in enumerate(audit["top_fixes"], 1))
    clients.append(f'<section><h2>Fix these first</h2><div class="fixes">{fixes}</div></section>')
    if "A" in sections:
        clients.append(f'<section><h2>Client checks, with evidence</h2>{section_block("A", sections["A"])}</section>')

    # ----- Monetization tab
    if v2:
        g = {c["id"]: c for c in audit["sections"]["G"]["checks"]}
        g1n = summary.get("g1", {})
        wh = g1n.get("watch_hours_estimate", {})
        th = g1n.get("thresholds") or {"subscribers": 1000, "watch_hours_12m": 4000, "shorts_views_90d": 10_000_000}
        subs_shown = "hidden" if g1n.get("subscribers_hidden") else f"{fmt_int(subs)} / {fmt_int(th['subscribers'])}"
        meters = meter("Subscribers", subs, th["subscribers"], subs_shown)
        if wh:
            meters += meter("Watch hours, last 12 months (estimate)", wh.get("low"), th["watch_hours_12m"],
                            f"about {fmt_int(wh.get('mid'))} / {fmt_int(th['watch_hours_12m'])}",
                            f"Range {fmt_int(wh.get('low'))}–{fmt_int(wh.get('high'))}, from views × length × share watched. "
                            "Long videos published in the last 12 months only.")
            meters += meter("or Shorts views, last 90 days", g1n.get("shorts_views_last_90_days_min"), th["shorts_views_90d"],
                            f"at least {fmt_int(g1n.get('shorts_views_last_90_days_min'))} / {fmt_int(th['shorts_views_90d'])}",
                            "A minimum: only the Shorts fetched for this audit count.")
        rule = (f"YouTube asks new channels for {fmt_int(th['subscribers'])} subscribers and either "
                f"{fmt_int(th['watch_hours_12m'])} watch hours in 12 months or {fmt_int(th['shorts_views_90d'])} Shorts views in 90 days. "
                + (th.get("note", "") + " " if th.get("note") else ""))
        money.append(f"""
<section><h2>Ad revenue</h2>
<div class="card">
  <div class="g1-head"><h3>Does this channel qualify for YouTube ad revenue?</h3>{badge(audit['g1_verdict'], G1_STYLE)}</div>
  <div class="meters">{meters}</div>
  <div class="g1-note">{e(g['G1']['evidence'])}<br><br>{e(rule)}{'' if 'monetized' in g['G1']['evidence'] else "Qualifying is not the same as being monetized: YouTube doesn't publish that."}</div>
</div></section>""")
        def names_cell(c):
            names = [n for n in c.get("names") or [] if str(n).strip()][:8]
            return "".join(f'<span class="who">{e(n)}</span>' for n in names) or '<span class="muted">—</span>'
        rows = "".join(f'<tr><td class="name">{e(g[i]["name"])}</td><td>{badge(g[i]["status"], STATUS_STYLE)}</td>'
                       f'<td class="names">{names_cell(g[i])}</td>'
                       f'<td class="ev">{e(g[i]["evidence"])}</td></tr>' for i in G_IDS[1:] if i in g)
        money.append(f"""
<section><h2>How it earns now</h2>
<div class="card scroll"><table class="streams"><thead><tr><th>Income stream</th><th>Status</th><th>Who / where</th><th>Evidence</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="note">Found from public data only. "Not seen" doesn't mean it isn't there.</p>
</section>""")
        ideas = audit.get("monetization_suggestions", [])
        if ideas:
            cards = "".join(f"""
  <div class="card idea">
    <h3>{e(s.get('idea'))}</h3>
    <p class="why">{e(s.get('evidence'))}</p>
    <p class="step"><b>First step:</b> {e(s.get('first_step'))}</p>
  </div>""" for s in ideas)
            money.append(f'<section><h2>How it could earn more</h2><div class="fixes">{cards}</div></section>')
    else:
        money.append('<section><div class="card unlock"><h2>Not in this audit</h2><p class="muted" style="margin:0">'
                     'This audit was made with kit v0.1, before monetization checks existed. Run the audit again to fill this tab.</p></div></section>')

    # ----- Growth tab
    rows = []
    for key, sec in sections.items():
        counts = {k: sum(c["verdict"] == k for c in sec["checks"]) for k in cols}
        cells = "".join(f'<td class="num{" zero" if counts[k] == 0 else ""}">{counts[k]}</td>' for k in cols)
        rows.append(f'<tr><td class="sec"><span>{e(key)}</span>{e(sec["name"])}</td>{cells}</tr>')
    heads = "".join(f"<th>{badge(k)}</th>" for k in cols)
    growth.append(f"""
<section><h2>Scorecard</h2>
<div class="card scroll"><table class="score"><thead><tr><th>Section</th>{heads}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</section>""")
    a_link = (f'<a class="card jump" href="#sec-A"><span>A · Client potential</span>'
              f'<span class="go">{len(sections["A"]["checks"])} checks, on the Clients tab →</span></a>') if "A" in sections else ""
    growth.append('<section><h2>Every growth check, with evidence</h2>' + a_link +
                  "".join(section_block(k, s) for k, s in sections.items() if k != "A") + "</section>")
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
        vrows.append(f"""
<tr>
  <td><a href="{e(v['url'])}"><img src="{e(src)}" alt="" loading="lazy"></a></td>
  <td><a class="t" href="{e(v['url'])}">{e(v['title'])}</a><div class="small muted">{e(nice_date(v['published_at']))}</div></td>
  <td><div class="pills">{pills}</div></td>
  <td><div class="viewbar" title="{v['views']:,} views"><div class="track"><div class="fill" style="width:{pct:.1f}%"></div></div><span class="val">{v['views']:,}</span></div></td>
  <td class="num">{v['views'] / age:.1f}</td>
</tr>""")
    if vrows:
        growth.append(f"""
<section><h2>Videos</h2>
<p class="small muted">Outlier = at least 3× the median views of the same type (long median {fmt_int(round(med[False]))}, Shorts median {fmt_int(round(med[True]))}).</p>
<div class="card scroll"><table class="vtable">
<thead><tr><th></th><th>Video</th><th>Type</th><th>Views</th><th class="num">Views / day</th></tr></thead>
<tbody>{''.join(vrows)}</tbody></table></div>
</section>""")
    growth.append(owner_box(all_af, hidden, summary))

    # ----- assemble
    tabs = [("clients", "Clients", clients), ("monetization", "Monetization", money), ("growth", "Growth", growth)]
    bar = "".join(f'<button class="tab" role="tab" type="button" id="t-{k}" data-tab="{k}" aria-controls="p-{k}">{label}</button>'
                  for k, label, _ in tabs)
    panels = "".join(f'<div class="panel" role="tabpanel" id="p-{k}" aria-labelledby="t-{k}">'
                     f'<h2 class="panel-title">{label}</h2>{"".join(body)}</div>' for k, label, body in tabs)
    vfile = KIT_ROOT / "VERSION"
    kit_v = vfile.read_text(encoding="utf-8").strip() if vfile.exists() else str(audit.get("kit_version", ""))
    footer = f"""
<footer>
  <span>Suggested re-audit: {e(nice_date(audit.get('reaudit_date', '')))}</span>
  <span>ZaktonLabs Channel Audit Kit v{e(kit_v)} · Public data from YouTube Data API, fetched {e(nice_date(raw['fetched_at']))}</span>
</footer>"""
    body = "\n".join(head) + f'<div class="tabs" role="tablist" aria-label="Report sections">{bar}</div>' + panels + footer

    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{TITLE}}", e(f"{ch['title']} · Channel Audit")).replace("{{BODY}}", body)
    out = folder / "report.html"
    out.write_text(page, encoding="utf-8")
    return out


INDEX_CSS = """
.list { width: 100%; border-collapse: collapse; }
.list th, .list td { padding: 14px 16px; text-align: left; border-bottom: 1px solid var(--border); vertical-align: middle; }
.list tr:last-child td { border-bottom: 0; }
.list th { font-size: 12px; font-weight: 600; color: var(--text-2); text-transform: uppercase; letter-spacing: .05em; }
.list .ch b { display: block; }
.list .ch span, .list .old { color: var(--text-2); font-size: 14px; }
.vp { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; font-weight: 600; }
.vp i { width: 10px; height: 10px; border-radius: 50%; background: var(--neutral); }
.vp.yes i { background: var(--good); } .vp.setup i { background: var(--warning); }
.vp.notyet i { background: var(--serious); } .vp.no i { background: var(--critical); }
a.open { color: var(--accent); font-weight: 600; text-decoration: none; white-space: nowrap; }
a.open:hover { text-decoration: underline; }
"""


def build_index() -> Path:
    """audits/index.html: one page listing every audit, each linking to its report."""
    audits_dir = KIT_ROOT / "audits"
    rows = []
    found = sorted(audits_dir.glob("*/*/audit.json"), key=lambda p: p.parent.parent.name)  # A–Z within a day
    for f in sorted(found, key=lambda p: p.parent.name, reverse=True):  # newest day first
        report = f.parent / "report.html"
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ch = a.get("channel", {})
        cls, _, word = OVERALL.get(a.get("verdict", {}).get("can_bring_clients"), ("", "", "—"))
        link = (f'<a class="open" href="{e(report.relative_to(audits_dir).as_posix())}" target="_blank" rel="noopener">Open report →</a>'
                if report.exists() else '<span class="old">No report yet</span>')
        old = "" if is_v2(a) else ' <span class="old">(older kit: run again for all tabs)</span>'
        rows.append(f"""<tr>
  <td class="ch"><b>{e(ch.get('name') or ch.get('handle'))}</b><span>{e(ch.get('handle', ''))}</span></td>
  <td style="white-space:nowrap">{e(nice_date(a.get('audit_date', f.parent.name)))}</td>
  <td>{e(a.get('channel_type', '—'))}</td>
  <td><span class="vp {cls}"><i aria-hidden="true"></i>{e(word)}</span>{old}</td>
  <td>{e(a.get('g1_verdict', '—'))}</td>
  <td>{link}</td>
</tr>""")
    style = re.search(r"<style>(.*?)</style>", TEMPLATE.read_text(encoding="utf-8"), re.S)
    body = (f"""<div class="card scroll"><table class="list">
<thead><tr><th>Channel</th><th>Audited</th><th>Type</th><th>Can it bring in clients?</th><th>Ad revenue</th><th></th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>""" if rows else '<div class="card unlock"><p>No audits yet. Type <b>audit @handle</b> in the Claude chat.</p></div>')
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Your channel audits</title>
<style>{style.group(1) if style else ''}{INDEX_CSS}</style></head>
<body><main class="wrap">
<div class="header"><div><div class="eyebrow">ZaktonLabs Channel Audit</div><h1>Your channel audits</h1>
<div class="muted">{len(rows)} audit{'s' if len(rows) != 1 else ''}, newest first. Click a report to read it.</div></div></div>
<section>{body}</section>
</main></body></html>"""
    out = audits_dir / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build report.html for one audit, or the list of all audits.")
    parser.add_argument("folder", nargs="?", help="audits/<handle>/<date>")
    parser.add_argument("--open", action="store_true", help="open the page when done")
    parser.add_argument("--index", action="store_true", help="only rebuild audits/index.html (the list of all audits)")
    args = parser.parse_args()
    if args.index or not args.folder:
        out = build_index()
        print(f"Saved: {out.relative_to(KIT_ROOT)}")
        if args.open:
            webbrowser.open(out.as_uri())
        return
    folder = Path(args.folder)
    if not folder.is_absolute():
        folder = KIT_ROOT / folder
    folder = folder.resolve()
    if not (folder / "raw.json").exists():
        sys.exit(f"Missing raw.json in {folder}")
    problem = validate_audit(folder / "audit.json")
    if problem:
        sys.exit(f"Can't build the report: {problem}")
    out = build(folder)
    print(f"Saved: {out.relative_to(KIT_ROOT) if out.is_relative_to(KIT_ROOT) else out}")
    if folder.is_relative_to(KIT_ROOT / "audits"):
        build_index()  # keep the list of all audits current
    if args.open:
        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    main()
