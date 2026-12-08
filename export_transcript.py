"""
export_transcript.py — get the full transcript of ANY YouTube video as PDF or Word.

This is separate from the search engine: the video does not need to be in
videos.txt or in the database. Paste any link.

Run:
    python export_transcript.py https://www.youtube.com/watch?v=aircAruvnKk
    python export_transcript.py <link> --format pdf
    python export_transcript.py <link> --format docx
Files are saved in the exports/ folder. Default: both PDF and Word.

The web page (streamlit run app.py) has the same thing in its
"Get transcript" tab.

How it works
  1. Read the video ID out of the link.
  2. Get title + channel from YouTube's public oEmbed endpoint.
  3. Fetch the captions (prefers English; falls back to any language the
     video has).
  4. Join the short caption lines into readable paragraphs of ~45 seconds,
     each starting with a [mm:ss] timestamp.
  5. Write the paragraphs into a PDF (fpdf2) and/or a Word file (python-docx).
"""

import argparse
import io
import re
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor
from fpdf import FPDF
from youtube_transcript_api import NoTranscriptFound, TranscriptsDisabled, YouTubeTranscriptApi

import config
from step1_collect_videos import extract_video_id, title_from_oembed

EXPORTS_DIR = config.BASE_DIR / "exports"
PARAGRAPH_SECONDS = 45


class TranscriptError(Exception):
    """Raised with a message that is safe to show to the user."""


# ---------------------------------------------------------------------------
# 1–3. Fetch
# ---------------------------------------------------------------------------
def fetch_transcript(link: str) -> dict:
    video_id = extract_video_id(link)
    if not video_id:
        raise TranscriptError("That doesn't look like a YouTube video link.")

    title, channel = title_from_oembed(video_id)
    api = YouTubeTranscriptApi()

    try:
        try:
            fetched = api.fetch(video_id, languages=config.LANGUAGES)
        except NoTranscriptFound:
            # None of our preferred languages — take whatever the video has.
            available = list(api.list(video_id))
            if not available:
                raise TranscriptError("This video has no captions.")
            fetched = available[0].fetch()
    except TranscriptsDisabled:
        raise TranscriptError("This video has captions turned off, so there is no transcript to export.")
    except TranscriptError:
        raise
    except Exception as e:
        name = type(e).__name__
        if name in ("IpBlocked", "RequestBlocked"):
            raise TranscriptError("YouTube is temporarily blocking requests from this connection. Try again later.")
        if name in ("VideoUnavailable", "VideoUnplayable", "InvalidVideoId"):
            raise TranscriptError("That video is unavailable (private, removed, or a wrong link).")
        raise TranscriptError(f"Could not get the transcript: {name}")

    snippets = fetched.to_raw_data()
    return {
        "video_id": video_id,
        "title": title,
        "channel": channel,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "language": fetched.language_code,
        "auto_generated": getattr(fetched, "is_generated", None),
        "paragraphs": make_paragraphs(snippets),
    }


# ---------------------------------------------------------------------------
# 4. Caption lines -> paragraphs
# ---------------------------------------------------------------------------
def fmt_time(seconds: float) -> str:
    s = int(seconds)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def make_paragraphs(snippets: list[dict]) -> list[dict]:
    """
    Caption lines are short fragments ("so what we're going to do"). Join them
    into ~PARAGRAPH_SECONDS blocks. Once a block is long enough, end it at the
    next line that finishes a sentence, so paragraphs don't stop mid-sentence.
    """
    paragraphs, current, start = [], [], None
    for sn in snippets:
        text = re.sub(r"\s+", " ", sn["text"]).strip()
        if not text:
            continue
        if start is None:
            start = sn["start"]
        current.append(text)
        long_enough = sn["start"] - start >= PARAGRAPH_SECONDS
        ends_sentence = text.endswith((".", "?", "!"))
        too_long = sn["start"] - start >= PARAGRAPH_SECONDS * 2
        if (long_enough and ends_sentence) or too_long:
            paragraphs.append({"time": fmt_time(start), "text": " ".join(current)})
            current, start = [], None
    if current:
        paragraphs.append({"time": fmt_time(start), "text": " ".join(current)})
    return paragraphs


