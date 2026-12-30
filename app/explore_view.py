"""Strict vs fuzzy punctuality statistics (UC-107, D-043; the name: Nikhil, 13 Dec 2026): the
passenger builds R and sees what holds for it.

Official punctuality is published for the whole network, regions and months. Here the
passenger chooses any of line, station, time band and days, alone or combined (16 patterns;
the line and station lists narrow each other). For each step of the narrowing trail the view
shows the official-style crisp share (arrivals under 3 min late) next to our fuzzy sentence
for *on time*, shown only if it passes the H1.2 evidence check; for the full choice all four
arrival-delay words. A map (Hudec et al. 2022 put quantified sentences on maps) colours
every station by the *on time* word that holds there for the rest of the choice; clicking a
station sets it. A chosen line, and every line between two stations, is drawn as a route
through its stops (`explore.line_path`, `explore.od_paths`). Numbers come from
`assistant.explore` on the app's data window; station coordinates from the service-point
list (`data.service_points_dir`, WGS84). The HTML and map
helpers are pure and tested. Query parameters `line`, `stop`, `band`, `days` preselect the
pickers (deep links).
"""

from __future__ import annotations

import html
import math
import unicodedata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from urban_computing.assistant import explore as ex  # noqa: E402
from urban_computing.fuzzy.miner import TIME_BAND_TEXT  # noqa: E402

# The official figure the view contrasts with (cited; not a result of this study).
OFFICIAL = {
    "value": "94.1 %",
    "what": "of the national railway's passenger trains were punctual in 2025 (whole network, "
    "under 3 min late, per train)",
    "source": "https://reporting.sbb.ch/puenktlichkeit",
    "read": "13 Dec 2026",
}
TITLE = "Strict vs fuzzy punctuality statistics"
STRICT_VS_FUZZY = "Strict rule vs fuzzy words"
NAVY_RGB = [4, 55, 139]  # navy #04378B, the app's primary colour
DAY_TEXT = {"all": "All days", "weekday": "Weekdays", "monday": "Mondays", "friday": "Fridays",
            "weekend": "Weekends"}  # fmt: skip
CSS = """<style>
.xp-intro { font-size: 1.05rem; color: #4A4A4A; }
.xp-trail { border: 1px solid #DCDCDC; border-radius: 14px; overflow: hidden; background: #FFF; }
.xp-row { display: grid; grid-template-columns: minmax(170px, 1.1fr) minmax(190px, 1fr) 2.2fr;
  gap: 18px; align-items: center; padding: 14px 18px; border-top: 1px solid #ECEDEF; }
.xp-row:first-child { border-top: 0; }
.xp-row.hides { background: #FFF6E5; }
.xp-step { font-weight: 700; } .xp-n { font-size: .85rem; color: #5A5A5A; font-weight: 400; }
.xp-bar { height: 10px; border-radius: 5px; background: #ECEDEF; overflow: hidden; }
.xp-bar span { display: block; height: 100%; background: #686868; }
.xp-pct { font-size: .9rem; color: #4A4A4A; margin-top: 4px; }
.xp-sent { font-size: 1.02rem; } .xp-sent b { color: #04378B; }
.xp-truth { font-size: .82rem; color: #5A5A5A; }
.xp-flag { display: inline-block; margin-top: 4px; font-size: .8rem; font-weight: 700;
  color: #8A5300; }
.xp-small { color: #8A5300; font-size: .82rem; }
.xp-row.xp-two { grid-template-columns: minmax(170px, .5fr) 3fr; }
.xp-row.xp-od { grid-template-columns: minmax(150px, .9fr) minmax(170px, 1fr) 2fr
  minmax(120px, .7fr); }
.xp-chg { font-weight: 700; font-size: .95rem; }
@media (max-width: 700px) {
  .xp-row, .xp-row.xp-two, .xp-row.xp-od { grid-template-columns: minmax(0, 1fr); gap: 6px; }
}
</style>"""


def pct(x: float) -> str:
    """Share as a whole percentage ("69 %"); "–" if not a number."""
    return "–" if x is None or math.isnan(x) else f"{round(100 * x)} %"


def _e(text) -> str:
    return html.escape(str(text), quote=True)


