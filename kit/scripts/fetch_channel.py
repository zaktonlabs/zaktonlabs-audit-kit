#!/usr/bin/env python3
"""Fetch public data for one YouTube channel and save it as raw.json.

Usage:
    python3 kit/scripts/fetch_channel.py @handle [--max-videos 50]

Reads YOUTUBE_API_KEY from the .env file in the kit folder.
Uses only Python's standard library, so nothing needs installing.
Quota: about 1 unit per 50 videos plus 1 for the channel (10,000 free per day).
"""

import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2]
API = "https://www.googleapis.com/youtube/v3/"


def ssl_context() -> ssl.SSLContext:
    """python.org's Python on Mac ships without root certificates until the user runs
    'Install Certificates.command'. Also trust the system's bundle so it works out of the box."""
    ctx = ssl.create_default_context()
    for bundle in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if os.path.exists(bundle):
            try:
                ctx.load_verify_locations(bundle)
            except (ssl.SSLError, OSError):
                pass
    return ctx


SSL_CTX = ssl_context()


# ---------- setup ----------

def load_api_key() -> str:
    env_file = KIT_ROOT / ".env"
    if not env_file.exists():
        sys.exit("No .env file found. Open the audit window (type 'run audit app') and add your key there.")
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("YOUTUBE_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"').strip("'")
            if key:
                return key
    sys.exit("YOUTUBE_API_KEY is empty in .env. Paste your key after the = sign.")


def normalise_handle(text: str) -> str:
    """Accept @handle, handle, or a youtube.com/@handle URL."""
    text = text.strip()
    match = re.search(r"youtube\.com/@([\w.\-]+)", text)
    if match:
        return match.group(1)
    return text.lstrip("@")


# ---------- API calls ----------

def call(endpoint: str, key: str, allow_not_found: bool = False, **params) -> dict:
    """allow_not_found: return {} on a 404 instead of stopping (e.g. a channel with no public videos)."""
    params["key"] = key
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=30, context=SSL_CTX) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as err:
        try:
            reason = json.load(err)["error"]["errors"][0].get("reason", "")
        except Exception:
            reason = ""
        if allow_not_found and err.code == 404:
            return {}
        hints = {
            "quotaExceeded": "Daily API quota used up. Try again tomorrow.",
            "keyInvalid": "The API key in .env is not valid. Check it was copied fully.",
            "accessNotConfigured": "YouTube Data API v3 is not enabled for this key's Google Cloud project.",
            "forbidden": "The API refused the request. Check the key's restrictions in Google Cloud.",
        }
        sys.exit(f"YouTube API error {err.code} ({reason or 'unknown'}). {hints.get(reason, '')}")
    except urllib.error.URLError as err:
        sys.exit(f"Could not reach YouTube: {err.reason}. Check your internet connection.")


def iso_duration_to_seconds(value: str) -> int:
    match = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return 0
    d, h, m, s = (int(x) if x else 0 for x in match.groups())
    return d * 86400 + h * 3600 + m * 60 + s


def fetch_channel(key: str, handle: str) -> dict:
    data = call("channels", key, part="snippet,statistics,brandingSettings,contentDetails",
                forHandle=handle)
    items = data.get("items", [])
    if not items:
        sys.exit(f"No channel found for @{handle}. Check the handle spelling.")
    return items[0]


def fetch_upload_ids(key: str, playlist_id: str, max_videos: int) -> list:
    ids, token = [], None
    while len(ids) < max_videos:
        params = {"part": "contentDetails", "playlistId": playlist_id,
                  "maxResults": min(50, max_videos - len(ids))}
        if token:
            params["pageToken"] = token
        # YouTube answers 404 playlistNotFound when a channel has no public videos yet.
        data = call("playlistItems", key, allow_not_found=True, **params)
        ids += [it["contentDetails"]["videoId"] for it in data.get("items", [])]
        token = data.get("nextPageToken")
        if not token:
            break
    return ids


