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


def placed(gif: str) -> dict:
    """Where render_gifs.py found the animation on the 1920 x 1080 HTML slide (x, y, w, h),
    and its links (``links``: href, x, y, w, h)."""
    return json.loads((MEDIA / gif).with_suffix(".json").read_text())


def link_areas(slide, gif: str, pad: float = 6) -> int:
    """Invisible click areas over the links drawn in a GIF (a GIF itself cannot link), at the
    boxes render_gifs.py measured on the HTML slide. Returns how many were added."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.oxml.ns import qn

    links = placed(gif).get("links", [])
    for i, a in enumerate(links):
        x, y, w, h = a["x"] - pad, a["y"] - pad, a["w"] + 2 * pad, a["h"] + 2 * pad
        area = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px(x), px(y), px(w), px(h))
        area.name = f"Link {i + 1}"
        # Keynote drops the link of a shape without fill, so: white at alpha 0 (invisible)
        area.fill.solid()
        area.fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
        clr = area.fill._xPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        clr.append(clr.makeelement(qn("a:alpha"), {"val": "0"}))
        area.line.fill.background()
        area.shadow.inherit = False
        area.click_action.hyperlink.address = a["href"]
    return len(links)


class _Slides(HTMLParser):
    """Per <section class="slide">, by its data-title: the speaker notes (<aside class="notes">)
    and the references list (<ol class="reflist">) as runs of (text, link or None)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.notes: dict[str, str] = {}
        self.refs: list[list[tuple[str, str | None]]] = []
        self._title = ""
        self._in = self._in_refs = False
        self._href: str | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag == "section" and "slide" in cls:
            self._title = a.get("data-title") or ""
            self.notes[self._title] = ""
        elif tag == "aside" and "notes" in cls:
            self._in = True
        elif tag == "ol" and "reflist" in cls:
            self._in_refs = True
        elif tag == "li" and self._in_refs:
            self.refs.append([])
        elif tag == "a" and self._in_refs:
            self._href = a.get("href")

    def handle_endtag(self, tag):
        if tag == "aside":
            self._in = False
        elif tag == "ol":
            self._in_refs = False
        elif tag == "a":
            self._href = None

    def handle_data(self, data):
        if self._in:
            self.notes[self._title] += data
        elif self._in_refs and self.refs and data.strip():
            self.refs[-1].append((re.sub(r"\s+", " ", data), self._href))


