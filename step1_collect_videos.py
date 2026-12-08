"""
STEP 1 — Decide WHICH videos to index.

Output: data/videos.json  ->  [{"video_id": "...", "title": "...", "channel": "..."}, ...]

Two sources (you can use both):
  A) videos.txt  — URLs/IDs you paste in. Titles come from YouTube's free
                   oEmbed endpoint (no API key).
  B) CHANNEL_HANDLES in config.py — pulls a channel's latest uploads with the
                   YouTube Data API (free daily quota, needs an API key).

Run:  python step1_collect_videos.py
"""

import json
import re

import requests

import config


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def extract_video_id(text: str) -> str | None:
    """Turn any common YouTube URL form (or a bare ID) into the 11-char ID."""
    text = text.strip()
    if re.fullmatch(r"[\w-]{11}", text):           # already a bare ID
        return text
    patterns = [
        r"v=([\w-]{11})",            # youtube.com/watch?v=ID
        r"youtu\.be/([\w-]{11})",    # youtu.be/ID
        r"shorts/([\w-]{11})",       # youtube.com/shorts/ID
        r"embed/([\w-]{11})",        # youtube.com/embed/ID
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1)
    return None


def title_from_oembed(video_id: str) -> tuple[str, str]:
    """oEmbed is a public endpoint that returns a video's title + channel name."""
    url = "https://www.youtube.com/oembed"
    params = {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        return data.get("title", video_id), data.get("author_name", "")
    except Exception:
        return video_id, ""   # still usable; we just won't have a nice title


# ---------------------------------------------------------------------------
# Source A: videos.txt
# ---------------------------------------------------------------------------
def videos_from_txt() -> list[dict]:
    if not config.VIDEOS_TXT.exists():
        return []
    videos = []
    for line in config.VIDEOS_TXT.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        vid = extract_video_id(line)
        if not vid:
            print(f"  ! could not read a video ID from: {line}")
            continue
        title, channel = title_from_oembed(vid)
        videos.append({"video_id": vid, "title": title, "channel": channel})
        print(f"  + {vid}  {title}")
    return videos


# ---------------------------------------------------------------------------
# Source B: channel uploads via YouTube Data API v3
# ---------------------------------------------------------------------------
API = "https://www.googleapis.com/youtube/v3"


def videos_from_channel(handle: str) -> list[dict]:
    """
    Every channel has a hidden 'uploads' playlist that lists all its videos.
    1) channels.list (forHandle) -> uploads playlist ID   (costs 1 quota unit)
    2) playlistItems.list, 50 per page                      (1 unit per page)
    """
    key = config.YOUTUBE_API_KEY
    r = requests.get(f"{API}/channels", params={
        "part": "contentDetails,snippet", "forHandle": handle, "key": key,
    }, timeout=15)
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
            "pageToken": page_token, "key": key,
        }, timeout=15)
        r.raise_for_status()
        data = r.json()
        for it in data.get("items", []):
            sn = it["snippet"]
            videos.append({
                "video_id": sn["resourceId"]["videoId"],
                "title": sn["title"],
                "channel": channel_name,
            })
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    videos = videos[: config.MAX_VIDEOS_PER_CHANNEL]
    print(f"  + {handle}: {len(videos)} videos")
    return videos


# ---------------------------------------------------------------------------
def main():
    config.DATA_DIR.mkdir(exist_ok=True)
    all_videos = []

    print("Reading videos.txt ...")
    all_videos += videos_from_txt()

    if config.CHANNEL_HANDLES:
        if not config.YOUTUBE_API_KEY:
            print("! CHANNEL_HANDLES set but YOUTUBE_API_KEY is empty — skipping channels.")
        else:
            print("Fetching channel uploads ...")
            for h in config.CHANNEL_HANDLES:
                all_videos += videos_from_channel(h)

    # Remove duplicates (same video listed twice), keep the first one.
    unique = {v["video_id"]: v for v in reversed(all_videos)}
    videos = list(reversed(list(unique.values())))

    config.VIDEOS_FILE.write_text(json.dumps(videos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(videos)} videos -> {config.VIDEOS_FILE}")


if __name__ == "__main__":
    main()
