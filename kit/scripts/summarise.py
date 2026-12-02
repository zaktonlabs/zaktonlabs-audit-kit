#!/usr/bin/env python3
"""Work out the numbers every audit needs, so they're the same every time.

Usage:
    python3 kit/scripts/summarise.py audits/<handle>/<date> [--offline]

Reads raw.json. Writes:
  summary.json     medians, outliers, views per day, links by type, monetization signals,
                   ad-revenue numbers, upload rhythm, comparison with the previous audit
  offer_page.json  member count, price and visible text of the channel's main offer pages
                   (skipped with --offline; never stops the audit if a page can't be read)

Uses only Python's standard library.
"""

import argparse
import html
import json
import re
import statistics
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from fetch_channel import SSL_CTX  # noqa: E402  (same certificate fix as the fetch)

URL_RE = re.compile(r"https?://[^\s<>()\"']+")
RETENTION = {"low": 0.2, "mid": 0.35, "high": 0.5}  # share of each long video watched, for the estimate

PRODUCT_HOSTS = ("skool.com", "gumroad.com", "stan.store", "kajabi.com", "mykajabi.com", "teachable.com",
                 "thinkific.com", "podia.com", "whop.com", "circle.so", "mn.co", "patreon.com",
                 "substack.com", "lemonsqueezy.com", "payhip.com", "shopify.com", "myshopify.com")
SERVICE_HOSTS = ("calendly.com", "cal.com", "tidycal.com", "savvycal.com", "zcal.co", "meetings.hubspot.com")
AFFILIATE_HOSTS = ("amzn.to", "geni.us", "go.skimresources.com", "shareasale.com", "partnerstack.com",
                   "impact.com", "rstyle.me", "howl.me")
FAN_HOSTS = ("ko-fi.com", "buymeacoffee.com", "teespring.com", "spring.com", "bonfire.com",
             "fourthwall.com", "redbubble.com", "patreon.com")
SOCIAL_HOSTS = ("twitter.com", "x.com", "instagram.com", "tiktok.com", "linkedin.com", "facebook.com",
                "threads.net", "discord.gg", "discord.com", "linktr.ee", "beacons.ai")

PHRASES = {
    "G2": [r"sponsored by", r"#ad\b", r"paid promotion", r"partnered with", r"thanks to \S+ for sponsoring",
           r"promo code", r"discount code", r"use code \w+", r"business inquir", r"for inquiries",
           r"sponsorship inquir", r"partnership inquir"],
    "G3": [r"affiliate", r"(earn|receive|get) a (small )?commission", r"i may earn"],
    "G4": [r"my course", r"join (the|my|our) community", r"masterclass", r"\bcohort\b", r"membership site",
           r"\btemplates?\b.*\b(shop|store|buy)\b", r"\bebook\b"],
    "G5": [r"work with me", r"book a (call|consult)", r"\bconsulting\b", r"\bagency\b", r"hire (me|us)",
           r"done[- ]for[- ]you", r"for business"],
    "G6": [r"join this channel", r"channel membership", r"super thanks", r"\bmerch\b", r"buy me a coffee"],
}


def ad_thresholds(on: datetime) -> dict:
    """YouTube Partner Programme entry thresholds for ad revenue on a given date.
    Checked 2 Dec 2026 (support.google.com/youtube/answer/72851 and /12843009). Update here if YouTube changes them."""
    if on.date() >= datetime(2027, 2, 1).date():
        return {"subscribers": 1000, "watch_hours_12m": 8000, "shorts_views_90d": 20_000_000,
                "rule_from": "2027-02-01", "note": "New channels from 1 Feb 2027. Channels already in the programme keep their status."}
    return {"subscribers": 1000, "watch_hours_12m": 4000, "shorts_views_90d": 10_000_000,
            "rule_from": "before 2027-02-01", "note": "From 1 Feb 2027 new channels need 8,000 watch hours or 20 million Shorts views."}


def host_of(url: str) -> str:
    h = urlparse(url).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def matches(host: str, hosts) -> bool:
    return any(host == h or host.endswith("." + h) for h in hosts)


def link_type(url: str) -> str:
    h = host_of(url)
    q = urlparse(url).query.lower()
    if matches(h, ("youtube.com", "youtu.be")):
        return "youtube"
    if matches(h, AFFILIATE_HOSTS) or re.search(r"(^|&)(tag|ref|via|aff|affiliate|fpr|referral)=", q) \
            or "/ref/" in url.lower():
        return "affiliate"
    if matches(h, SERVICE_HOSTS):
        return "service"
    if matches(h, PRODUCT_HOSTS):
        return "product"
    if matches(h, FAN_HOSTS):
        return "fan"
    if matches(h, SOCIAL_HOSTS):
        return "social"
    return "other"


def youtube_id(url: str):
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", url)
    return m.group(1) if m else None


def clean_url(url: str) -> str:
    return url.rstrip(".,;:!?)]}'\"")


def links_in(text: str) -> list:
    return [clean_url(u) for u in URL_RE.findall(text or "")]


def first_lines(text: str, n: int = 3) -> list:
    return [l.strip() for l in (text or "").splitlines() if l.strip()][:n]


