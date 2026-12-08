"""
STEP 1 — Decide WHICH videos to index.

Output: data/videos.json  ->  [{"video_id": "...", "title": "...", "channel": "..."}, ...]

Reads videos.txt, which can hold three kinds of lines:
  1. a single video URL or ID
  2. a playlist or channel URL, e.g.  https://www.youtube.com/@AlexTheAnalyst/videos | 40
  3. a search,                    e.g.  search: SQL window functions tutorial | 10

Playlists, channels and searches are expanded with yt-dlp, which reads YouTube's
public pages — no API key needed. It only reads the LIST of videos here;
nothing is downloaded.

Optional: CHANNEL_HANDLES + YOUTUBE_API_KEY in config.py (official API route).

Run:  python step1_collect_videos.py
"""

import json
import re

import requests
from yt_dlp import YoutubeDL

import config

DEFAULT_LIMIT = 20
MIN_SECONDS = 120          # skip Shorts and tiny clips — too little speech to search


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def extract_video_id(text: str) -> str | None:
    """Turn any single-video URL form (or a bare ID) into the 11-char ID."""
    text = text.strip()
    if re.fullmatch(r"[\w-]{11}", text):
        return text
    for p in [r"v=([\w-]{11})", r"youtu\.be/([\w-]{11})", r"shorts/([\w-]{11})", r"embed/([\w-]{11})"]:
        m = re.search(p, text)
        if m:
            return m.group(1)
    return None


def title_from_oembed(video_id: str) -> tuple[str, str]:
    """oEmbed is a public endpoint that returns a video's title + channel name."""
    try:
        r = requests.get("https://www.youtube.com/oembed", params={
            "url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}, timeout=10)
        r.raise_for_status()
        d = r.json()
        return d.get("title", video_id), d.get("author_name", "")
    except Exception:
        return video_id, ""


def parse_line(line: str) -> tuple[str, int]:
    """'something | 15'  ->  ('something', 15)"""
    if "|" in line:
        target, n = line.rsplit("|", 1)
        try:
            return target.strip(), int(n.strip())
        except ValueError:
            return line.strip(), DEFAULT_LIMIT
    return line.strip(), DEFAULT_LIMIT


# ---------------------------------------------------------------------------
# yt-dlp: expand a playlist / channel / search into a list of videos
# ---------------------------------------------------------------------------
def flatten(entries):
    """Channel pages can nest lists inside lists (tabs). Walk them all."""
    for e in entries or []:
        if e is None:
            continue
        if e.get("entries"):
            yield from flatten(e["entries"])
        else:
            yield e


def expand_with_ytdlp(url: str, limit: int, fallback_channel: str = "") -> list[dict]:
    opts = {
        "extract_flat": "in_playlist",   # only list the videos, don't open each one
        "quiet": True,
        "skip_download": True,
        "ignoreerrors": True,
        # ask for extra so we still have `limit` after skipping Shorts
        "playlistend": limit * 2,
    }
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        return []

    channel = info.get("channel") or info.get("uploader") or fallback_channel
    videos = []
    for e in flatten(info.get("entries")):
        vid = e.get("id")
        if not vid or len(vid) != 11:
            continue
        dur = e.get("duration")
        if dur is not None and dur < MIN_SECONDS:
            continue
        videos.append({
            "video_id": vid,
            "title": e.get("title") or vid,
            "channel": e.get("channel") or e.get("uploader") or channel,
        })
        if len(videos) >= limit:
            break
    return videos


# ---------------------------------------------------------------------------
# Read videos.txt
# ---------------------------------------------------------------------------
def videos_from_txt() -> list[dict]:
    if not config.VIDEOS_TXT.exists():
        return []
    all_videos = []
    for raw in config.VIDEOS_TXT.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        target, limit = parse_line(line)

        # 3. search: topic
        if target.lower().startswith("search:"):
            query = target.split(":", 1)[1].strip()
            found = expand_with_ytdlp(f"ytsearch{limit * 2}:{query}", limit)
            print(f"  + search '{query}': {len(found)} videos")
            all_videos += found
            continue

        # 2. playlist or channel
        if "list=" in target or "/@" in target or "/channel/" in target or "/c/" in target:
            found = expand_with_ytdlp(target, limit)
            print(f"  + {target}: {len(found)} videos")
            all_videos += found
            continue

        # 1. single video
        vid = extract_video_id(target)
        if not vid:
            print(f"  ! could not understand line: {line}")
            continue
        title, channel = title_from_oembed(vid)
        all_videos.append({"video_id": vid, "title": title, "channel": channel})
        print(f"  + {vid}  {title}")
    return all_videos


# ---------------------------------------------------------------------------
# Optional: official YouTube Data API v3 (needs a key)
# ---------------------------------------------------------------------------
API = "https://www.googleapis.com/youtube/v3"


def videos_from_channel_api(handle: str) -> list[dict]:
    key = config.YOUTUBE_API_KEY
    r = requests.get(f"{API}/channels", params={
        "part": "contentDetails,snippet", "forHandle": handle, "key": key}, timeout=15)
    r.raise_for_status()
    items = r.json().get("items", [])
    if not items:
        print(f"  ! channel not found: {handle}")
        return []
    channel_name = items[0]["snippet"]["title"]
    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    videos, page_token = [], None
    while len(videos) < config.MAX_VIDEOS_PER_CHANNEL:
        r = requests.get(f"{API}/playlistItems", params={
            "part": "snippet", "playlistId": uploads_id, "maxResults": 50,
            "pageToken": page_token, "key": key}, timeout=15)
        r.raise_for_status()
        data = r.json()
        for it in data.get("items", []):
            sn = it["snippet"]
            videos.append({"video_id": sn["resourceId"]["videoId"],
                           "title": sn["title"], "channel": channel_name})
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return videos[: config.MAX_VIDEOS_PER_CHANNEL]


# ---------------------------------------------------------------------------
def main():
    config.DATA_DIR.mkdir(exist_ok=True)
    print("Reading videos.txt ...")
    all_videos = videos_from_txt()

    if config.CHANNEL_HANDLES and config.YOUTUBE_API_KEY:
        print("Fetching channel uploads via API ...")
        for h in config.CHANNEL_HANDLES:
            all_videos += videos_from_channel_api(h)

    # The same video can appear under two searches — keep it once.
    seen, videos = set(), []
    for v in all_videos:
        if v["video_id"] not in seen:
            seen.add(v["video_id"])
            videos.append(v)

    config.VIDEOS_FILE.write_text(json.dumps(videos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(videos)} unique videos -> {config.VIDEOS_FILE}")


if __name__ == "__main__":
    main()
