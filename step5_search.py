"""
STEP 5 — Search from the terminal.

Run:  python step5_search.py
Type a question in plain English. Empty line to quit.
"""

from search_engine import SearchEngine


def main():
    print("Loading ...")
    engine = SearchEngine()
    print("Ready. Ask anything (empty line to quit).\n")

    while True:
        q = input("search> ").strip()
        if not q:
            break
        results, ms = engine.search(q)
        print(f"\n{len(results)} results in {ms:.0f} ms\n")
        for n, r in enumerate(results, 1):
            print(f"{n}. [{r['score']}] {r['title']}  @ {r['timestamp']}")
            print(f"   {r['url']}")
            print(f"   \"{r['text'][:160]}...\"\n")


if __name__ == "__main__":
    main()