def to_dt(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


# ---------- offer pages ----------

class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


def read_offer_page(url: str) -> dict:
    out = {"url": url, "ok": False}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) ZaktonLabsAuditKit/0.2",
                                                   "Accept-Language": "en"})
        with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
            page = resp.read(3_000_000).decode("utf-8", errors="ignore")
    except Exception as err:
        out["note"] = f"Couldn't read the page ({type(err).__name__}). Skipped."
        return out
    out["ok"] = True
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    desc = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', page, re.I)
    out["title"] = html.unescape(title.group(1).strip()) if title else ""
    out["description"] = html.unescape(desc.group(1).strip()) if desc else ""

    # Skool: the page carries its public group data. Keep only name, members and price (no member names).
    if host_of(url).endswith("skool.com"):
        m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S)
        try:
            meta = json.loads(m.group(1))["props"]["pageProps"]["currentGroup"]["metadata"]
            out["kind"] = "skool"
            out["name"] = meta.get("displayName", "")
            out["members"] = int(meta["totalMembers"]) if meta.get("totalMembers") else None
            price = json.loads(meta["displayPrice"]) if meta.get("displayPrice") else None
            if price and price.get("amount"):
                out["price"] = f"{price['amount'] / 100:g} {price.get('currency', '').upper()}"
                out["price_interval"] = price.get("recurring_interval", "")
            else:
                out["price"] = "free"
            out["about"] = (meta.get("lpDescription") or "")[:1500]
            return out
        except Exception:
            pass  # fall through to plain text

    parser = TextOnly()
    try:
        parser.feed(page)
    except Exception:
        pass
    text = re.sub(r"\s+", " ", " ".join(parser.parts))
    out["kind"] = "page"
    out["text"] = text[:2000]
    if len(text) < 200:
        out["note"] = "Very little text without JavaScript; numbers may be missing."
    return out


# ---------- summary ----------