def sentence_html(w: dict) -> str:
    """The word's sentence with its truth and evidence range, or why there is none."""
    if w["sentence"]:
        rng = f"{pct(w['lo'])}–{pct(w['hi'])}"
        return (f'<div class="xp-sent">{_e(w["sentence"])}</div><div class="xp-truth">truth '
                f"{w['truth']:.2f} · fuzzy share {pct(w['p_hat'])} (range {rng}) · "
                f"{w['n_runs']:,} train runs</div>")  # fmt: skip
    if w["n"] == 0:
        return '<div class="xp-sent">No measured arrivals.</div>'
    why = ("no word fits this share" if not w["valid"]
           else "not enough evidence: the range of the share is too wide")  # fmt: skip
    return (f'<div class="xp-sent">{_e(w["word_text"]).capitalize()}: {pct(w["p_hat"])} of the '
            f'arrivals</div><div class="xp-truth">No sentence: {why}.</div>')  # fmt: skip


def trail_html(vm: dict) -> str:
    """The narrowing trail: one row per step with n, the crisp bar and the on-time
    sentence; a row whose word differs from the network's is highlighted."""
    rows = []
    for row in vm["trail"]:
        share = row["crisp_punctual"]
        width = 0 if math.isnan(share) else round(100 * share, 1)
        flag = ('<div class="xp-flag">The network-wide sentence hides this.</div>'
                if row["hides"] else "")  # fmt: skip
        small = ('<div class="xp-small">Small sample: read with care.</div>'
                 if row["small"] else "")  # fmt: skip
        rows.append(
            f'<div class="xp-row{" hides" if row["hides"] else ""}">'
            f'<div><div class="xp-step">{_e(row["label"])}</div>'
            f'<div class="xp-n">{row["n"]:,} arrivals</div>{small}</div>'
            f'<div><div class="xp-bar"><span style="width:{width}%"></span></div>'
            f'<div class="xp-pct">{pct(share)} under {row["threshold"]:g} min late</div></div>'
            f"<div>{sentence_html(row['headline'])}{flag}</div></div>"
        )
    return f'<div class="xp-trail">{"".join(rows)}</div>'


def detail_html(vm: dict) -> str:
    """The full choice: one row per arrival-delay word with its sentence or measured share."""
    rows = [
        f'<div class="xp-row xp-two"><div class="xp-step">{_e(w["word_text"]).capitalize()}'
        f"</div><div>{sentence_html(w)}</div></div>"
        for w in vm["detail"]["words"]
    ]
    return f'<div class="xp-trail">{"".join(rows)}</div>'


def legend(vocab) -> str:
    """Why the bar and the sentence differ: the official rule is crisp at its threshold,
    *on time* fades out between its last two breakpoints (config/vocabulary.yaml)."""
    t = vocab.summarizers[ex.ATTRIBUTE][ex.HEADLINE_WORD]
    c, d = t.c, t.d
    return (
        f"Bar: the official rule, arrivals under {d:g} min late count fully. Sentence: our "
        f"word *on time*, which fades out from {c:g} to {d:g} min (a {(c + d) / 2:g}-minute "
        "delay is half on time), so its fuzzy share is lower than the bar. A sentence is "
        "shown only if it passes the evidence check."
    )


# map colours of the on-time words (RGB) and the fallback; text stays in ink (legend below)
WORD_RGB = {"most": (26, 107, 48), "about_half": (178, 106, 0), "few": (161, 31, 31)}
NO_WORD_RGB = (150, 150, 150)
WORD_LABEL = {"most": "most on time", "about_half": "about half on time",
              "few": "few on time"}  # fmt: skip
SWISS_VIEW = {"longitude": 8.23, "latitude": 46.82, "zoom": 6.6}
COORD_COLUMNS = {"number": "stop_id", "wgs84East": "lon", "wgs84North": "lat"}
ALL = "(all)"  # picker value for "no restriction on this part" (a None value shows no label)


def load_coords(directory: Path) -> pd.DataFrame:
    """Station coordinates (stop_id, lon, lat; WGS84) from the service-point CSV files in
    `directory` (opentransportdata.swiss service points, `;`-separated); empty if none."""
    files = sorted(Path(directory).glob("*service-point*.csv")) if Path(directory).is_dir() else []
    if not files:
        return pd.DataFrame(columns=list(COORD_COLUMNS.values()))
    frames = [pd.read_csv(fp, sep=";", usecols=list(COORD_COLUMNS), dtype={"number": str})
              for fp in files]  # fmt: skip
    out = pd.concat(frames).rename(columns=COORD_COLUMNS).dropna(subset=["lon", "lat"])
    return out.drop_duplicates("stop_id").reset_index(drop=True)


