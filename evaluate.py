"""
evaluate.py — measure retrieval precision and latency (the numbers on a resume).

Precision@K = of the top K results, what fraction came from a video you
              marked as correct for that query.
              e.g. 4 of top 5 correct -> 0.80 (80%)

How to use
  1. Edit eval_queries.json: for each test query, list the video IDs that
     genuinely answer it. YOU decide these by hand — that is what makes the
     number honest.
  2. Run:  python evaluate.py

Rule of thumb: 20+ queries before trusting the number.
"""

import json
import statistics

import config
from search_engine import SearchEngine

K = config.TOP_K


def main():
    tests = json.loads((config.BASE_DIR / "eval_queries.json").read_text(encoding="utf-8"))
    engine = SearchEngine()
    engine.search("warm up")   # first call is slower (caches warming); don't count it

    precisions, latencies = [], []
    unlabelled = [t for t in tests if not t["relevant_video_ids"]]
    tests = [t for t in tests if t["relevant_video_ids"]]

    if unlabelled:
        print("These queries have no answers labelled yet. Their top results are")
        print("below: open them, and copy the IDs of the videos that really answer")
        print("the question into eval_queries.json.\n")
        for t in unlabelled:
            results, _ = engine.search(t["query"], K)
            print(f"? {t['query']}")
            for r in results:
                print(f"    {r['video_id']}  [{r['score']}] {r['title'][:60]} @ {r['timestamp']}")
            print()

    if not tests:
        print("No labelled queries yet — label some, then run again.")
        return

    for t in tests:
        results, ms = engine.search(t["query"], K)
        relevant = set(t["relevant_video_ids"])
        hits = sum(1 for r in results if r["video_id"] in relevant)
        p = hits / K
        precisions.append(p)
        latencies.append(ms)
        print(f"P@{K}={p:.2f}  {ms:5.0f} ms  {t['query']}")

    latencies.sort()
    p95 = latencies[int(0.95 * (len(latencies) - 1))]
    print("\n----------------------------------")
    print(f"Queries            : {len(tests)}")
    print(f"Mean precision@{K}  : {statistics.mean(precisions):.1%}")
    print(f"Median latency     : {statistics.median(latencies):.0f} ms")
    print(f"95th pct latency   : {p95:.0f} ms")


if __name__ == "__main__":
    main()
