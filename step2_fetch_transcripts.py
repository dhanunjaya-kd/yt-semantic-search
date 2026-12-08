"""
STEP 2 — Download the transcript (captions) of every video.

Input : data/videos.json
Output: data/transcripts/<video_id>.json

A transcript is a list of small "snippets" — each is one caption line:
    {"text": "so what is a neural network", "start": 12.4, "duration": 3.1}
`start` is the second in the video where that line is spoken. We keep it so
search results can jump straight to that moment.

Notes
- Already-downloaded videos are skipped, so you can stop and re-run anytime.
- Run this on YOUR laptop. YouTube often blocks cloud/server IPs.
- Videos with captions turned off are skipped (Whisper could handle those
  later, but it is slow on CPU, so it is not part of this first version).

Run:  python step2_fetch_transcripts.py
"""

import json
import time

from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
)

import config


def main():
    config.TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    videos = json.loads(config.VIDEOS_FILE.read_text(encoding="utf-8"))
    api = YouTubeTranscriptApi()

    ok = skipped = failed = 0
    for i, v in enumerate(videos, 1):
        vid = v["video_id"]
        out_path = config.TRANSCRIPTS_DIR / f"{vid}.json"
        if out_path.exists():
            skipped += 1
            continue

        try:
            # fetch() picks the first language in the list that exists.
            # It prefers human-written captions, then auto-generated ones.
            fetched = api.fetch(vid, languages=config.LANGUAGES)
            snippets = fetched.to_raw_data()     # -> list of dicts
            out_path.write_text(json.dumps({
                "video_id": vid,
                "title": v["title"],
                "channel": v.get("channel", ""),
                "language": fetched.language_code,
                "snippets": snippets,
            }, ensure_ascii=False), encoding="utf-8")
            ok += 1
            print(f"[{i}/{len(videos)}] ok    {vid}  ({len(snippets)} lines)")

        except (TranscriptsDisabled, NoTranscriptFound):
            failed += 1
            print(f"[{i}/{len(videos)}] none  {vid}  (no captions)")
        except (RequestBlocked, IpBlocked):
            print("\n! YouTube is blocking this IP. Wait a while, or run from a "
                  "home connection. Progress so far is saved.")
            break
        except Exception as e:
            failed += 1
            print(f"[{i}/{len(videos)}] error {vid}: {e}")

        time.sleep(0.5)   # be polite — fast bursts get IPs blocked

    print(f"\nDone. new={ok}  already_had={skipped}  no_transcript/error={failed}")


if __name__ == "__main__":
    main()
