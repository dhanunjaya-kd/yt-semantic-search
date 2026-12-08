"""
STEP 4 — Turn every chunk into a vector and store it in a vector database.

Input : data/chunks.jsonl
Output: chroma_db/   (a local folder — Chroma is a free, local vector DB)

What happens here
  1. The Sentence Transformer model reads a chunk of text and outputs
     384 numbers (a "vector"). Texts with similar MEANING get vectors that
     point in similar directions, even if they share no words.
  2. We normalise each vector to length 1, so comparing two vectors is just
     "how close are their directions" (cosine similarity).
  3. Chroma stores vector + original text + metadata (video, timestamp) and
     builds an HNSW index — a graph that makes nearest-neighbour search fast
     (that is the "ANN" in approximate nearest neighbour).

The first run downloads the model (~90 MB). After that it works offline.
Re-running this rebuilds the collection from scratch.

Run:  python step4_embed_store.py
"""

import json
import time

import chromadb
from sentence_transformers import SentenceTransformer

import config


def load_chunks() -> list[dict]:
    with open(config.CHUNKS_FILE, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main():
    chunks = load_chunks()
    print(f"Loaded {len(chunks)} chunks")

    print(f"Loading model {config.EMBEDDING_MODEL} ...")
    model = SentenceTransformer(config.EMBEDDING_MODEL)

    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    # Start fresh each run so old chunks don't pile up.
    try:
        client.delete_collection(config.COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        name=config.COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},   # measure closeness by angle
    )

    t0 = time.time()
    for s in range(0, len(chunks), config.BATCH_SIZE):
        batch = chunks[s : s + config.BATCH_SIZE]
        texts = [c["text"] for c in batch]

        # Embedding in batches is much faster than one at a time.
        vectors = model.encode(texts, normalize_embeddings=True).tolist()

        collection.add(
            ids=[c["id"] for c in batch],
            embeddings=vectors,
            documents=texts,
            metadatas=[{
                "video_id": c["video_id"],
                "title": c["title"],
                "channel": c["channel"],
                "start": c["start"],
                "end": c["end"],
            } for c in batch],
        )
        print(f"  stored {min(s + config.BATCH_SIZE, len(chunks))}/{len(chunks)}")

    print(f"Done in {time.time() - t0:.1f}s. Vectors in DB: {collection.count()}")
    print(f"Each vector has {len(vectors[0])} numbers.")


if __name__ == "__main__":
    main()