class _Todos(HTMLParser):
    """TODO slides (<section class="slide s-todo">), by data-title: kicker, heading and the
    to-do items, as plain text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.slides: dict[str, dict] = {}
        self._cur: dict | None = None
        self._field: str | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag == "section":
            self._cur = None
            if "s-todo" in cls:
                self._cur = {"kicker": "", "title": "", "items": []}
                self.slides[a.get("data-title") or ""] = self._cur
        elif self._cur is not None:
            if tag == "p" and "kicker" in cls:
                self._field = "kicker"
            elif tag == "h2":
                self._field = "title"
            elif tag == "li":
                self._cur["items"].append("")
                self._field = "item"
            elif tag == "aside":
                self._field = None

    def handle_endtag(self, tag):
        if tag in ("p", "h2", "li"):
            self._field = None

    def handle_data(self, data):
        if self._cur is None or self._field is None:
            return
        if self._field == "item":
            self._cur["items"][-1] += data
        else:
            self._cur[self._field] += data + (" · " if self._field == "kicker" and data.strip()
                                              == "SRQ3" else "")  # fmt: skip


def deck_slides(path: Path = build_deck.OUTPUT) -> _Slides:
    """Notes (numbers already filled) and references of the built HTML deck."""
    parser = _Slides()
    parser.feed(path.read_text(encoding="utf-8"))
    # whitespace collapsed; counts grouped for reading as on the slides (3810367 -> 3,810,367)
    group = lambda m: f"{int(m.group()):,}"  # noqa: E731
    parser.notes = {k: re.sub(r"(?<![\d.,])\d{5,}(?![\d.,])", group, re.sub(r"\s+", " ", v)).strip()
                    for k, v in parser.notes.items()}  # fmt: skip
    return parser


def notes(slide, text_: str) -> None:
    slide.notes_slide.notes_text_frame.text = text_


# ------------------------------------------------------------------------------- slides


def slide_title(prs: Presentation, n: Numbers, note: str) -> None:
    """0 · Title: minimal; on the right a train arrives and passengers change or leave (GIF)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 92, 1100, 40, "Seminar Urban Computing · Autumn semester 2026", 14, "ink2")
    text(s, 120, 202, 1100, 300,
         [("Can I trust my\n", {}), ("connection?", {"color": "red125"})], 68, bold=True,
         spacing=70, name="Title")  # fmt: skip
    text(s, 120, 528, 990, 170, "A journey-planner feature that tells passengers\nwhether "
         "their connection is reliable, and why.\nBuilt on fuzzy linguistic summaries.", 19,
         "ink2", spacing=27)  # fmt: skip
    text(s, 120, 734, 1000, 48, "Nikhil Shetty · Rajeshwar Rao", 18, bold=True)
    text(s, 120, 784, 1000, 40, "Lecturer: Edy Portmann · University of Fribourg", 14, "ink2")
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
    text(s, 120, 306, 1500, 170, "Can fuzzy linguistic summaries tell passengers, in the "
         "journey\nplanner they use, whether their connection is reliable, and explain why?",
         20, bold=True, spacing=26)  # fmt: skip
    subs = [
        (
            "SRQ1",
            "Is the answer about my trip?",
            "Does the feature’s answer hold for my line, station and time, not just the network "
            "average?",
        ),
        (
            "SRQ2",
            "At risk for whom?",
            "How often does the feature’s verdict for my change differ from the official "
            "3\u2011minute view?",
        ),
        (
            "SRQ3",
            "Can a chatbot retell it faithfully?",
            "If a language model rewords the feature’s answer, are its claims still true to the "
            "data?",
        ),
    ]
    for i, (tag, question, detail) in enumerate(subs):  # plain rows, as in the HTML deck
        y = 456 + 125.5 * i
        hline(s, 120, 1620, y)
        text(s, 120, y + 38, 130, 30, tag, 10, "ink3", bold=True)
        text(s, 250, y + 24, 1370, 50, question, 17, bold=True)
        text(s, 250, y + 72, 1370, 40, detail, 12.5, "ink2")
    notes(s, note)


def slide_related(prs: Presentation, n: Numbers, note: str) -> None:
    """4 · Background and related work: the route map draws itself (GIF), then the claim."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Background and related work", 14, "ink2")
    text(s, 120, 135, 1680, 90, "Five lines of work meet in our feature", 36, bold=True,
         name="Title")  # fmt: skip
    r = placed("related-map.gif")
    picture(s, MEDIA / "related-map.gif", r["x"], r["y"], w=r["w"], name="Related work map")
    link_areas(s, "related-map.gif")  # each station opens its reference
    text(s, 120, 800, 1500, 90, "No work we found combines quality\u2011checked summaries, the "
         "passenger’s own\ntime to change, and a fuzzy check of chatbot claims in one "
         "journey-planner feature.", 16,
         spacing=22)  # fmt: skip
    text(s, 120, 938, 1680, 30, "Full references: backup slide at the end.", 9.5, "ink3")
    notes(s, note)


def slide_references(prs: Presentation, n: Numbers, note: str, refs=None) -> None:
    """Backup · References: the list of the HTML deck (one source), two columns, links live."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Backup", 14, "ink2")
    text(s, 120, 135, 1680, 90, "References", 36, bold=True, name="Title")
    refs = refs if refs is not None else deck_slides().refs
    half = (len(refs) + 1) // 2
    for col, chunk in enumerate((refs[:half], refs[half:])):
        box = s.shapes.add_textbox(px(120 + 864 * col), px(248), px(816), px(700))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, runs in enumerate(chunk):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(6)
            number = half * col + i + 1
            for k, (piece, link) in enumerate([(f"{number}. ", None), *runs]):
                r = p.add_run()
                r.text = piece.lstrip() if k == 1 else piece
                r.font.name, r.font.size, r.font.bold = FONT, Pt(10.5), bool(link)
                r.font.color.rgb = RGBColor.from_string(COLOR["ink" if link else "ink2"])
                if link:
                    r.hyperlink.address = link
    notes(s, note)