def map_points(stations: pd.DataFrame, coords: pd.DataFrame) -> pd.DataFrame:
    """Map rows for the station summaries: lon, lat, colour (RGBA), radius (m, grows with
    the number of arrivals) and a tooltip; stations without coordinates are dropped. A
    station whose sentence does not hold is grey; a small sample is drawn faint."""
    pts = stations.merge(coords, on="stop_id", how="inner")
    if pts.empty:
        return pts.assign(color=[], radius=[], tip=[])

    def colour(row) -> list[int]:
        rgb = WORD_RGB.get(row["quantifier"], NO_WORD_RGB) if row["holds"] else NO_WORD_RGB
        return [*rgb, 70 if row["small"] else 220]

    def tip(row) -> str:
        word = WORD_LABEL.get(row["quantifier"], "") if row["holds"] else "no word holds"
        return (f"{row['stop']}: {word} · {pct(row['crisp_punctual'])} under the official "
                f"threshold · {row['n']:,} arrivals")  # fmt: skip

    pts["color"] = pts.apply(colour, axis=1)
    pts["radius"] = 350.0 + 380.0 * np.log10(pts["n"].astype(float) + 1.0)
    pts["tip"] = pts.apply(tip, axis=1)
    return pts


def view_state(points: pd.DataFrame, whole: bool) -> dict:
    """Initial map view: all of Switzerland, or fitted to the stations of a narrower choice
    (e.g. one line)."""
    if whole or points.empty:
        return dict(SWISS_VIEW)
    lon0, lon1 = points["lon"].min(), points["lon"].max()
    lat0, lat1 = points["lat"].min(), points["lat"].max()
    span = max(lon1 - lon0, (lat1 - lat0) * 1.5, 0.05)
    zoom = float(np.clip(9.6 - np.log2(span / 0.25), 6.6, 11.5))
    return {"longitude": float((lon0 + lon1) / 2), "latitude": float((lat0 + lat1) / 2),
            "zoom": zoom}  # fmt: skip


def map_legend() -> str:
    """Legend of the map colours (HTML)."""
    dot = '<span style="color:rgb({},{},{})">●</span> {}'
    items = [dot.format(*rgb, WORD_LABEL[w]) for w, rgb in WORD_RGB.items()]
    items.append(dot.format(*NO_WORD_RGB, "no word passes the evidence check"))
    tail = (
        " &nbsp; · navy line: your line's route · dark ring: the three hubs · faint: little "
        "data · size: number of arrivals"
    )
    return " &nbsp; ".join(items) + tail


# chart colours per arrival-delay word, and the two crisp classes (Okabe-Ito based)
WORD_COLOR = {"on_time": "#1A6B30", "slightly_late": "#E69F00", "late": "#D55E00",
              "very_late": "#7A1F1F"}  # fmt: skip
CRISP_COLOR = {"punctual": "#1A6B30", "late": "#B0352B"}
INK, MUTED = "#212121", "#5A5A5A"


def fold(text: str) -> str:
    """Lower case without accents, for search: "Zürich HB" -> "zurich hb"."""
    plain = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in plain if not unicodedata.combining(c)).lower()


