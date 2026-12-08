"""
app.py — a simple web page for the search engine.

Run:  streamlit run app.py
Opens in your browser at http://localhost:8501
"""

import streamlit as st

from search_engine import SearchEngine

st.set_page_config(page_title="YouTube Semantic Search", layout="wide")


@st.cache_resource          # load model + DB once, not on every keystroke
def get_engine():
    return SearchEngine()


engine = get_engine()

st.title("YouTube semantic search")
st.caption(f"{engine.collection.count():,} transcript chunks indexed")

query = st.text_input("Ask in plain English", placeholder="how does backpropagation work?")
k = st.slider("Results", 1, 20, 5)

if query:
    results, ms = engine.search(query, k)
    st.write(f"{len(results)} results in **{ms:.0f} ms**")

    for r in results:
        with st.container(border=True):
            left, right = st.columns([2, 3])
            with left:
                # st.video can start the player at the exact second.
                st.video(f"https://www.youtube.com/watch?v={r['video_id']}", start_time=r["start"])
            with right:
                st.markdown(f"**{r['title']}**  \n{r['channel']} · at {r['timestamp']} · score {r['score']}")
                st.write(r["text"])
                st.markdown(f"[Open on YouTube at {r['timestamp']}]({r['url']})")
