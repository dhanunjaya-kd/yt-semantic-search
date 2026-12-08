"""
search_engine.py — the live search, shared by the terminal search, the web app
and the evaluation script.

A search is three steps:
  1. Embed the query with the SAME model used for the chunks.
     (Different models put meanings in different places — the vectors
      would not be comparable.)
  2. Ask Chroma for the K stored vectors closest to the query vector.
  3. Return each match with its video link that jumps to the right second.
"""

import time

import chromadb
from sentence_transformers import SentenceTransformer

import config


class SearchEngine:
    def __init__(self):
        # Loading the model is slow (~2s), so do it once and reuse it.
        self.model = SentenceTransformer(config.EMBEDDING_MODEL)
        client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
        self.collection = client.get_collection(config.COLLECTION_NAME)

    def search(self, query: str, k: int = config.TOP_K) -> tuple[list[dict], float]:
        t0 = time.perf_counter()

        qvec = self.model.encode([query], normalize_embeddings=True).tolist()
        res = self.collection.query(query_embeddings=qvec, n_results=k)

        results = []
        # Chroma returns lists-of-lists (one inner list per query); we sent 1 query.
        for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            start = int(meta["start"])
            results.append({
                "title": meta["title"],
                "channel": meta["channel"],
                "video_id": meta["video_id"],
                "start": start,
                "timestamp": f"{start // 60}:{start % 60:02d}",
                "url": f"https://www.youtube.com/watch?v={meta['video_id']}&t={start}s",
                "text": doc,
                # cosine distance = 1 - cosine similarity, so flip it back:
                # 1.0 = identical meaning, ~0 = unrelated.
                "score": round(1 - dist, 3),
            })

        latency_ms = (time.perf_counter() - t0) * 1000
        return results, latency_ms
