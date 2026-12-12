#!/usr/bin/env python3
"""Build the seminar deck as PowerPoint/Keynote file (UC-102), next to the HTML deck.

    python3 slides/build_deck.py                                   # HTML deck (GIF source)
    uv run python slides/pptx/render_gifs.py                       # animations -> media/*.gif
    uv run --with python-pptx==1.0.2 python slides/pptx/build_pptx.py   # -> seminar.pptx

python-pptx runs as a one-off `--with` requirement; nothing is added to pyproject/uv.lock.
Layout mirrors the HTML deck: its 1920 x 1080 stage maps 1:1 onto a 13.333 x 7.5 in slide
(1 px = 6350 EMU, 2 px = 1 pt). Every text run is set in Helvetica Neue (built into macOS,
so Keynote opens the file without font substitution); the theme fonts are set to it too.
Every result comes from paper/numbers.tex through slides/build_deck.py (invariant I6).
Animations are GIFs rendered from the HTML deck; Keynote plays them in the slideshow.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.util import Emu, Pt

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
IMG = ROOT / "slides" / "deck" / "img"
MEDIA = HERE / "media"
OUT = HERE / "seminar.pptx"
FONT = "Helvetica Neue"
EMU_PER_PX = 6350  # 914400 EMU per inch / 144 px per inch (1920 px = 13.333 in)

# Lyne tokens, as in slides/deck/template.html
COLOR = {
    "paper": "FFFFFF", "panel": "F6F6F6", "line": "DCDCDC", "ink": "212121",
    "ink2": "5A5A5A", "ink3": "8D8D8D", "red": "EB0000", "red125": "C60018",
    "board": "2D327D", "safe": "008233", "atrisk": "FCBB00", "risky": "C60018",
    "official": "686868",
}  # fmt: skip
# the sources linked in the slide footers (same links as the HTML deck)
SOURCES = {
    "bav": "https://www.bav.admin.ch/dam/de/sd-web/EumtSAzzCpCw/qms_rpv_bericht_bav_2025.pdf",
    "tf": "https://www.transportfocus.org.uk/publication/train-punctuality-the-passenger-perspective/",
    "otd": "https://data.opentransportdata.swiss/dataset/ist-daten-v2",
    "sbb": "https://reporting.sbb.ch/puenktlichkeit",
}

_spec = importlib.util.spec_from_file_location("build_deck", ROOT / "slides" / "build_deck.py")
assert _spec and _spec.loader
build_deck = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_deck)


def px(v: float) -> Emu:
    """Deck pixels (1920-wide stage) -> EMU."""
    return Emu(round(v * EMU_PER_PX))


class Numbers:
    """`n["HtwoonePointPct"]` -> "51%": macro values of paper/numbers.tex as plain text."""

    def __init__(self, path: Path = build_deck.NUMBERS) -> None:
        self.raw = build_deck.read_macros(path)

    def __getitem__(self, name: str) -> str:
        return build_deck.tex_to_text(self.raw[name], escape=False)


def text(slide, x, y, w, h, runs, size, color="ink", bold=False, spacing=None, name=None):
    """A text box at deck pixels; `runs` is a string or a list of (text, opts), opts from
    bold, color, italic, size (pt) and link (URL, clickable in the slideshow)."""
    box = slide.shapes.add_textbox(px(x), px(y), px(w), px(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    if spacing:
        p.line_spacing = Pt(spacing)
    for item in [runs] if isinstance(runs, str) else runs:
        s, opts = (item, {}) if isinstance(item, str) else item
        r = p.add_run()
        r.text = s
        f = r.font
        f.name = FONT
        f.size = Pt(opts.get("size", size))
        f.bold = opts.get("bold", bold)
        f.italic = opts.get("italic", False)
        f.color.rgb = RGBColor.from_string(COLOR[opts.get("color", color)])
        if opts.get("link"):
            r.hyperlink.address = opts["link"]
    return box


def hline(slide, x1, x2, y, color="line", width_px=2):
    """A hairline as a thin filled rectangle: no outline, no theme shadow (a connector picks
    up the theme's line style and renders soft in Keynote)."""
    from pptx.enum.shapes import MSO_SHAPE

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px(x1), px(y), px(x2 - x1), px(width_px))
    bar.fill.solid()
    bar.fill.fore_color.rgb = RGBColor.from_string(COLOR[color])
    bar.line.fill.background()
    bar.shadow.inherit = False
    return bar