def fetch_videos(key: str, video_ids: list) -> list:
    videos = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        data = call("videos", key, part="snippet,statistics,contentDetails", id=",".join(batch))
        for v in data.get("items", []):
            sn, st, cd = v["snippet"], v.get("statistics", {}), v["contentDetails"]
            seconds = iso_duration_to_seconds(cd.get("duration", ""))
            thumbs = sn.get("thumbnails", {})
            # "high" (480x360) is sharp enough to read thumbnail text and keeps report.html small.
            best_thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
            videos.append({
                "id": v["id"],
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "title": sn.get("title"),
                "published_at": sn.get("publishedAt"),
                "description": sn.get("description", ""),
                "tags": sn.get("tags", []),
                "duration_seconds": seconds,
                "likely_short": seconds <= 180,
                "views": int(st.get("viewCount", 0)),
                "likes": int(st["likeCount"]) if "likeCount" in st else None,
                "comments": int(st["commentCount"]) if "commentCount" in st else None,
                "has_captions": cd.get("caption") == "true",
                "thumbnail_url": best_thumb,
            })
    videos.sort(key=lambda x: x["published_at"] or "", reverse=True)
    return videos


def download(url: str, dest: Path) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=30, context=SSL_CTX) as resp:
            dest.write_bytes(resp.read())
        return True
    except Exception:
        return False


def download_images(raw: dict, out_dir: Path, max_thumbs: int = 12) -> int:
    """Save the banner and the newest long videos' thumbnails, so checks E1 and C2 can be judged."""
    img_dir = out_dir / "images"
    img_dir.mkdir(exist_ok=True)
    saved = 0
    banner = raw["channel"].get("banner_url")
    if banner:
        sized = banner if "=" in banner.rsplit("/", 1)[-1] else banner + "=w1280"
        saved += download(sized, img_dir / "banner.jpg") or download(banner, img_dir / "banner.jpg")
    longs = [v for v in raw["videos"] if not v["likely_short"] and v.get("thumbnail_url")]
    for v in longs[:max_thumbs]:
        saved += download(v["thumbnail_url"], img_dir / f"thumb_{v['id']}.jpg")
    trailer = raw["channel"].get("trailer") or {}
    if trailer.get("thumbnail_url"):
        saved += download(trailer["thumbnail_url"], img_dir / "trailer.jpg")
    return saved


# ---------- main ----------

def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch public YouTube channel data.")
    parser.add_argument("channel", help="@handle or channel URL")
    parser.add_argument("--max-videos", type=int, default=50)
    args = parser.parse_args()

    key = load_api_key()
    handle = normalise_handle(args.channel)

    print(f"Fetching @{handle} ...")
    ch = fetch_channel(key, handle)
    sn, st, br = ch["snippet"], ch.get("statistics", {}), ch.get("brandingSettings", {})
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]

    video_ids = fetch_upload_ids(key, uploads, args.max_videos)
    videos = fetch_videos(key, video_ids)

    raw = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "YouTube Data API v3 (public data)",
        "channel": {
            "id": ch["id"],
            "handle": "@" + handle,
            "url": f"https://www.youtube.com/@{handle}",
            "title": sn.get("title"),
            "description": sn.get("description", ""),
            "created_at": sn.get("publishedAt"),
            "country": sn.get("country"),
            "subscribers": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
            "total_views": int(st.get("viewCount", 0)),
            "video_count": int(st.get("videoCount", 0)),
            "keywords": br.get("channel", {}).get("keywords", ""),
            "trailer_video_id": br.get("channel", {}).get("unsubscribedTrailer"),
            "banner_url": br.get("image", {}).get("bannerExternalUrl"),
        },
        "videos": videos,
    }
    # E4: the trailer is often older than the fetched uploads, so fetch its details on its own (1 quota unit).
    tid = raw["channel"]["trailer_video_id"]
    if tid:
        found = next((v for v in videos if v["id"] == tid), None) or (fetch_videos(key, [tid]) or [None])[0]
        raw["channel"]["trailer"] = found

    out_dir = KIT_ROOT / "audits" / handle.lower() / date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "raw.json"
    out_file.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
    images = download_images(raw, out_dir)

    longs = [v for v in videos if not v["likely_short"]]
    shorts = [v for v in videos if v["likely_short"]]
    print(f"Channel: {raw['channel']['title']}  |  subscribers: {raw['channel']['subscribers']}")
    print(f"Videos fetched: {len(videos)}  (long: {len(longs)}, likely Shorts: {len(shorts)})")
    print(f"Images saved: {images}")
    print(f"Saved: {out_file.relative_to(KIT_ROOT)}")


if __name__ == "__main__":
    main()