# ---------------------------------------------------------------------------
# 5a. PDF
# ---------------------------------------------------------------------------
# PDFs need a font file that contains every character used. Try common fonts
# that cover many languages; fall back to the built-in font (English only).
FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
]


def _setup_font(pdf: FPDF) -> tuple[str, bool]:
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists():
            pdf.add_font("Body", "", regular)
            pdf.add_font("Body", "B", bold if Path(bold).exists() else regular)
            return "Body", True
    return "Helvetica", False


def _latin(text: str) -> str:
    """Built-in PDF fonts only know Latin-1 — swap common symbols, drop the rest."""
    for a, b in {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
                 "\u2013": "-", "\u2014": "-", "\u2026": "...", "\u266a": "*"}.items():
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def to_pdf(t: dict) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(18, 18, 18)
    pdf.add_page()
    font, unicode_ok = _setup_font(pdf)
    clean = (lambda s: s) if unicode_ok else _latin

    def line(text, size, style="", color=(0, 0, 0), gap=2):
        pdf.set_font(font, style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, size * 0.5, clean(text), align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    line(t["title"], 16, "B", gap=1)
    line(f"{t['channel']}  ·  {t['url']}" if unicode_ok else f"{t['channel']} - {t['url']}",
         9, color=(90, 90, 90), gap=1)
    kind = "auto-generated captions" if t["auto_generated"] else "captions"
    line(f"Language: {t['language']} ({kind})  ·  Exported {date.today():%d %b %Y}"
         if unicode_ok else f"Language: {t['language']} ({kind}) - Exported {date.today():%d %b %Y}",
         9, color=(90, 90, 90), gap=6)

    for p in t["paragraphs"]:
        line(f"[{p['time']}]", 9, "B", color=(120, 120, 120), gap=0)
        line(p["text"], 11, gap=4)

    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# 5b. Word (.docx) — handles every language, no font setup needed
# ---------------------------------------------------------------------------
def to_docx(t: dict) -> bytes:
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(t["title"], level=1)

    meta = doc.add_paragraph()
    run = meta.add_run(f"{t['channel']}  ·  {t['url']}\n")
    kind = "auto-generated captions" if t["auto_generated"] else "captions"
    run2 = meta.add_run(f"Language: {t['language']} ({kind})  ·  Exported {date.today():%d %b %Y}")
    for r in (run, run2):
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(90, 90, 90)

    for p in t["paragraphs"]:
        para = doc.add_paragraph()
        ts = para.add_run(f"[{p['time']}]  ")
        ts.bold = True
        ts.font.color.rgb = RGBColor(120, 120, 120)
        para.add_run(p["text"])

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
def safe_filename(title: str) -> str:
    """Keep letters, digits, spaces and . _ - so Windows accepts the name."""
    name = re.sub(r"[^\w .-]", "", title, flags=re.UNICODE).strip()
    name = re.sub(r"\s+", " ", name)
    return (name[:80] or "transcript").rstrip(" .")


def main():
    ap = argparse.ArgumentParser(description="Export a YouTube transcript to PDF / Word.")
    ap.add_argument("link", help="YouTube video URL or ID")
    ap.add_argument("--format", choices=["pdf", "docx", "both"], default="both")
    args = ap.parse_args()

    try:
        t = fetch_transcript(args.link)
    except TranscriptError as e:
        print(f"! {e}")
        sys.exit(1)

    EXPORTS_DIR.mkdir(exist_ok=True)
    base = EXPORTS_DIR / safe_filename(t["title"])
    words = sum(len(p["text"].split()) for p in t["paragraphs"])
    print(f"{t['title']}\n{len(t['paragraphs'])} paragraphs, {words:,} words, language {t['language']}")

    if args.format in ("pdf", "both"):
        path = base.with_suffix(".pdf")
        path.write_bytes(to_pdf(t))
        print(f"saved {path}")
    if args.format in ("docx", "both"):
        path = base.with_suffix(".docx")
        path.write_bytes(to_docx(t))
        print(f"saved {path}")


if __name__ == "__main__":
    main()
