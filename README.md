# YouTube Semantic Search — learning build

Search YouTube videos by **meaning**, and jump to the exact second where the answer is spoken.

Stack (all free): `youtube-transcript-api` · Sentence Transformers (`all-MiniLM-L6-v2`) · Chroma (local vector DB) · Streamlit.

```
Phase 1 (run once)   videos -> transcripts -> chunks -> embeddings -> Chroma
Phase 2 (each search) query -> embedding -> nearest vectors -> video + timestamp
```

---

## Setup (Windows, once)

```bat
cd yt-semantic-search
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

The first run of step 4 downloads the embedding model (~90 MB). After that it works offline.

---

## Run it — in this order

| # | Command | What it makes |
|---|---------|---------------|
| 1 | `python step1_collect_videos.py` | `data/videos.json`: the video list |
| 2 | `python step2_fetch_transcripts.py` | `data/transcripts/*.json`: captions with timestamps |
| 3 | `python step3_chunk.py` | `data/chunks.jsonl`: 45-second overlapping pieces |
| 4 | `python step4_embed_store.py` | `chroma_db/`: vectors + index |
| 5 | `python step5_search.py` | search in the terminal |
| 6 | `streamlit run app.py` | search web page with the video player |
| 7 | `python evaluate.py` | precision@5 and latency |

`videos.txt` is set up for **data analysis**: searches for SQL, Excel, Power BI, Tableau, pandas, statistics and interview topics, plus the Alex The Analyst channel (about 150 videos). Edit the lines to change topics, then re-run steps 1–4.

Line types in `videos.txt`:

```
https://www.youtube.com/watch?v=VIDEO_ID          one video
https://www.youtube.com/playlist?list=... | 30    a playlist (30 videos)
https://www.youtube.com/@Channel/videos | 40      a channel's latest 40
search: SQL window functions | 10                 top 10 search results
```

**Many videos from a channel:** get a free YouTube Data API key (Google Cloud Console → enable "YouTube Data API v3" → Credentials → API key), then:

```bat
set YOUTUBE_API_KEY=your_key_here
```

and put handles in `config.py` → `CHANNEL_HANDLES = ["@3blue1brown"]`.

---

## Transcript of any video (PDF / Word)

Separate from search: works for **any** YouTube video, not only the indexed ones.

```bat
python export_transcript.py https://www.youtube.com/watch?v=VIDEO_ID
python export_transcript.py <link> --format pdf
python export_transcript.py <link> --format docx
```

Files go to `exports\`. Or use the **Get transcript** tab in `streamlit run app.py`.

The file has the title, channel and link at the top, then the transcript in paragraphs, each with a `[mm:ss]` timestamp. Videos with captions turned off have no transcript to export. For Telugu or Hindi transcripts, use the Word file: it shows every language correctly.

---

## How to study it (suggested order)

1. **config.py**: every knob in one place. Read it first.
2. **step2**: open one file in `data/transcripts/` and look at the snippets (`text`, `start`, `duration`).
3. **step3**: read `chunk_snippets()` line by line. Then change `CHUNK_SECONDS` to 20 or 90, re-run steps 3–4, and compare search results.
4. **step4**: the core idea. Text → 384 numbers. Print one vector to see what it looks like.
5. **search_engine.py**: why the query must use the *same* model, and how distance turns into score.
6. **evaluate.py**: how a "78% precision" figure is actually produced, and why you label the answers by hand.

### Experiments that teach the most
- Search with words that never appear in the video ("speed up my PC" vs "slow laptop fix").
- Swap the model to `sentence-transformers/all-mpnet-base-v2` (better but slower) and compare precision.
- Set `OVERLAP_SECONDS = 0` and look for answers that get cut in half.

### Questions you should be able to answer after
- Why chunk instead of embedding the whole transcript?
- What is cosine similarity, and why normalise vectors?
- What does "approximate" mean in ANN, and what does HNSW trade away for speed?
- How did you measure precision? On how many queries?
- What would you change to scale to 1 million chunks? (Pinecone, batching, GPU)

---

## Folder layout

```
yt-semantic-search/
├── config.py
├── videos.txt
├── step1_collect_videos.py
├── step2_fetch_transcripts.py
├── step3_chunk.py
├── step4_embed_store.py
├── search_engine.py
├── step5_search.py
├── app.py
├── evaluate.py
├── eval_queries.json
├── requirements.txt
├── data/          (created when you run)
└── chroma_db/     (created when you run)
```

## Common problems
- **RequestBlocked / IpBlocked** in step 2: YouTube is rate-limiting you. Wait, then re-run. Finished videos are skipped automatically.
- **"no captions"**: that video has captions off. It is skipped.
- **Collection does not exist** in step 5: run step 4 first.