def slide_design(prs: Presentation, n: Numbers, note: str) -> None:
    """5 · Design: the two-lane flowchart (official 3-minute rule vs my view) as a GIF from
    the HTML deck, then the one-number claim."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Design: the fuzzy model", 14, "ink2")
    text(s, 120, 135, 1680, 90, "Two ways to judge the same connection", 36, bold=True,
         name="Title")  # fmt: skip
    r = placed("design-lanes.gif")
    picture(s, MEDIA / "design-lanes.gif", r["x"], r["y"], w=r["w"], name="Two-lane flowchart")
    text(s, 120, 756, 1680, 50, [("One number gives the verdict ", {}),
         ("and", {"bold": True, "color": "board"}),
         (" its reason, so the reason cannot contradict the verdict.", {})], 16)  # fmt: skip
    notes(s, note)


def slide_method(prs: Presentation, n: Numbers, note: str) -> None:
    """6 · Method: the data as three big numbers (macros; connections = sum of the hubs) and
    how each SRQ is tested. Positions measured on the HTML slide."""
    from pptx.enum.shapes import MSO_SHAPE

    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Method: data and study design", 14, "ink2")
    text(s, 120, 135, 1680, 90, "What we measured, and how", 36, bold=True, name="Title")
    hubs = ("ZurichHB", "Bern", "Olten")
    pairs = {h: int(n[f"Pairs{h}NPairs"]) for h in hubs}
    data = [
        (f"{int(n['IfiveArrivals']):,}", "measured arrivals, all operators, 1–28 October 2026",
         "opentransportdata.swiss, Ist-Daten v2"),
        (f"{sum(pairs.values()):,}", "observed connections at three hubs",
         f"Zürich HB {pairs['ZurichHB']:,} · Bern {pairs['Bern']:,} · Olten {pairs['Olten']:,}"),
        (f"{n['HtwooneTcellZurichHB']} · {n['HtwooneTcellBern']} · {n['HtwooneTcellOlten']} min",
         "official minimum transfer times", "from the timetable (HRDF 2026)"),
    ]  # fmt: skip
    design = [
        ("SRQ1", "Is the answer about my trip?",
         "Summaries judged on my own line, with a confidence interval over train runs"),
        ("SRQ2", "At risk for whom?",
         f"Official vs my verdict on {n['HtwooneNCells']} questions: hub, line, time band, days "
         "and buffer"),
        ("SRQ3", "Can a chatbot retell it faithfully?",
         "Apertus\u20118B, run locally, writes quantified claims; each is checked by a crisp "
         "and a fuzzy checker"),
    ]  # fmt: skip
    for x, label in ((120, "DATA"), (1008, "STUDY DESIGN")):
        text(s, x, 262, 792, 30, label, 10, "ink2", bold=True)
    for i, (big, what, src) in enumerate(data):
        y = 300 + 161 * i
        hline(s, 120, 912, y)
        text(s, 120, y + 22, 792, 60, big, 26, bold=True)
        text(s, 120, y + 84, 792, 34, what, 13)
        text(s, 120, y + 118, 792, 30, src, 10, "ink3")
    for i, (tag, question, how) in enumerate(design):
        y = (300, 433, 565)[i]
        hline(s, 1008, 1800, y)
        text(s, 1008, y + 21, 792, 26, tag, 9, "ink3", bold=True)
        text(s, 1008, y + 45, 792, 40, question, 15, bold=True)
        text(s, 1008, y + 86, 792, 60, how, 10.5, "ink2", spacing=14)
    note_box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, px(120), px(808), px(1680), px(58))
    note_box.adjustments[0] = 0.2
    note_box.fill.solid()
    note_box.fill.fore_color.rgb = RGBColor.from_string(COLOR["panel"])
    note_box.line.fill.background()
    note_box.shadow.inherit = False
    text(s, 142, 823, 1640, 30, "Hypotheses pre-registered; later revisions are labelled post "
         "hoc. No data from people: the passenger’s view is their own time to change.", 11,
         "ink2")  # fmt: skip
    notes(s, note)


def slide_limits(prs: Presentation, n: Numbers, note: str) -> None:
    """12 · Limitations and future work: four rows, limitation -> next step (positions as in
    the HTML slide; there the rows build one per click)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Limitations and future work", 14, "ink2")
    text(s, 120, 135, 1680, 90, "What we cannot claim yet, and what comes next", 36, bold=True,
         name="Title")  # fmt: skip
    text(s, 120, 266, 790, 30, "LIMITATION", 10, "ink2", bold=True)
    text(s, 1008, 266, 792, 30, "NEXT STEP", 10, "board", bold=True)
    rows = [
        ("No user study:", " answers are verifiable, not shown to be understood (D-004)",
         "Ask passengers whether “at risk” and the reasons read as meant"),
        ("Connections rebuilt", " from measured runs, at three hubs only",
         "Open data on planned connections; more stations"),
        ("Where “missed” begins", " is our choice; the grace minute was chosen after seeing "
         "the data", "Measure real changes, such as walking times between platforms"),
        ("Every train counts once:", " no passenger numbers",
         "Weight by passenger counts where they are published"),
    ]  # fmt: skip
    for i, (head, rest, step) in enumerate(rows):
        y = 302 + 125.7 * i
        hline(s, 120, 1800, y)
        for x, w, runs, color, bold in (
            (120, 790, [(head, {"bold": True, "color": "ink"}), (rest, {})], "ink2", False),
            (936, 56, "→", "ink3", False),
            (1008, 792, step, "board", True),
        ):
            box = text(s, x, y + 14, w, 98, runs, 20 if x == 936 else 14.5, color, bold=bold,
                       spacing=19)  # fmt: skip
            box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    text(s, 120, 936, 1680, 30, "Post hoc revisions are labelled; the pre-registered results are "
         "in the backup. SRQ3 uses one language model.", 10.5, "ink3")  # fmt: skip
    notes(s, note)