def summarise(folder: Path, offline: bool = False) -> dict:
    raw = json.loads((folder / "raw.json").read_text(encoding="utf-8"))
    ch, videos = raw["channel"], raw["videos"]
    fetched = datetime.fromisoformat(raw["fetched_at"])
    longs = [v for v in videos if not v["likely_short"]]
    shorts = [v for v in videos if v["likely_short"]]
    long_ids = {v["id"] for v in longs}

    def med(group):
        return statistics.median([v["views"] for v in group]) if group else 0

    med_long, med_short = med(longs), med(shorts)

    def age_days(v):
        return max((fetched - to_dt(v["published_at"])).days, 1)

    per_video = []
    for v in videos:
        m = med_short if v["likely_short"] else med_long
        links = links_in(v["description"])
        per_video.append({
            "id": v["id"], "title": v["title"], "type": "Short" if v["likely_short"] else "Long",
            "published": v["published_at"][:10], "age_days": age_days(v), "views": v["views"],
            "views_per_day": round(v["views"] / age_days(v), 1),
            "outlier": bool(m) and v["views"] >= 3 * m,
            "first_3_lines": first_lines(v["description"]),
            "links_in_first_3_lines": [{"url": u, "type": link_type(u)} for u in links_in("\n".join(first_lines(v["description"])))],
            "link_types": dict(Counter(link_type(u) for u in links)),
        })

    # A6: Shorts that link to a long video (by id when we know it, or any youtube video link)
    def links_to_long(v):
        for u in links_in(v["description"]):
            vid = youtube_id(u)
            if vid and vid != v["id"] and (vid in long_ids or "/shorts/" not in u):
                return True
        return False

    shorts_linking = [v["id"] for v in shorts if links_to_long(v)]

    # Links across About + all descriptions
    all_text = [("About", ch.get("description", ""))] + [(v["id"], v["description"]) for v in videos]
    link_counter, link_types = Counter(), {}
    for _, text in all_text:
        for u in set(links_in(text)):
            key = u.split("?")[0].rstrip("/")
            link_counter[key] += 1
            link_types[key] = link_type(u)
    top_links = [{"url": u, "type": link_types[u], "appears_in": n} for u, n in link_counter.most_common(15)]

    # Monetization signals: phrase hits and link hits, with where they came from
    signals = {g: [] for g in ("G2", "G3", "G4", "G5", "G6")}
    for src, text in all_text:
        low = (text or "").lower()
        for g, pats in PHRASES.items():
            for p in pats:
                m = re.search(p, low)
                if m:
                    start = max(m.start() - 40, 0)
                    signals[g].append({"source": src, "match": (text or "")[start:m.end() + 60].replace("\n", " ").strip()})
                    break
        for u in set(links_in(text)):
            t = link_type(u)
            g = {"affiliate": "G3", "product": "G4", "service": "G5", "fan": "G6"}.get(t)
            if g:
                signals[g].append({"source": src, "link": u})
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", ch.get("description", "") or ""):
        signals["G2"].append({"source": "About", "match": "About text contains a contact email"})
    signals = {g: {"count": len(hits), "examples": hits[:6]} for g, hits in signals.items()}

    # G1: ad-revenue numbers
    year_ago, ninety_ago = fetched - timedelta(days=365), fetched - timedelta(days=90)
    longs_12m = [v for v in longs if to_dt(v["published_at"]) >= year_ago]
    view_seconds = sum(v["views"] * v["duration_seconds"] for v in longs_12m)
    g1 = {
        "subscribers": ch.get("subscribers"),
        "subscribers_hidden": ch.get("subscribers") is None,
        "long_videos_last_12_months": len(longs_12m),
        "long_views_last_12_months": sum(v["views"] for v in longs_12m),
        "watch_hours_estimate": {k: round(view_seconds * r / 3600) for k, r in RETENTION.items()},
        "shorts_views_last_90_days_min": sum(v["views"] for v in shorts if to_dt(v["published_at"]) >= ninety_ago),
        "thresholds": ad_thresholds(fetched),
        "fan_funding_tier": {"subscribers": 500, "watch_hours_12m": 3000, "shorts_views_90d": 3_000_000,
                             "note": "Unlocks fan funding, Creator Partnerships and Shopping, not ad revenue. Not changing in 2027."},
        "notes": [
            "Watch hours are estimated from views x length x share watched (low 20%, mid 35%, high 50%), "
            "for long videos published in the last 12 months only.",
            "Shorts views count only fetched Shorts published in the last 90 days, so they are a minimum.",
            "Qualifying is not the same as being monetized. YouTube doesn't publish monetization status.",
        ],
    }

    # F1: uploads per week, last 8 weeks
    weeks = []
    for w in range(8):
        end, start = fetched - timedelta(weeks=w), fetched - timedelta(weeks=w + 1)
        weeks.append(sum(1 for v in videos if start <= to_dt(v["published_at"]) < end))

    # B5: compare with the previous audit of this channel, if any
    previous = None
    earlier = sorted(p for p in folder.parent.glob("*/raw.json") if p.parent.name < folder.name)
    if earlier:
        prev = json.loads(earlier[-1].read_text(encoding="utf-8"))
        prev_views = {v["id"]: v["views"] for v in prev["videos"]}
        days = max((fetched - datetime.fromisoformat(prev["fetched_at"])).days, 1)
        gains = sorted(({"id": v["id"], "title": v["title"], "gained": v["views"] - prev_views[v["id"]],
                         "gained_per_day": round((v["views"] - prev_views[v["id"]]) / days, 1)}
                        for v in videos if v["id"] in prev_views), key=lambda x: -x["gained"])
        previous = {"audit_date": earlier[-1].parent.name, "days_between": days, "top_gainers": gains[:5]}

    summary = {
        "made_by": "summarise.py v0.2",
        "channel": {"handle": ch["handle"], "title": ch["title"], "subscribers": ch.get("subscribers"),
                    "created": (ch.get("created_at") or "")[:10], "has_trailer": bool(ch.get("trailer_video_id")),
                    "about_links": [{"url": u, "type": link_type(u)} for u in links_in(ch.get("description", ""))]},
        "counts": {"videos": len(videos), "long": len(longs), "shorts": len(shorts)},
        "medians": {"long": med_long, "short": med_short},
        "outliers": [{"id": p["id"], "title": p["title"], "type": p["type"], "views": p["views"]}
                     for p in per_video if p["outlier"]],
        "videos": per_video,
        "shorts_linking_long": {"count": len(shorts_linking), "of": len(shorts), "ids": shorts_linking},
        "top_links": top_links,
        "monetization_signals": signals,
        "g1": g1,
        "uploads_per_week_last_8": weeks[::-1],
        "previous": previous,
    }
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Offer pages: the two most-linked product/service links
    if not offline:
        offers = [l["url"] for l in top_links if l["type"] in ("product", "service")][:2]
        pages = [read_offer_page(u) for u in offers]
        (folder / "offer_page.json").write_text(json.dumps(pages, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarise raw.json for one audit.")
    parser.add_argument("folder", help="audits/<handle>/<date>")
    parser.add_argument("--offline", action="store_true", help="don't read offer pages")
    args = parser.parse_args()
    folder = Path(args.folder)
    if not folder.is_absolute():
        folder = KIT_ROOT / folder
    folder = folder.resolve()
    if not (folder / "raw.json").exists():
        sys.exit(f"Missing raw.json in {folder}")
    s = summarise(folder, args.offline)
    sig = ", ".join(f"{g} {v['count']}" for g, v in s["monetization_signals"].items())
    print(f"Long median {s['medians']['long']:,.0f} · Short median {s['medians']['short']:,.0f} · "
          f"{len(s['outliers'])} outliers · signals: {sig}")
    if (folder / "offer_page.json").exists():
        for p in json.loads((folder / "offer_page.json").read_text(encoding="utf-8")):
            extra = f"{p.get('members')} members, {p.get('price')}" if p.get("kind") == "skool" else p.get("note", "read")
            print(f"Offer page: {p['url']} → {extra if p['ok'] else p.get('note')}")
    out = folder / "summary.json"
    print(f"Saved: {out.relative_to(KIT_ROOT) if out.is_relative_to(KIT_ROOT) else out}")


if __name__ == "__main__":
    main()