def picture(slide, path: Path, x, y, h=None, w=None, name=None):
    size = {"height": px(h) if h else None, "width": px(w) if w else None}
    pic = slide.shapes.add_picture(str(path), px(x), px(y), **size)
    if name:
        pic.name = name
    return pic


def set_theme_fonts(prs: Presentation, face: str = FONT) -> None:
    """Theme heading and body fonts -> `face`, link colours -> grey (python-pptx has no API
    for the theme part)."""
    theme = prs.slide_masters[0].part.part_related_by(RT.THEME)
    xml = theme.blob.decode("utf-8")
    xml = re.sub(r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*(")', rf"\g<1>{face}\2", xml)
    # hyperlinks take the theme's link colours: grey like the text, not Office blue
    for tag in ("hlink", "folHlink"):
        xml = re.sub(rf"(<a:{tag}>\s*<a:srgbClr val=\")[0-9A-Fa-f]{{6}}",
                     rf"\g<1>{COLOR['ink2']}", xml)  # fmt: skip
    theme._blob = xml.encode("utf-8")


def register_notes_master(prs: Presentation) -> None:
    """Keynote fix: python-pptx adds a notes master for speaker notes but never lists it in
    presentation.xml (<p:notesMasterIdLst>). PowerPoint tolerates that, Keynote rejects the
    file as "invalid format". Also drops the template's stale `type="screen4x3"` size label."""
    from pptx.oxml.ns import qn

    pres = prs.part._element
    rid = next((rId for rId, rel in prs.part.rels.items() if rel.reltype == RT.NOTES_MASTER), None)
    if rid is not None and pres.find(qn("p:notesMasterIdLst")) is None:
        lst = pres.makeelement(qn("p:notesMasterIdLst"), {})
        lst.append(pres.makeelement(qn("p:notesMasterId"), {qn("r:id"): rid}))
        pres.insert(list(pres).index(pres.find(qn("p:sldMasterIdLst"))) + 1, lst)
    size = pres.find(qn("p:sldSz"))
    if size is not None and "type" in size.attrib:
        del size.attrib["type"]


def placed(gif: str) -> dict[str, float]:
    """Where render_gifs.py found the animation on the 1920 x 1080 HTML slide (x, y, w, h)."""
    return json.loads((MEDIA / gif).with_suffix(".json").read_text())


class _Notes(HTMLParser):
    """Speaker notes (<aside class="notes">) of each <section class="slide">, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.notes: list[str] = []
        self._in = False

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if tag == "section" and "slide" in cls.split():
            self.notes.append("")
        elif tag == "aside" and "notes" in cls.split():
            self._in = True

    def handle_endtag(self, tag):
        if tag == "aside":
            self._in = False

    def handle_data(self, data):
        if self._in:
            self.notes[-1] += data


def deck_notes(path: Path = build_deck.OUTPUT) -> list[str]:
    """Notes of the built HTML deck (numbers already filled), one string per slide."""
    parser = _Notes()
    parser.feed(path.read_text(encoding="utf-8"))
    return [re.sub(r"\s+", " ", n).strip() for n in parser.notes]


def notes(slide, text_: str) -> None:
    slide.notes_slide.notes_text_frame.text = text_


# ------------------------------------------------------------------------------- slides


def slide_title(prs: Presentation, n: Numbers, note: str) -> None:
    """0 · Title: minimal; on the right a train arrives and passengers change or leave (GIF)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 92, 1100, 40, "Seminar Urban Computing · Autumn semester 2026", 14, "ink2")
    text(s, 120, 226, 1100, 300,
         [("Can I trust my\n", {}), ("connection?", {"color": "red125"})], 68, bold=True,
         spacing=70, name="Title")  # fmt: skip
    text(s, 120, 552, 990, 120, "Fuzzy linguistic summaries as the explainable core of a "
         "Swiss public‑transport assistant", 20, "ink2", spacing=27)  # fmt: skip
    text(s, 120, 714, 1000, 48, "Nikhil Shetty · Rajeshwar Rao", 18, bold=True)
    text(s, 120, 766, 1000, 40, "Lecturer: Edy Portmann · University of Fribourg", 14, "ink2")
    r = placed("title-train.gif")
    picture(s, MEDIA / "title-train.gif", r["x"], r["y"], w=r["w"], name="Arriving train")
    hline(s, 120, 1800, 830)
    picture(s, IMG / "jmcs.png", 120, 879, h=66, name="JMCS logo")
    picture(s, IMG / "unibe.png", 1212.4, 864, h=96, name="University of Bern logo")
    picture(s, IMG / "unine.png", 1400.6, 883, h=58, name="University of Neuchâtel logo")
    picture(s, IMG / "unifr.png", 1657.3, 864, h=96, name="University of Fribourg logo")
    notes(s, note)


def slide_background(prs: Presentation, n: Numbers, note: str) -> None:
    """1 · Background and motivation: three words (30 %), "same delay, five people" looping
    (70 %), linked sources in the footer. Positions measured on the HTML slide."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Background and motivation", 14, "ink2")
    text(s, 120, 130, 1680, 90, "A punctual train can still leave people behind", 36,
         bold=True, spacing=40, name="Title")  # fmt: skip
    words = [("Punctual", "official"), ("Everyone", "board"), ("Missed", "risky")]
    for i, (word, color) in enumerate(words):
        y = 313 + 173 * i
        if i:
            hline(s, 120, 605, y)
        text(s, 120, y + 40, 485, 100, word, 42, color, bold=True, name=word)
    r = placed("journeys.gif")
    picture(s, MEDIA / "journeys.gif", r["x"], r["y"], w=r["w"], name="Same delay, five people")
    text(s, r["x"], r["y"] + r["h"] + 8, r["w"], 30, "Minutes after arrival. Walking times are "
         "illustrative; the delay is from our data.", 12, "ink3")  # fmt: skip
    hline(s, 120, 1800, 920)
    sep = ("\u2003\u2003", {})

    def link(word: str, key: str) -> tuple[str, dict]:
        return word, {"link": SOURCES[key], "color": "ink2", "bold": True}

    text(s, 120, 936, 1680, 30, [
        link("3\u2011minute rule", "bav"), (" · BAV 2026", {}), sep,
        link("Passengers’ “on time”", "tf"), (" · Transport Focus 2015", {}), sep,
        link("Delay data", "otd"),
        (" · opentransportdata.swiss, Ist\u2011Daten v2, Oct 2026", {}),
    ], 12, "ink3", name="Sources")  # fmt: skip
    notes(s, note)


def slide_problem(prs: Presentation, n: Numbers, note: str) -> None:
    """2 · Problem statement, full width: SBB's own 2025 figures (cited, slides/deck/facts.json)
    on the left, one trip as an illustration on the right (GIF). Positions from the HTML."""
    fact = build_deck.read_facts()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Problem statement", 14, "ink2")
    text(s, 120, 135, 1680, 90, "Punctual trains, late passengers", 36, bold=True, name="Title")
    for x, label, aside in ((120, "WHAT THE RAILWAY REPORTS", "SBB, 2025"),
                            (1032, "WHAT I EXPERIENCE", "illustration")):  # fmt: skip
        text(s, x, 250, 760, 30, [(label, {"bold": True}), ("   " + aside, {"color": "ink3"})],
             10, "ink2")  # fmt: skip
    stats = [
        (
            "SbbTrainPunctuality",
            "of trains punctual",
            "under 3 minutes late at their stops · whole network · all year",
        ),
        ("SbbConnectionPunctuality", "connection punctuality", "whole network · all year"),
    ]
    for i, (key, what, how) in enumerate(stats):
        y = 308 + 224 * i
        text(s, 120, y - 6, 767, 120, fact[key], 56, "official", bold=True, name=key)
        text(s, 120, y + 122, 767, 40, what, 16)
        text(s, 120, y + 167, 767, 30, how, 10.5, "ink3")
    text(s, 120, 801, 767, 30, "Averages over all trains and all connections.", 12, "ink2")
    hline(s, 960, 961, 250, width_px=578)  # the vertical rule between the sides (1 x 578 px)
    r = placed("trip.gif")
    picture(s, MEDIA / "trip.gif", r["x"], r["y"], w=r["w"], name="One trip (illustration)")
    text(
        s,
        120,
        860,
        1680,
        50,
        [
            ("PROBLEM   ", {"bold": True, "color": "risky", "size": 10}),
            ("Network averages cannot tell me whether ", {}),
            ("my", {"bold": True, "color": "board"}),
            (" connection works, or why.", {}),
        ],
        17,
    )
    hline(s, 120, 1800, 920)
    text(s, 120, 936, 1680, 30, [
        ("Punctuality 2025", {"link": SOURCES["sbb"], "color": "ink2", "bold": True}),
        (" · SBB, Zahlen & Fakten\u2003\u2003Right: an illustration, not measured.", {}),
    ], 12, "ink3", name="Sources")  # fmt: skip
    notes(s, note)


def slide_questions(prs: Presentation, n: Numbers, note: str) -> None:
    """3 · Research questions, plain: the main question and SRQ1-3 (AGENTS.md section 2)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Research questions", 14, "ink2")
    text(s, 120, 135, 1680, 90, "What we ask", 36, bold=True, name="Title")
    text(s, 120, 270, 1500, 30, "RQ", 10, "ink3", bold=True)
    text(s, 120, 306, 1500, 170, "Can fuzzy linguistic summaries be the explainable core\n"
         "of a citizen\u2011facing assistant that answers questions\nabout the reliability of "
         "Swiss public\u2011transport trips?", 20, bold=True, spacing=26)  # fmt: skip
    subs = [
        (
            "SRQ1",
            "Is the answer about my trip?",
            "Which summaries still hold for my line, station and time?",
        ),
        (
            "SRQ2",
            "At risk for whom?",
            "How often does the official 3\u2011minute rule disagree with my time to change?",
        ),
        ("SRQ3", "Can I trust the chatbot?", "Are an LLM’s claims faithful to the data?"),
    ]
    for i, (tag, question, detail) in enumerate(subs):
        x = 120 + 579 * i
        hline(s, x, x + 523, 508)
        text(s, x, 531, 523, 30, tag, 10, "ink3", bold=True)
        text(s, x, 565, 523, 50, question, 17, bold=True)
        text(s, x, 618, 523, 80, detail, 12, "ink2", spacing=16)
    notes(s, note)


SLIDES = [slide_title, slide_background, slide_problem, slide_questions]


def build(out: Path = OUT) -> Path:
    n = Numbers()
    for gif in ("title-train.gif", "journeys.gif", "trip.gif"):
        if not (MEDIA / gif).is_file():
            raise FileNotFoundError(f"{MEDIA / gif} missing: run slides/pptx/render_gifs.py")
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(1920), px(1080)
    set_theme_fonts(prs)
    note = deck_notes()
    for i, make in enumerate(SLIDES):
        make(prs, n, note[i])
    register_notes_master(prs)
    prs.core_properties.title = "Can I trust my connection?"
    prs.core_properties.author = "Nikhil Shetty, Rajeshwar Rao"
    prs.save(out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    try:
        out = build(args.out)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
