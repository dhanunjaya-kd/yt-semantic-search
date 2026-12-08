"""
STEP 3 — Cut each transcript into small overlapping chunks.

Input : data/transcripts/*.json
Output: data/chunks.jsonl   (one JSON object per line)

WHY chunk at all?
  An embedding squeezes a whole text into ONE vector. A 20-minute video talks
  about many things; one vector for all of it becomes a blurry average and
  matches nothing well. A 45-second piece usually covers one idea, so its
  vector is sharp — and we know exactly WHERE in the video it is.

WHY overlap?
  If an idea is split across a boundary, the overlap means some chunk still
  holds it whole.

    time ->  0s        45s       90s       135s
    chunk 1  [=========]
    chunk 2         [==========]          (starts at 35s = 45 - 10 overlap)
    chunk 3                 [==========]

Run:  python step3_chunk.py
"""

import json

import config


def chunk_snippets(snippets: list[dict]) -> list[dict]:
    """Group caption lines into ~CHUNK_SECONDS windows with OVERLAP_SECONDS overlap."""
    chunks = []
    n = len(snippets)
    i = 0
    while i < n:
        window_start = snippets[i]["start"]
        window_end = window_start + config.CHUNK_SECONDS

        # Collect every caption line that STARTS inside this window.
        j = i
        texts = []
        while j < n and snippets[j]["start"] < window_end:
            texts.append(snippets[j]["text"].replace("\n", " ").strip())
            j += 1

        last = snippets[j - 1]
        chunks.append({
            "text": " ".join(t for t in texts if t),
            "start": round(window_start, 1),
            "end": round(last["start"] + last.get("duration", 0), 1),
        })

        if j >= n:          # reached the end of the transcript
            break

        # Next window starts OVERLAP_SECONDS before this one ended.
        next_start_time = window_end - config.OVERLAP_SECONDS
        k = i + 1
        while k < n and snippets[k]["start"] < next_start_time:
            k += 1
        i = max(k, i + 1)   # always move forward at least one line

    return chunks


def main():
    # Only chunk the videos in the CURRENT list (data/videos.json). Transcripts
    # from older lists stay on disk but are left out of the index.
    wanted = {v["video_id"] for v in json.loads(config.VIDEOS_FILE.read_text(encoding="utf-8"))}
    files = sorted(f for f in config.TRANSCRIPTS_DIR.glob("*.json") if f.stem in wanted)
    total = 0
    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as out:
        for f in files:
            t = json.loads(f.read_text(encoding="utf-8"))
            for n, c in enumerate(chunk_snippets(t["snippets"])):
                if len(c["text"]) < 20:        # skip near-empty chunks ("[Music]")
                    continue
                record = {
                    "id": f"{t['video_id']}_{n}",   # unique ID per chunk
                    "video_id": t["video_id"],
                    "title": t["title"],
                    "channel": t.get("channel", ""),
                    **c,
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1
    print(f"{len(files)} transcripts -> {total} chunks -> {config.CHUNKS_FILE}")


if __name__ == "__main__":
    main()
