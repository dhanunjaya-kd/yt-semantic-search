"""
config.py — every setting for the project lives here.

Change values here instead of hunting through the other files.
"""

import os
from pathlib import Path

# ---------- Folders ----------
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
TRANSCRIPTS_DIR = DATA_DIR / "transcripts"      # one JSON file per video
VIDEOS_FILE = DATA_DIR / "videos.json"          # list of videos we will index
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"         # all chunks, one per line
CHROMA_DIR = BASE_DIR / "chroma_db"             # the local vector database

# ---------- Step 1: which videos ----------
# Option A: put video URLs or IDs in videos.txt (one per line). No key needed.
VIDEOS_TXT = BASE_DIR / "videos.txt"
# Option B: give channel handles and a YouTube Data API key (free quota).
CHANNEL_HANDLES = []                 # e.g. ["@freecodecamp", "@3blue1brown"]
MAX_VIDEOS_PER_CHANNEL = 100
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

# ---------- Step 2: transcripts ----------
LANGUAGES = ["en", "en-US", "en-GB", "hi", "te"]  # tried in this order
# YouTube blocks IPs that fetch too fast. Wait this long between videos.
SECONDS_BETWEEN_VIDEOS = 2.0
# When blocked: pause this long, then try again, up to this many times.
BLOCK_PAUSE_SECONDS = 180
BLOCK_RETRIES = 3

# ---------- Step 3: chunking ----------
# Each chunk covers ~45 seconds of speech. Consecutive chunks overlap by
# ~10 seconds so a sentence cut at a boundary still appears whole in one chunk.
CHUNK_SECONDS = 45
OVERLAP_SECONDS = 10

# ---------- Step 4: embeddings ----------
# all-MiniLM-L6-v2: small (~90 MB), fast on CPU, makes 384-number vectors.
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
BATCH_SIZE = 64
COLLECTION_NAME = "youtube_chunks"

# ---------- Step 5: search ----------
TOP_K = 5
