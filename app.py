"""
app.py — web page with two tools:
  1. Search       — semantic search across the indexed videos
  2. Get transcript — paste ANY YouTube link, download its transcript as PDF / Word

Run:  streamlit run app.py
Opens in your browser at http://localhost:8501
"""

import streamlit as st

from export_transcript import TranscriptError, fetch_transcript, safe_filename, to_docx, to_pdf

st.set_page_config(page_title="YouTube Semantic Search", layout="wide")


@st.cache_resource          # load model + DB once, not on every keystroke
def get_engine():
    from search_engine import SearchEngine
    return SearchEngine()


st.title("YouTube semantic search")
tab_search, tab_transcript = st.tabs(["Search", "Get transcript"])

# ---------------------------------------------------------------------------
# Tab 1 — search the indexed videos
# ---------------------------------------------------------------------------
with tab_search:
    try:
        engine = get_engine()
    except Exception:
        engine = None
        st.info("No search index yet. Run steps 1–4 first (see README). "
                "The Get transcript tab works without it.")

    if engine:
        st.caption(f"{engine.collection.count():,} transcript chunks indexed")
        query = st.text_input("Ask in plain English", placeholder="difference between inner join and left join")
        k = st.slider("Results", 1, 20, 5)

        if query:
            results, ms = engine.search(query, k)
            st.write(f"{len(results)} results in **{ms:.0f} ms**")
            for r in results:
                with st.container(border=True):
                    left, right = st.columns([2, 3])
                    with left:
                        st.video(f"https://www.youtube.com/watch?v={r['video_id']}", start_time=r["start"])
                    with right:
                        st.markdown(f"**{r['title']}**  \n{r['channel']} · at {r['timestamp']} · score {r['score']}")
                        st.write(r["text"])
                        st.markdown(f"[Open on YouTube at {r['timestamp']}]({r['url']})")

# ---------------------------------------------------------------------------
# Tab 2 — full transcript of any video
# ---------------------------------------------------------------------------
with tab_transcript:
    st.write("Paste any YouTube video link to download its full transcript.")
    link = st.text_input("YouTube link", placeholder="https://www.youtube.com/watch?v=...")

    if st.button("Get transcript", type="primary") and link:
        with st.spinner("Fetching captions ..."):
            try:
                st.session_state["transcript"] = fetch_transcript(link)
            except TranscriptError as e:
                st.session_state.pop("transcript", None)
                st.error(str(e))

    t = st.session_state.get("transcript")
    if t:
        words = sum(len(p["text"].split()) for p in t["paragraphs"])
        st.subheader(t["title"])
        st.caption(f"{t['channel']} · {len(t['paragraphs'])} paragraphs · {words:,} words · language {t['language']}")

        name = safe_filename(t["title"])
        c1, c2, _ = st.columns([1, 1, 3])
        c1.download_button("Download PDF", to_pdf(t), f"{name}.pdf", "application/pdf")
        c2.download_button("Download Word", to_docx(t), f"{name}.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        with st.expander("Preview", expanded=True):
            for p in t["paragraphs"][:15]:
                st.markdown(f"**[{p['time']}]** {p['text']}")
            if len(t["paragraphs"]) > 15:
                st.caption(f"... and {len(t['paragraphs']) - 15} more paragraphs in the file.")