def pie_figure(sh: dict):
    """Two donuts: the official rule (punctual vs late) and our four words (fuzzy shares,
    which add up to 1), each slice labelled with its share."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.3), dpi=150)
    t = sh["threshold"]
    crisp = [("punctual", f"under {t:g} min"), ("late", f"{t:g} min or more")]
    parts = [
        (f"Strict: official {t:g}-min rule", [sh["crisp"][k] for k, _ in crisp],
         [CRISP_COLOR[k] for k, _ in crisp], [label for _, label in crisp]),
        ("Fuzzy: our four words", list(sh["fuzzy"].values()),
         [WORD_COLOR.get(w, MUTED) for w in sh["fuzzy"]],
         [ex.WORD_TEXT.get(w, w) for w in sh["fuzzy"]]),
    ]  # fmt: skip
    for ax, (title, values, colors, labels) in zip(axes, parts, strict=True):
        values = [0.0 if (v is None or math.isnan(v)) else max(0.0, v) for v in values]
        if sum(values) <= 0:
            ax.axis("off")
            continue
        ring = {"width": 0.38, "edgecolor": "white", "linewidth": 1.5}
        wedges, _ = ax.pie(values, colors=colors, startangle=90, counterclock=False,
                           wedgeprops=ring)  # fmt: skip
        ax.set_title(title, fontsize=10, color=INK, pad=6)
        ax.legend(wedges, [f"{lab} · {pct(v)}" for lab, v in zip(labels, values, strict=True)],
                  fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.02),
                  ncol=1)  # fmt: skip
        ax.set_aspect("equal")
    fig.tight_layout()
    return fig


def cluster_figure(hist: dict, vocab, threshold: float):
    """The delays of the choice: a histogram (share of arrivals per half minute, each bar in
    the colour of its strongest word) under the four membership curves, with the official
    rule's threshold as a dashed line."""
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(7.2, 3.8), dpi=150, sharex=True,
                                      gridspec_kw={"height_ratios": [1, 2.2]})  # fmt: skip
    x = np.linspace(hist["edges"][0], hist["edges"][-1], 400)
    for w, t in vocab.summarizers[ex.ATTRIBUTE].items():
        top.plot(x, t(x), color=WORD_COLOR.get(w, MUTED), linewidth=2, label=ex.WORD_TEXT.get(w, w))
    top.set_ylim(-0.05, 1.15)
    top.set_yticks([0, 1])
    top.set_ylabel("μ", fontsize=8.5)
    top.legend(fontsize=7.5, frameon=False, ncol=4, loc="upper center",
               bbox_to_anchor=(0.5, 1.42))  # fmt: skip
    share = 100.0 * hist["counts"] / max(1, hist["n"])
    widths = np.diff(hist["edges"])
    bottom.bar(hist["centres"], share, width=widths * 0.92,
               color=[WORD_COLOR.get(w, MUTED) for w in hist["words"]])  # fmt: skip
    bottom.set_ylabel("% of arrivals", fontsize=8.5)
    bottom.set_xlabel("minutes late (first bar: earlier, last bar: later)", fontsize=8.5)
    for ax in (top, bottom):
        ax.axvline(threshold, color=INK, linestyle="--", linewidth=1.2)
        ax.tick_params(labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    bottom.annotate(f"official rule: late from {threshold:g} min", (threshold, share.max() or 1),
                    textcoords="offset points", xytext=(6, -4), fontsize=8, color=INK,
                    va="top")  # fmt: skip
    fig.tight_layout()
    return fig


def chart_caption(sh: dict) -> str:
    """What the two charts show, with the shares of the current choice."""
    f = sh["fuzzy"]
    return (
        f"The official rule counts {pct(sh['crisp']['punctual'])} as punctual. Our words "
        f"split the same {sh['n']:,} arrivals into on time {pct(f.get('on_time'))}, "
        f"slightly late {pct(f.get('slightly_late'))}, late {pct(f.get('late'))} and very "
        f"late {pct(f.get('very_late'))}: the crisp rule counts slightly late trains as "
        "punctual and does not tell late from very late."
    )


MODES = {"od": "Between two stations", "explore": "Line, station, time, days"}


def station_label(name: str, count: int, unit: str = "arrivals") -> str:
    """Dropdown label of a station, with its accent-free words appended so the dropdown's
    own search finds it without accents ("bumpliz" → "Bern Bümpliz Nord · … · bern bumpliz
    nord")."""
    alias = fold(name) if fold(name) != name.lower() else ""
    return f"{name} · {count:,} {unit}" + (f" · {alias}" if alias else "")


def change_text(minutes: float) -> str:
    """Median delay change on the way, in words: "loses 0.6 min", "gains 0.8 min"."""
    if minutes is None or math.isnan(minutes):
        return "–"
    if abs(minutes) < 0.05:
        return "keeps its delay"
    return f"{'loses' if minutes > 0 else 'gains'} {abs(minutes):.1f} min"


def od_table_html(vm: dict) -> str:
    """One row per line running directly A → B: runs, the crisp bar at B, the on-time
    sentence (or the measured share) and the median delay change on the way."""
    rows = []
    for row in vm["lines"]:
        share = row["crisp_punctual"]
        width = 0 if math.isnan(share) else round(100 * share, 1)
        small = ('<div class="xp-small">Small sample: read with care.</div>'
                 if row["small"] else "")  # fmt: skip
        rows.append(
            f'<div class="xp-row xp-od"><div><div class="xp-step">{_e(row["label"])}</div>'
            f'<div class="xp-n">{row["n"]:,} runs</div>{small}</div>'
            f'<div><div class="xp-bar"><span style="width:{width}%"></span></div>'
            f'<div class="xp-pct">{pct(share)} under {row["threshold"]:g} min late at the '
            f"destination</div></div><div>{sentence_html(row['headline'])}</div>"
            f'<div class="xp-chg">{change_text(row["median_change"])}<div class="xp-truth">'
            f"on the way (median)</div></div></div>"
        )
    return f'<div class="xp-trail">{"".join(rows)}</div>'


def _param(name: str) -> str | None:
    value = st.query_params.get(name)
    return value if value else None


@st.cache_resource(show_spinner="Preparing the lines and stations…")
def _index(_data, sample: bool, n_rows: int) -> ex.Index:
    return ex.build_index(_data.arrivals, _data.config)


@st.cache_data(show_spinner=False)
def station_coords(directory: str) -> pd.DataFrame:
    """Cached `load_coords` (the service-point list does not change while the app runs)."""
    return load_coords(Path(directory))


def _coords_dir(config: dict) -> str:
    root = Path(__file__).resolve().parents[1]
    return str(root / str((config.get("data") or {}).get("service_points_dir", "")))


def _band_text(b: str | None) -> str:
    if b in (None, ALL):
        return "All day"
    return TIME_BAND_TEXT.get(b, b).removeprefix("in the ").removeprefix("at ").capitalize()


def _init_state(index: ex.Index, config: dict) -> None:
    """First run: mode and pickers start from the query parameters (deep links), if valid."""
    if st.session_state.get("xp_init"):
        return
    valid = {"xp_line": ("line", index.line_keys), "xp_stop": ("stop", index.stops),
             "xp_from": ("from", index.stops), "xp_to": ("to", index.stops),
             "xp_op": ("op", index.operators),
             "xp_band": ("band", list(config.get("time_bands", {}))),
             "xp_days": ("days", list(ex.DAYS))}  # fmt: skip
    for key, (param, options) in valid.items():
        want = _param(param)
        st.session_state[key] = want if want in options else ("all" if key == "xp_days" else ALL)
    mode = _param("mode")
    if mode not in MODES:
        mode = "explore" if (_param("line") or _param("stop")) else "od"
    st.session_state["xp_mode"] = mode
    st.session_state["xp_init"] = True


def _take_map_click() -> None:
    """A station clicked on the explore map becomes the station of R (before the pickers)."""
    event = st.session_state.get("xp_map") or {}
    objects = ((event.get("selection") or {}).get("objects") or {}).get("stations") or []
    name = objects[0].get("stop") if objects else None
    if name and name != st.session_state.get("xp_map_seen"):
        st.session_state["xp_stop"] = name
    st.session_state["xp_map_seen"] = name


def _reset() -> None:
    """Every picker back to "all" (callback of the Reset button); the mode stays."""
    st.session_state.update(xp_line=ALL, xp_stop=ALL, xp_from=ALL, xp_to=ALL, xp_op=ALL,
                            xp_band=ALL, xp_days="all")  # fmt: skip


def _part(value: str | None) -> str | None:
    return None if value in (None, ALL) else value


def _time_days(cols, config: dict) -> tuple[str | None, str]:
    ss = st.session_state
    if ss.get("xp_band") not in config.get("time_bands", {}):
        ss["xp_band"] = ALL
    band = cols[0].selectbox("Time", [ALL, *config.get("time_bands", {})], key="xp_band",
                             format_func=_band_text)  # fmt: skip
    day = cols[1].selectbox("Days", list(ex.DAYS), key="xp_days", format_func=DAY_TEXT.get)
    return _part(band), day


def _pickers(index: ex.Index, config: dict) -> ex.Restriction:
    ss = st.session_state
    lines = dict(ex.line_options(index, _part(ss.get("xp_stop"))))
    if ss.get("xp_line") not in lines:
        ss["xp_line"] = ALL
    stops = dict(ex.stop_options(index, _part(ss.get("xp_line"))))
    if ss.get("xp_stop") not in stops:
        ss["xp_stop"] = ALL
    cols = st.columns([1.4, 1.4, 1, 1])
    line = cols[0].selectbox(
        "Line", [ALL, *lines], key="xp_line",
        format_func=lambda k: "All lines" if k == ALL else f"{ex.line_label(k)} · "
        f"{lines[k]:,} arrivals",
    )  # fmt: skip
    stop = cols[1].selectbox(
        "Station", [ALL, *stops], key="xp_stop",
        format_func=lambda s: "All stations" if s == ALL else station_label(s, stops[s]),
    )  # fmt: skip
    band, day = _time_days(cols[2:], config)
    notes = []
    if _part(line):
        notes.append(f"Station list: only the {len(stops)} stations of {ex.line_label(line)}.")
    if _part(stop):
        notes.append(f"Line list: only the {len(lines)} lines that stop at {stop}.")
    if notes:
        st.caption(" ".join(notes) + " Reset shows everything again.")
    return ex.Restriction(line=_part(line), stop=_part(stop), time_band=band, days=day)


@st.cache_data(show_spinner=False)
def _destinations(_index_obj, key: tuple, origin: str) -> list[tuple[str, int]]:
    return ex.destinations(_index_obj, origin)


def _od_pickers(index: ex.Index, config: dict) -> ex.Between | None:
    ss = st.session_state
    origins = dict(ex.stop_options(index, None))
    if ss.get("xp_from") not in origins:
        ss["xp_from"] = ALL
    origin = _part(ss.get("xp_from"))
    dests = dict(_destinations(index, (index.n, len(index.stops)), origin)) if origin else {}
    if ss.get("xp_to") not in dests:
        ss["xp_to"] = ALL
    cols = st.columns([1.4, 1.4, 1, 1, 1])
    cols[0].selectbox(
        "From", [ALL, *origins], key="xp_from",
        format_func=lambda s: "Choose a station" if s == ALL else station_label(s, origins[s]),
    )  # fmt: skip
    cols[1].selectbox(
        "To", [ALL, *dests], key="xp_to", disabled=not origin,
        format_func=lambda s: "Choose a station" if s == ALL else station_label(s, dests[s],
                                                                                   "runs"),
    )  # fmt: skip
    destination = _part(ss.get("xp_to"))
    band, day = None, "all"
    operators: list[str] = []
    if origin and destination:
        base = ex.od_pairs(index, ex.Between(origin, destination))
        operators = sorted(base["operator"].unique())
    if ss.get("xp_op") not in operators:
        ss["xp_op"] = ALL
    cols[2].selectbox("Operator", [ALL, *operators], key="xp_op", disabled=not operators,
                      format_func=lambda o: "All operators" if o == ALL else o)  # fmt: skip
    band, day = _time_days(cols[3:], config)
    if not (origin and destination):
        return None
    return ex.Between(origin, destination, _part(ss.get("xp_op")), band, day)


def _deck(layers, view: dict, height: int = 480):
    import pydeck as pdk  # bundled with Streamlit

    return pdk.Deck(layers=layers, initial_view_state=pdk.ViewState(**view), map_style="light",
                    tooltip={"text": "{tip}"})  # fmt: skip


def _map(index: ex.Index, r: ex.Restriction, data) -> None:
    import pydeck as pdk  # bundled with Streamlit

    coords = station_coords(_coords_dir(data.config))
    if coords.empty:
        st.info("No station coordinates in this data (service-point list missing).")
        return
    stations = ex.station_summaries(index, r, data.vocab, data.config)
    pts = map_points(stations, coords)
    known = coords[coords["stop_id"].isin(index.stop_ids)]
    layers = [
        pdk.Layer("ScatterplotLayer", id="all", data=known, get_position=["lon", "lat"],
                  get_radius=300, radius_min_pixels=1, get_fill_color=[200, 200, 200, 160]),
        pdk.Layer("ScatterplotLayer", id="stations", data=pts, get_position=["lon", "lat"],
                  get_radius="radius", radius_min_pixels=3, radius_max_pixels=11,
                  get_fill_color="color", pickable=True, stroked=True, get_line_color=[255, 255,
                  255], line_width_min_pixels=1),
    ]  # fmt: skip
    if r.line is not None:  # the chosen line drawn through its stops (UC-107)
        route = path_rows([{"line": r.line, "stops": ex.line_path(index, r.line)}], index, coords)
        if not route.empty:
            layers.insert(1, _path_layer(route))
    if r.stop is not None:
        here = pts[pts["stop"] == r.stop]
        layers.append(pdk.Layer("ScatterplotLayer", id="chosen", data=here,
                                get_position=["lon", "lat"], get_radius="radius",
                                radius_min_pixels=10, filled=False, stroked=True,
                                get_line_color=NAVY_RGB, line_width_min_pixels=3))  # fmt: skip
    hubs = pts[pts["stop"].isin(data.config.get("connections", {}).get("hubs", []))]
    layers.append(pdk.Layer("ScatterplotLayer", id="hubs", data=hubs, get_position=["lon", "lat"],
                            get_radius="radius", radius_min_pixels=8, filled=False,
                            stroked=True, get_line_color=[33, 33, 33],
                            line_width_min_pixels=2))  # fmt: skip
    st.pydeck_chart(_deck(layers, view_state(pts, r.line is None)), on_select="rerun",
                    selection_mode="single-object", key="xp_map", height=520)  # fmt: skip
    st.markdown(f'<div class="xp-truth">{map_legend()}</div>', unsafe_allow_html=True)


def od_points(route: list[tuple[str, int]], q: ex.Between, index: ex.Index,
              coords: pd.DataFrame, word: str | None) -> pd.DataFrame:  # fmt: skip
    """Map rows of the route A → B: the stops on the way small and grey, A in blue, B in the
    colour of the on-time word that holds at B (grey if none)."""
    ids = dict(zip(index.stops, index.stop_ids, strict=True))
    rows = pd.DataFrame(route, columns=["stop", "runs"])
    rows["stop_id"] = rows["stop"].map(ids)
    pts = rows.merge(coords, on="stop_id", how="inner")
    end = WORD_RGB.get(word, NO_WORD_RGB) if word else NO_WORD_RGB

    def style(name: str) -> tuple[list[int], float, str]:
        if name == q.origin:
            return [*NAVY_RGB, 235], 1400.0, f"From: {name}"
        if name == q.destination:
            return [*end, 235], 1400.0, f"To: {name}"
        return [120, 120, 120, 200], 500.0, f"on the way: {name}"

    styled = [style(n) for n in pts["stop"]]
    pts["color"] = [c for c, _, _ in styled]
    pts["radius"] = [r for _, r, _ in styled]
    pts["tip"] = [t for _, _, t in styled]
    return pts


def path_rows(paths: list[dict], index: ex.Index, coords: pd.DataFrame) -> pd.DataFrame:
    """Rows for a pydeck PathLayer: one route per entry of `paths` ({line, stops, runs?}),
    `path` = [[lon, lat], ...] of its stops with coordinates (in order), width in metres
    (grows with runs; the layer clamps it to 3–9 px), tip. Routes with fewer than two
    placed stops are dropped."""
    ids = dict(zip(index.stops, index.stop_ids, strict=True))
    where = {r.stop_id: [float(r.lon), float(r.lat)] for r in coords.itertuples()}
    rows = []
    for p in paths:
        pts = [where[ids[s]] for s in p["stops"] if ids.get(s) in where]
        if len(pts) < 2:
            continue
        runs = p.get("runs")
        width = 120.0 + 60.0 * math.log10(1 + runs) if runs else 160.0  # metres
        tip = f"{ex.line_label(p['line'])}" + (f" · {runs:,} runs" if runs else "")
        tip += f" · {p['stops'][0]} → {p['stops'][-1]}, {len(p['stops'])} stops"
        rows.append({"path": pts, "width": width, "tip": tip})
    return pd.DataFrame(rows, columns=["path", "width", "tip"])


def _path_layer(rows: pd.DataFrame):
    import pydeck as pdk  # bundled with Streamlit

    # widths in metres with pixel limits: pydeck turns string props (width_units="pixels")
    # into accessor expressions, so only numbers are passed
    return pdk.Layer("PathLayer", id="routes", data=rows, get_path="path", get_width="width",
                     width_scale=1, width_min_pixels=3, width_max_pixels=9,
                     get_color=[*NAVY_RGB, 170], pickable=True, cap_rounded=True,
                     joint_rounded=True)  # fmt: skip


def _od_map(index: ex.Index, vm: dict, data) -> None:
    import pydeck as pdk  # bundled with Streamlit

    coords = station_coords(_coords_dir(data.config))
    if coords.empty:
        return
    q, head = vm["query"], vm["overall"]["words"][0]
    pts = od_points(ex.od_route(index, vm["pairs"]), q, index, coords,
                    head["quantifier"] if head["holds"] else None)  # fmt: skip
    if pts.empty:
        return
    routes = path_rows(ex.od_paths(index, vm["pairs"]), index, coords)
    layers = [] if routes.empty else [_path_layer(routes)]
    layers += [pdk.Layer("ScatterplotLayer", id="route", data=pts, get_position=["lon", "lat"],
                        get_radius="radius", radius_min_pixels=3, radius_max_pixels=14,
                        get_fill_color="color", pickable=True, stroked=True,
                        get_line_color=[255, 255, 255], line_width_min_pixels=1)]  # fmt: skip
    st.pydeck_chart(_deck(layers, view_state(pts, False)), height=420)
    st.markdown('<div class="xp-truth">Navy line: the route of each line between your stations '
                "· navy dot: where you get on · end point: the on-time word at your destination "
                "· grey: stops on the way</div>",
                unsafe_allow_html=True)  # fmt: skip


def _charts(sh: dict, hist: dict, vocab) -> None:
    left, right = st.columns(2)
    with left:
        fig = pie_figure(sh)
        st.pyplot(fig, width="stretch")
        plt.close(fig)
    with right:
        fig = cluster_figure(hist, vocab, sh["threshold"])
        st.pyplot(fig, width="stretch")
        plt.close(fig)
    st.caption(chart_caption(sh))


def _footer(data) -> None:
    period = data.config.get("data", {}).get("period", {})
    source = (
        "Synthetic sample data, invented arrivals"
        if data.sample
        else "Measured arrivals of all operators (opentransportdata.swiss, Ist-Daten)"
    )
    st.caption(
        f"{source}, {period.get('start', '')} – {period.get('end', '')}; station "
        f"coordinates from the service-point list. Crisp share: under "
        f"{data.config['crisp_baseline']['punctual_threshold_minutes']:g} min late, as the "
        f"official rule. Words and evidence check as in the study. How the words work: "
        f"[Fuzzy words](?view=words)."
    )


def _render_explore(index: ex.Index, data) -> None:
    _take_map_click()
    r = _pickers(index, data.config)
    st.subheader("On the map: on time at each station")
    _map(index, r, data)
    vm = ex.view_model(index, r, data.vocab, data.config)
    st.subheader("From the whole network to your choice")
    st.markdown(trail_html(vm), unsafe_allow_html=True)
    st.caption(legend(data.vocab))
    st.subheader(STRICT_VS_FUZZY)
    _charts(ex.shares(vm), ex.delay_histogram(index, r, data.vocab), data.vocab)
    if r == ex.Restriction():
        st.info("Choose a line, a station, a time or days to narrow the view.")
        return
    st.subheader("Your choice in detail")
    st.caption("Each word as a sentence, shown only if its truth reaches β and stays there "
               "over the 95 % range of the measured share (the evidence check).")  # fmt: skip
    st.markdown(detail_html(vm), unsafe_allow_html=True)
    _footer(data)


def overall_html(o: dict) -> str:
    """The one-row summary of all direct trains A → B (same columns as the line table)."""
    share = o["crisp_punctual"]
    width = 0 if math.isnan(share) else round(100 * share, 1)
    return (
        f'<div class="xp-trail"><div class="xp-row xp-od"><div><div class="xp-step">All direct '
        f'trains</div><div class="xp-n">{o["n"]:,} runs</div></div><div><div class="xp-bar">'
        f'<span style="width:{width}%"></span></div><div class="xp-pct">{pct(share)} under '
        f"{o['threshold']:g} min late at the destination</div></div><div>"
        f'{sentence_html(o["words"][0])}</div><div class="xp-chg">'
        f'{change_text(o["median_change"])}<div class="xp-truth">on the way (median)</div>'
        f"</div></div></div>"
    )


def _render_od(index: ex.Index, data) -> None:
    q = _od_pickers(index, data.config)
    if q is None:
        st.info("Choose where you get on (From) and where you get off (To). Only stations "
                "reached on the same train are offered as To.")  # fmt: skip
        return
    vm = ex.od_view_model(index, q, data.vocab, data.config)
    o = vm["overall"]
    if o["n"] == 0:
        st.info("No train ran directly between these stations with your filters.")
        return
    st.subheader(f"{q.origin} → {q.destination}")
    st.markdown(overall_html(o), unsafe_allow_html=True)
    _od_map(index, vm, data)
    st.subheader("Line by line")
    st.markdown(od_table_html(vm), unsafe_allow_html=True)
    st.caption("Runs that arrive at both stations, with measured times, in this order. A train "
               "that starts at your station has no arrival there and is not counted; cancelled "
               "trains are not counted (the Exact trip counts them as missed).")  # fmt: skip
    st.subheader(f"{STRICT_VS_FUZZY}, at your destination")
    _charts(ex.shares(vm), ex.od_histogram(vm["pairs"], data.vocab), data.vocab)
    st.subheader("All words at your destination")
    st.markdown(detail_html(vm), unsafe_allow_html=True)
    _footer(data)


def render(data) -> None:
    """The Your view page (`?view=explore`): two modes, between two stations or line /
    station / time / days."""
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(TITLE)
    st.markdown(
        f'<p class="xp-intro">Official punctuality is one number for the whole network: '
        f'<b>{OFFICIAL["value"]}</b> {OFFICIAL["what"]} (<a href="{OFFICIAL["source"]}">'
        f"source</a>, read {OFFICIAL['read']}). Here you choose: a trip between two stations, "
        f"or any of line, station, time and days.</p>",
        unsafe_allow_html=True,
    )
    index = _index(data, data.sample, len(data.arrivals))
    _init_state(index, data.config)
    top = st.columns([3, 1], vertical_alignment="bottom")
    mode = top[0].radio("What do you want to check?", list(MODES), key="xp_mode",
                        format_func=MODES.get, horizontal=True)  # fmt: skip
    top[1].button("Reset", on_click=_reset, width="stretch")
    if mode == "od":
        _render_od(index, data)
    else:
        _render_explore(index, data)