def slide_conclusion(prs: Presentation, n: Numbers, note: str) -> None:
    """13 · Conclusion: the feature in a journey-planner card (a still of the HTML card, whose
    values come from the app), three takeaways and the closing line (A, 13 Dec 2026)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    text(s, 120, 96, 1680, 36, "Conclusion", 14, "ink2")
    text(s, 120, 135, 1500, 140, "Will I make my change?\nNow the journey planner can answer.",
         30, bold=True, spacing=33, name="Title")  # fmt: skip
    r = placed("planner-card.gif")
    picture(s, MEDIA / "planner-card.gif", r["x"], r["y"], w=r["w"], name="Journey-planner card")
    takeaways = [
        (307, "FOR PASSENGERS", [("An honest answer about ", {}),
         ("their", {"bold": True, "color": "board"}), (" change, with a plan\u00a0B.", {})]),
        (553, "FOR OPERATORS", [("A feature for the journey planner they already run, built "
         "from open data. No new app.", {})]),
        (684, "WHY IT CAN BE TRUSTED", [("The reason is the same calculation as the verdict, so "
         "it can always be checked.", {})]),
    ]  # fmt: skip
    for i, (y, label, runs) in enumerate(takeaways):
        if i:
            hline(s, 1160, 1800, y - 17)
        text(s, 1160, y, 640, 28, label, 9, "ink2", bold=True)
        text(s, 1160, y + 28, 640, 72, runs, 13, spacing=17)
    r = placed("personas.gif")
    picture(s, MEDIA / "personas.gif", r["x"], r["y"], w=r["w"], name="The five people of slide 2")
    text(s, 120, 913, 1680, 60, [("From “the train is on time” to ", {}),
         ("“you will make your change, and here is why.”", {"color": "red125"})], 19,
         bold=True)  # fmt: skip
    notes(s, note)


def todo_slide(title: str):
    """A TODO slide from the HTML deck's <section class="slide s-todo" data-title=title>:
    kicker, heading and a dashed box of to-do items (to be designed)."""

    def make(prs: Presentation, n: Numbers, note: str) -> None:
        from pptx.enum.shapes import MSO_SHAPE

        parser = _Todos()
        parser.feed(build_deck.OUTPUT.read_text(encoding="utf-8"))
        todo = {k: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v
                for k, v in parser.slides[title].items()}  # fmt: skip
        items = [re.sub(r"\s+", " ", i).strip() for i in todo["items"]]
        s = prs.slides.add_slide(prs.slide_layouts[6])
        text(s, 120, 96, 1680, 36, todo["kicker"], 14, "ink2")
        text(s, 120, 135, 1680, 90, todo["title"], 36, bold=True, name="Title")
        box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, px(120), px(270), px(1400),
                                 px(110 + 92 * len(items)))  # fmt: skip
        box.adjustments[0] = 0.04
        box.fill.background()
        box.line.color.rgb = RGBColor.from_string(COLOR["line"])
        box.line.width = px(2)
        box.line.dash_style = 4  # MSO_LINE_DASH_STYLE.DASH
        box.shadow.inherit = False
        text(s, 160, 304, 1320, 30, "TO DO", 10, "red125", bold=True)
        tb = s.shapes.add_textbox(px(160), px(346), px(1320), px(92 * len(items)))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(7)
            r = p.add_run()
            r.text = "• " + item
            r.font.name, r.font.size = FONT, Pt(14)
            r.font.color.rgb = RGBColor.from_string(COLOR["ink2"])
        notes(s, note)

    make.__name__ = f"todo_{title.lower()}"
    return make


# (builder, data-title of the HTML slide whose notes it carries)
SLIDES = [
    (slide_title, "Title"),
    (slide_background, "Background"),
    (slide_problem, "Problem"),
    (slide_questions, "Questions"),
    (slide_related, "Related"),
    (slide_design, "Design"),
    (slide_method, "Method"),
    (todo_slide("Results"), "Results"),
    # SRQ1 and SRQ2: in the HTML deck; ported once the 13-week results replace "pending"
    (todo_slide("SRQ3"), "SRQ3"),
    (todo_slide("Evaluation"), "Evaluation"),
    (slide_limits, "Limitations"),
    (slide_conclusion, "Conclusion"),
    (todo_slide("Questions"), "Questions"),
    (slide_references, "References"),  # backup, stays last
]


def build(out: Path = OUT) -> Path:
    n = Numbers()
    gifs = ("title-train.gif", "journeys.gif", "trip.gif", "related-map.gif", "design-lanes.gif",
            "personas.gif", "planner-card.gif")  # fmt: skip
    for gif in gifs:
        if not (MEDIA / gif).is_file():
            raise FileNotFoundError(f"{MEDIA / gif} missing: run slides/pptx/render_gifs.py")
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(1920), px(1080)
    set_theme_fonts(prs)
    deck = deck_slides()
    for make, title in SLIDES:
        make(prs, n, deck.notes[title])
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
