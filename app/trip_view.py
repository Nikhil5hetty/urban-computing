"""The "Exact trip" view as a journey planner (UC-091, D-036). App only.

Screen 1: a search card (From, To, travel date, depart at) and the list of connections the
timetable offers, one card per connection with its verdict on the change. Screen 2: "Will I
make this connection?" for the picked card: verdict, journey timeline with the change box,
the real change time at the hub, the late-feeder what-if, the arrival, the Why sentences and
the day table.

Everything shown comes from the planner's view models (`planner.list_view_model`,
`planner.detail_view_model`; shapes in assistant/planner.py, samples in
tests/planner_samples.py). This module only lays them out as HTML; it computes no number.
The planner (UC-090) is called through its module (`planner.search`, ...), so tests replace
it with `monkeypatch` (AGENTS.md §5.2).

Navigation state is in the query parameters, so a URL reopens the same screen:
    ?view=trip&from=Bern Bümpliz Nord&to=Zürich HB&date=2026-12-11&time=07:15&pick=<card key>
The widgets hold the edited, not yet searched values (st.session_state keys trip_from,
trip_to, trip_date, trip_time); Search copies them into the query parameters, and the
results always follow the query parameters. Earlier / Later shift `time` by one hour, a card
button sets `pick`, the back link removes it.

Layout is mobile first: plain HTML/CSS (flex-wrap, CSS grid, one column below 700 px), real
Streamlit widgets laid out with st.columns (they stack on phones), touch targets >= 44 px.
Own neutral palette, no operator branding (AGENTS.md §4.8).
"""

from __future__ import annotations

import html
import unicodedata
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from app import chrome, cluster_view
from app.data import AppData, app_config
from app.sample import EXAMPLE
from urban_computing.assistant import itinerary as itin
from urban_computing.assistant import planner
from urban_computing.assistant import render as answer_render

TZ = ZoneInfo("Europe/Zurich")
CONTAINER = "trip_planner"  # st.container key -> CSS class st-key-trip_planner

# ------------------------------------------------------------------ texts

TITLE = "Strict vs fuzzy connection"
HEADING = "Will I make my connection?"
INTRO = (
    "Search like in a journey planner. The assistant checks the change on past runs of the "
    "same trains."
)
NOT_READY_NOTE = (
    "The connection search is not available in this version of the prototype yet (UC-090)."
)
SAMPLE_NOTE = (
    "Example search with invented stations and trains, filled in for you: press Search. Any "
    "travel date works."
)
SAMPLE_FOOTER = (
    "Synthetic sample data: stations, trains and delays are invented. "
    "A student seminar prototype, not an official service."
)
NO_OFFICIAL_NOTE = (
    "The journey planner needs the official minimum transfer times; it does not answer "
    "without them."
)
NO_HUB_TRIPS_NOTE = (
    "The timetable's hub trips (hrdf_hub_trips.parquet) are not built: a day counts as not "
    "planned only when a train of your trip has no row in the data that day."
)
NO_TRACKS_NOTE = "Planned tracks are not built (hub_tracks.parquet), so no track is shown."
ENTER_STOPS_NOTE = "Enter a stop in From and in To, then press Search."
PAST_DATE_NOTE = "The travel date in the link is in the past; showing connections for today."
PICK_GONE_NOTE = "The connection in the link is not in this list; pick one below."
EMPTY_NOTE = "No connection found for this search. Try another time or day."
NO_VERDICT = "No verdict"
STOP_HELP = (
    "Type to see matching stations ({n} rail stations in the {period} data). A name the "
    "list does not show can still be typed and confirmed with Enter."
)
DAY_COLUMNS = {
    "day": "Day",
    "status": "Status",
    "slack": "Change time vs planned",
    "delay": "Arrival delay",
    "caught": "Train taken",
}


def period_text(config: dict) -> str:
    """'Sep to Dec 2026' / 'Oct 2026': the data period of `config` (D-041)."""
    period = config["data"]["period"]
    return answer_render._month(f"{period['start']}..{period['end']}")


def search_caption(hubs: list[str], period: str = "the past") -> str:
    """Caption under the search card: what the list and the verdict are based on (D-036);
    `period` as `period_text` (D-041)."""
    names = ", ".join(hubs[:-1]) + f" or {hubs[-1]}" if len(hubs) > 1 else "".join(hubs)
    return (
        f"Connections the timetable offers, as they ran on {period} days of the same kind; "
        "verdict from past runs of the same trains on the same kind of day (weekday or "
        f"weekend). Direct or one change at {names}; rail only; planned tracks."
    )


# ------------------------------------------------------------------ palette and CSS

_T = chrome.THEME  # UC-108: the app's one set of colours
PALETTE = {
    "ground": _T["ground"],
    "card": _T["card"],
    "text": _T["ink"],
    "text2": _T["ink2"],
    "text3": _T["ink3"],
    "accent": _T["navy"],
    "change": _T["tint"],
}
# verdict word -> (background, text); None = no verdict
VERDICT_STYLE: dict[str | None, tuple[str, str]] = {
    "safe": ("#E3F1E7", "#1A6B30"),
    "at_risk": ("#FCEBD7", "#8A4B00"),
    "risky": ("#F9E0E0", "#A11F1F"),
    None: ("#ECEDEF", "#4A4A4A"),
}
TONE_COLOR = {"good": "#2E7D4F", "warn": "#B26A00", "bad": "#A11F1F"}
WHAT_IF_COLOR = "#04378B"
BAR_TRACK = "#ECEDEF"

FONTS = (
    "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700"
    "&family=Space+Grotesk:wght@500;600;700&display=swap"
)
_K = f".st-key-{CONTAINER}"
CSS = f"""<style>
@import url('{FONTS}');
{_K} {{
  background: transparent; padding: 0; margin: 0 auto; color: #212121; box-sizing: border-box;
  font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}}
.tp-hero {{ background: linear-gradient(135deg, {_T["navy"]} 0%, {_T["navy_dark"]} 100%);
  color: #FFFFFF; border-radius: 16px; border-top: 4px solid {_T["amber"]};
  padding: 26px 24px 70px; }}
.tp-hero .tp-kicker {{ color: #FFFFFF; opacity: .85; font-size: .8rem; font-weight: 600;
  letter-spacing: .06em; text-transform: uppercase; margin-bottom: 4px; }}
.tp-hero .tp-h1, .tp-hero .tp-sub {{ color: #FFFFFF; }}
{_K} div.st-key-trip_search {{ margin: -66px 14px 0; width: calc(100% - 28px) !important;
  position: relative; z-index: 1;
  box-shadow: 0 2px 4px rgba(23,24,26,.06), 0 10px 28px rgba(23,24,26,.12); }}
{_K} div[class*="st-key-tripcard_"] {{ position: relative; border-left: 6px solid #8D8D8D;
  transition: box-shadow .15s ease; }}
{_K} div[class*="st-key-tripcard_"]:has(.tp-v-safe) {{ border-left-color: #2E7D4F; }}
{_K} div[class*="st-key-tripcard_"]:has(.tp-v-at_risk) {{ border-left-color: #B26A00; }}
{_K} div[class*="st-key-tripcard_"]:has(.tp-v-risky) {{ border-left-color: #A11F1F; }}
{_K} [class*="st-key-tripcard_"]:hover {{
  box-shadow: 0 2px 4px rgba(23,24,26,.08), 0 10px 24px rgba(23,24,26,.12); }}
{_K} [class*="st-key-tripcard_"]:has(button:focus-visible) {{
  outline: 3px solid #04378B; outline-offset: 2px; }}
{_K} [class*="st-key-trip_pick_"] {{ position: absolute; inset: 0; z-index: 2; margin: 0; }}
{_K} [class*="st-key-trip_pick_"] div, {_K} [class*="st-key-trip_pick_"] button {{
  width: 100%; height: 100%; }}
{_K} [class*="st-key-trip_pick_"] button {{ opacity: 0; cursor: pointer; }}
.tp-chev {{ position: absolute; right: 16px; top: 50%; transform: translateY(-50%);
  font-size: 1.8rem; color: #5A5A5A; line-height: 1; }}
{_K} [data-testid="stWidgetLabel"] p, {_K} label {{ color: #212121 !important; font-weight: 500; }}
{_K} [data-testid="stCaptionContainer"], {_K} [data-testid="stCaptionContainer"] * {{
  color: #4A4A4A !important; opacity: 1 !important; }}
{_K} [data-testid="stDateInput"] div, {_K} [data-testid="stTimeInput"] div,
{_K} [data-testid="stTextInput"] div {{
  background-color: #FFFFFF !important; color: #212121 !important; }}
{_K} [data-testid="stMarkdownContainer"] {{ color: #212121; }}
{_K} .stButton button {{ min-height: 44px; border-radius: 10px; }}
{_K} .stButton button p {{ font-weight: 600; font-size: 1rem; }}
{_K} [data-testid="stBaseButton-secondary"] {{
  background: #FFFFFF; border: 1.5px solid #C4C8CE;
}}
{_K} [data-testid="stBaseButton-secondary"], {_K} [data-testid="stBaseButton-secondary"] p {{
  color: #212121 !important; }}
{_K} [data-testid="stBaseButton-secondary"]:hover {{ border-color: #04378B; }}
{_K} [data-testid="stBaseButton-primary"] {{ background: #04378B; border-color: #04378B; }}
{_K} [data-testid="stBaseButton-primary"], {_K} [data-testid="stBaseButton-primary"] p {{
  color: #FFFFFF !important; }}
{_K} [data-testid="stBaseButton-tertiary"] {{ padding-left: 0; }}
{_K} [data-testid="stBaseButton-tertiary"], {_K} [data-testid="stBaseButton-tertiary"] p {{
  color: #04378B !important; }}
{_K} [data-baseweb="input"], {_K} [data-baseweb="base-input"], {_K} input {{
  background-color: #FFFFFF !important; color: #212121 !important;
  -webkit-text-fill-color: #212121; border-color: #C4C8CE !important; }}
{_K} input {{ min-height: 44px; }}
{_K} input::placeholder {{ color: #5A5A5A !important; -webkit-text-fill-color: #5A5A5A; }}
{_K} [data-baseweb="input"] svg {{ fill: #4A4A4A; color: #4A4A4A; }}
{_K} .st-key-trip_earlier button, {_K} .st-key-trip_later button {{
  border: 1.5px dashed #C4C8CE; background: transparent; }}
{_K} .st-key-trip_earlier button p, {_K} .st-key-trip_later button p {{
  color: #04378B !important; }}
{_K} .st-key-trip_search, {_K} [class*="st-key-tripcard_"], {_K} .st-key-trip_why,
{_K} [data-testid="stExpander"] {{
  background: #FFFFFF; border-radius: 14px; border: 1px solid #DCDCDC;
  box-shadow: 0 1px 2px rgba(23,24,26,.05), 0 4px 14px rgba(23,24,26,.05);
}}
{_K} .st-key-trip_search, {_K} [class*="st-key-tripcard_"], {_K} .st-key-trip_why {{
  padding: 16px 18px;
}}
{_K} [data-testid="stExpander"] details {{ border: 0; }}
{_K} [data-testid="stExpander"] summary {{ color: #212121; min-height: 44px; }}
.tp {{
  font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  color: #212121; line-height: 1.45; overflow-wrap: anywhere;
}}
.tp * {{ box-sizing: border-box; }}
.tp-h1, .tp-h2, .tp-h3, .tp-time {{ font-family: "Space Grotesk", Inter, sans-serif; }}
.tp-h1 {{ font-size: 2.1rem; font-weight: 700; letter-spacing: -0.01em; line-height: 1.15; }}
.tp-h2 {{ font-size: 1.35rem; font-weight: 600; line-height: 1.25; }}
.tp-h3 {{ font-size: 1.05rem; font-weight: 600; line-height: 1.3; margin-bottom: 2px; }}
.tp-sub {{ color: #4A4A4A; font-size: .95rem; margin-top: 4px; }}
.tp-note {{ color: #5A5A5A; font-size: .85rem; margin-top: 10px; }}
.tp-footer {{ color: #5A5A5A; font-size: .8rem; border-top: 1px solid #DCDCDC;
  padding-top: 12px; margin-top: 8px; }}
.tp-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden;
  clip: rect(0 0 0 0); white-space: nowrap; }}
.tp-chip {{ display: inline-block; font-weight: 700; font-size: .8rem; line-height: 1;
  padding: 4px 7px; border-radius: 6px; border: 1.5px solid #212121; white-space: nowrap; }}
.tp-chip-regional {{ background: #FFFFFF; color: #212121; }}
.tp-chip-long {{ background: #212121; color: #FFFFFF; }}
.tp-sep {{ color: #5A5A5A; margin: 0 4px; }}
.tp-verdict {{ display: inline-block; font-weight: 700; font-size: .9rem; line-height: 1.2;
  padding: 6px 14px; border-radius: 999px; white-space: nowrap; margin: 2px 0; }}
.tp-verdict-big {{ font-size: 1.15rem; padding: 8px 16px; }}
.tp-conn {{ padding-right: 28px; padding-bottom: 14px; }}
.tp-conn-lines {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }}
.tp-conn-top {{ display: flex; justify-content: space-between; align-items: center;
  gap: 6px 16px; flex-wrap: wrap; margin-top: 8px; }}
.tp-conn-times {{ display: flex; align-items: center; gap: 12px; flex: 1 1 280px;
  max-width: 520px; min-width: 0; padding-bottom: 12px; }}
.tp-time {{ font-size: 1.65rem; font-weight: 600; font-variant-numeric: tabular-nums;
  line-height: 1.1; }}
.tp-time-line {{ flex: 1 1 auto; min-width: 24px; height: 3px; background: #212121;
  border-radius: 2px; position: relative; }}
.tp-time-line::before, .tp-time-line::after {{ content: ""; position: absolute; top: 50%;
  width: 9px; height: 9px; border-radius: 50%; background: #212121;
  transform: translateY(-50%); }}
.tp-time-line::before {{ left: -2px; }}
.tp-time-line::after {{ right: -2px; }}
.tp-xdot {{ position: absolute; left: 50%; top: 50%; width: 11px; height: 11px;
  border-radius: 50%; background: #FFFFFF; border: 3px solid #212121;
  transform: translate(-50%, -50%); z-index: 1; }}
.tp-time-line.tp-split {{ background: transparent; }}
.tp-leg {{ position: absolute; top: 0; height: 3px; background: #212121; border-radius: 2px; }}
.tp-gap {{ position: absolute; top: 0; height: 3px;
  background: repeating-linear-gradient(90deg, #8D8D8D 0 3px, transparent 3px 6px); }}
.tp-xname {{ position: absolute; top: 9px; transform: translateX(-50%); font-size: .75rem;
  color: #4A4A4A; white-space: nowrap; line-height: 1.2; }}
.tp-conn-verdict {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px;
  margin-top: 12px; padding-top: 12px; border-top: 1px solid #ECEDEF; }}
.tp-vcap {{ color: #4A4A4A; font-size: .88rem; flex: 1 1 240px; min-width: 0; }}
.tp-side {{ color: #4A4A4A; font-size: .75rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: .04em; min-width: 3.6em; }}
.tp-strict {{ margin-top: 4px; }}
.tp-dur {{ color: #212121; font-size: .95rem; font-weight: 600; white-space: nowrap;
  font-variant-numeric: tabular-nums; }}
.tp-conn-change {{ color: #4A4A4A; font-size: .9rem; margin-top: 8px; }}
.tp-card {{ background: #FFFFFF; border-radius: 14px; border: 1px solid #DCDCDC;
  box-shadow: 0 1px 2px rgba(23,24,26,.05), 0 4px 14px rgba(23,24,26,.05);
  padding: 16px 18px; min-width: 0; }}
.tp-detail {{ display: flex; flex-direction: column; gap: 16px; margin-bottom: 12px; }}
.tp-verdict-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; }}
.tp-vhead {{ font-size: 1.05rem; font-weight: 600; flex: 1 1 220px; min-width: 0; }}
.tp-planb {{ margin-top: 12px; color: #212121; font-size: .95rem; }}
.tp-tag {{ display: inline-block; font-weight: 700; font-size: .75rem; letter-spacing: .02em;
  text-transform: uppercase; color: #04378B; margin-right: 6px; }}
.tp-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px;
  align-items: start; }}
.tp-grid-one {{ grid-template-columns: minmax(0, 1fr); }}
.tp-col {{ display: flex; flex-direction: column; gap: 16px; min-width: 0; }}
.tp-tl {{ margin-top: 12px; }}
.tp-tl-row {{ display: grid; grid-template-columns: 3.3rem 1.4rem minmax(0, 1fr);
  column-gap: 8px; }}
.tp-tl-time {{ font-weight: 600; font-variant-numeric: tabular-nums; padding-top: 1px; }}
.tp-tl-rail {{ position: relative; }}
.tp-tl-rail::before {{ content: ""; position: absolute; left: 50%; top: 0; bottom: 0;
  border-left: 3px solid #212121; transform: translateX(-50%); }}
.tp-tl-start .tp-tl-rail::before {{ top: .7rem; }}
.tp-tl-end .tp-tl-rail::before {{ bottom: auto; height: .7rem; }}
.tp-tl-walk .tp-tl-rail::before {{ border-left: 3px dotted #8D8D8D; }}
.tp-dot {{ position: absolute; left: 50%; top: .3rem; width: .8rem; height: .8rem;
  border-radius: 50%; background: #FFFFFF; border: 3px solid #212121;
  transform: translateX(-50%); }}
.tp-tl-body {{ padding-bottom: 16px; min-width: 0; }}
.tp-tl-end .tp-tl-body {{ padding-bottom: 0; }}
.tp-tl-stop {{ font-weight: 600; }}
.tp-tl-detail {{ color: #4A4A4A; font-size: .9rem; margin-top: 3px; display: flex;
  flex-wrap: wrap; align-items: center; gap: 6px; }}
.tp-change {{ background: #EAF0FA; border-radius: 10px; padding: 10px 12px;
  border-left: 4px solid #04378B; }}
.tp-change-title {{ font-weight: 700; color: #212121; }}
.tp-change-said {{ font-weight: 600; color: #212121; font-size: 1rem; margin-top: 4px; }}
.tp-change-planb {{ color: #4A4A4A; font-size: .85rem; margin-top: 6px; }}
.tp-change-safe {{ border-left-color: #2E7D4F; }}
.tp-change-at_risk {{ border-left-color: #B26A00; }}
.tp-change-risky {{ border-left-color: #A11F1F; }}
.tp-head-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 10px 16px; }}
.tp-head-text {{ flex: 1 1 280px; min-width: 0; }}
.tp-know {{ margin: 8px 0 4px; }}
.tp-change-text {{ color: #212121; font-size: .9rem; margin-top: 2px; }}
.tp-bars {{ display: flex; flex-direction: column; gap: 12px; margin-top: 12px; }}
.tp-bar-text {{ display: flex; justify-content: space-between; align-items: baseline;
  gap: 4px 12px; flex-wrap: wrap; font-size: .9rem; }}
.tp-count {{ font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; }}
.tp-bar-track {{ background: #ECEDEF; border-radius: 6px; height: 10px; margin-top: 5px;
  overflow: hidden; }}
.tp-bar-fill {{ height: 10px; border-radius: 6px; }}
.tp-vnote {{ color: #4A4A4A; font-size: .85rem; margin-top: 8px; }}
.tp-wi {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: .9rem;
  font-variant-numeric: tabular-nums; }}
.tp-wi th {{ text-align: left; font-weight: 600; color: #4A4A4A; font-size: .8rem;
  padding: 0 6px 6px 0; vertical-align: bottom; }}
.tp-wi tbody th {{ font-weight: 400; color: #212121; font-size: .9rem; padding: 6px 6px 6px 0;
  border-top: 1px solid #ECEDEF; vertical-align: top; }}
.tp-wi td {{ padding: 6px 6px 6px 0; border-top: 1px solid #ECEDEF; vertical-align: top; }}
.tp-wi td.tp-wi-n {{ white-space: nowrap; }}
.tp-wi .tp-bar-track {{ min-width: 48px; }}
.tp table.tp-wi, .tp table.tp-wi th, .tp table.tp-wi td {{ border: 0; background: none; }}
.tp table.tp-wi tbody th, .tp table.tp-wi tbody td {{ border-top: 1px solid #ECEDEF; }}
.tp-card.tp-v-safe {{ border-left: 5px solid #2E7D4F; }}
.tp-card.tp-v-at_risk {{ border-left: 5px solid #B26A00; }}
.tp-card.tp-v-risky {{ border-left: 5px solid #A11F1F; }}
@media (max-width: 700px) {{
  .tp-hero {{ padding: 18px 16px 62px; border-radius: 14px; }}
  {_K} div.st-key-trip_search {{ margin: -54px 6px 0; width: calc(100% - 12px) !important; }}
  .tp-conn {{ padding-right: 18px; }}
  .tp-chev {{ right: 8px; }}
  {_K} .st-key-trip_search, {_K} [class*="st-key-tripcard_"], {_K} .st-key-trip_why {{
    padding: 12px; }}
  .tp-h1 {{ font-size: 1.55rem; }}
  .tp-h2 {{ font-size: 1.15rem; }}
  .tp-time {{ font-size: 1.35rem; }}
  .tp-card {{ padding: 12px; }}
  .tp-grid {{ grid-template-columns: minmax(0, 1fr); }}
  .tp-conn-times {{ max-width: none; flex-basis: 100%; }}
  .tp-conn-verdict {{ align-items: flex-start; text-align: left; flex-basis: 100%; }}
  .tp-verdict-big {{ font-size: 1.05rem; }}
}}
</style>"""


# ------------------------------------------------------------------ pure helpers


def now_rounded(now: datetime | None = None) -> time:
    """The current Swiss local time rounded down to 5 minutes (the default "Depart at")."""
    now = now or datetime.now(TZ)
    return time(now.hour, now.minute - now.minute % 5)


def today_ch() -> date:
    """Today's date in Switzerland (the minimum travel date)."""
    return datetime.now(TZ).date()


def parse_hhmm(value: str | None) -> time | None:
    """'07:15' -> time(7, 15); None for a missing or invalid value."""
    try:
        hour, minute = (value or "").split(":")
        return time(int(hour), int(minute))
    except ValueError:
        return None


def parse_date(value: str | None, today: date) -> tuple[date, bool]:
    """ISO date of the query parameter, clamped to today. Output: (date, clamped), clamped
    True if the link's date was in the past. Missing / invalid -> (today, False)."""
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return today, False
    return (today, True) if day < today else (day, False)


def shift_time(hhmm: str | None, hours: int) -> str:
    """'07:15' shifted by `hours` (Earlier / Later), clamped to 00:00..23:59 of the same day."""
    t = parse_hhmm(hhmm) or time(0, 0)
    minutes = min(max(t.hour * 60 + t.minute + 60 * hours, 0), 23 * 60 + 59)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _e(value) -> str:
    """HTML-escaped text ('' for None)."""
    return "" if value is None else html.escape(str(value), quote=True)


def line_chip(line: dict) -> str:
    """A line chip: long distance filled dark, regional outlined (shape, not hue, tells them
    apart; the label is always shown)."""
    long = line.get("kind") == "long"
    kind, title = ("long", "long-distance train") if long else ("regional", "regional train")
    return f'<span class="tp-chip tp-chip-{kind}" title="{title}">{_e(line["label"])}</span>'


def line_chips(lines: list[dict]) -> str:
    """Line chips joined by '›' (S52 › IR16)."""
    sep = '<span class="tp-sep" aria-hidden="true">›</span>'
    return sep.join(line_chip(g) for g in lines)


def verdict_chip(verdict: dict | None, big: bool = False) -> str:
    """The verdict chip ({word, label, color} or None = grey "No verdict"); colours by word
    from VERDICT_STYLE, the label is always written."""
    word = verdict.get("word") if verdict else None
    label = verdict.get("label") if verdict else NO_VERDICT
    bg, fg = VERDICT_STYLE.get(word, VERDICT_STYLE[None])
    size = " tp-verdict-big" if big else ""
    return f'<span class="tp-verdict{size}" style="background:{bg};color:{fg}">{_e(label)}</span>'


def hero_html() -> str:
    """Screen 1 heading: the view's name as a kicker, the question, the intro."""
    return (
        f'<div class="tp tp-hero"><div class="tp-kicker">{_e(TITLE)}</div>'
        f'<div class="tp-h1" role="heading" aria-level="1">{_e(HEADING)}'
        f'</div><div class="tp-sub">{_e(INTRO)}</div></div>'
    )


def _minutes(hhmm: str) -> int:
    hour, minute = str(hhmm).split(":")[:2]
    return int(hour) * 60 + int(minute)


def leg_fractions(dep: str, change_arr: str, change_dep: str, arr: str) -> tuple[float, float]:
    """UC-108: where the change sits on a card's time line. Input: planned HH:MM of the
    departure, the arrival and departure at the hub, and the final arrival (a time earlier
    than the one before it is on the next day). Output: (f1, f2), the hub arrival and hub
    departure as shares of the trip time, 0 <= f1 <= f2 <= 1."""
    t = [_minutes(x) for x in (dep, change_arr, change_dep, arr)]
    for i in range(1, 4):  # after midnight
        while t[i] < t[i - 1]:
            t[i] += 24 * 60
    total = t[3] - t[0]
    if total <= 0:
        return 0.5, 0.5
    f1, f2 = (t[1] - t[0]) / total, (t[2] - t[0]) / total
    return min(max(f1, 0.0), 1.0), min(max(f2, f1), 1.0)


def time_line_html(card: dict) -> str:
    """The line between departure and arrival on a card: one solid line for a direct trip;
    with a change, leg 1 solid, the change dotted and leg 2 solid, each as long as its
    share of the trip time, and the hub dot and name in the middle of the change
    (UC-108)."""
    sr = '<span class="tp-sr"> to </span>'
    if not card.get("change_arr") or not card.get("change_dep"):
        dot = '<span class="tp-xdot"></span>' if card.get("change_text") else ""
        return f'<span class="tp-time-line">{dot}{sr}</span>'
    f1, f2 = leg_fractions(card["dep"], card["change_arr"], card["change_dep"], card["arr"])
    mid = (f1 + f2) / 2

    def pct(x: float) -> str:
        return f"{100 * x:.1f}%"

    name = card.get("change_at")
    label = f'<span class="tp-xname" style="left:{pct(mid)}">{_e(name)}</span>' if name else ""
    return (
        '<span class="tp-time-line tp-split">'
        f'<span class="tp-leg" style="left:0;width:{pct(f1)}"></span>'
        f'<span class="tp-gap" style="left:{pct(f1)};width:{pct(f2 - f1)}"></span>'
        f'<span class="tp-leg" style="left:{pct(f2)};right:0"></span>'
        f'<span class="tp-xdot" style="left:{pct(mid)}"></span>{label}{sr}</span>'
    )


def list_header_html(vm: dict) -> str:
    """Results header: the list view model's header and day_note."""
    return (
        f'<div class="tp"><div class="tp-h2" role="heading" aria-level="2">{_e(vm["header"])}'
        f'</div><div class="tp-sub">{_e(vm["day_note"])}</div></div>'
    )


def card_html(card: dict) -> str:
    """One connection card (the HTML part; the pick button is a Streamlit widget laid over the
    whole card by CSS). Shows line chips, dep → arr with the change placed by time
    (`time_line_html`), duration ·
    changes, the change text, and the verdict chip with its caption. The class tp-v-<word>
    colours the card's left edge by verdict."""
    meta = " · ".join(_e(x) for x in (card.get("duration"), card.get("changes")) if x)
    change = card.get("change_text")
    change_html = f'<div class="tp-conn-change">{_e(change)}</div>' if change else ""
    word = (card.get("verdict") or {}).get("word") or "none"
    return (
        '<div class="tp tp-conn">'
        f'<div class="tp-conn-lines">{line_chips(card.get("lines", []))}</div>'
        '<div class="tp-conn-top">'
        f'<div class="tp-conn-times"><span class="tp-time">{_e(card["dep"])}</span>'
        f"{time_line_html(card)}"
        f'<span class="tp-time">{_e(card["arr"])}</span></div>'
        f'<span class="tp-dur">{meta}</span></div>{change_html}'
        f'<div class="tp-conn-verdict tp-v-{_e(word)}">{_side_label(card, "Fuzzy")}'
        f"{verdict_chip(card.get('verdict'))}"
        f'<span class="tp-vcap">{_e(card.get("verdict_caption"))}</span></div>'
        f"{strict_html(card.get('strict'))}"
        '<span class="tp-chev" aria-hidden="true">›</span></div>'
    )


def _side_label(vm: dict, text: str) -> str:
    """'Fuzzy' / 'Strict' in front of a chip, only when the strict view is shown (D-045)."""
    return f'<span class="tp-side">{_e(text)}</span>' if vm.get("strict") else ""


def strict_html(strict: dict | None, detail: bool = False) -> str:
    """D-045: the strict (crisp official-minimum) verdict next to the fuzzy one: 'Strict'
    label, its chip and its caption (card) or sentence (detail); '' without one."""
    if not strict:
        return ""
    said = strict.get("text") if detail else strict.get("caption")
    return (
        f'<div class="tp-conn-verdict tp-strict"><span class="tp-side">Strict</span>'
        f'{verdict_chip(strict)}<span class="tp-vcap">{_e(said)}</span></div>'
    )


def footer_html(text: str) -> str:
    """The data / limits footer of the view model."""
    return f'<div class="tp tp-footer">{_e(text)}</div>'


def note_html(text: str) -> str:
    """A plain note in the planner's style (e.g. the empty list note)."""
    return f'<div class="tp tp-card">{_e(text)}</div>'


def _timeline_row(kind: str, time_text: str, body: str, dot: bool = True) -> str:
    dot_html = '<span class="tp-dot"></span>' if dot else ""
    return (
        f'<div class="tp-tl-row tp-tl-{kind}" role="listitem">'
        f'<span class="tp-tl-time">{_e(time_text)}</span>'
        f'<span class="tp-tl-rail" aria-hidden="true">{dot_html}</span>'
        f'<div class="tp-tl-body">{body}</div></div>'
    )


def change_box_html(vm: dict) -> str:
    """The box at the change (UC-108): 'Change at Bern · 10 min', the answer in one sentence
    (the verdict headline, e.g. 'On most weekend days you get the planned 10 minutes to
    change at Bern.', or the no-verdict reason), the planned / official minutes and tracks,
    and the plan B line in small type. The left edge takes the verdict colour."""
    box = vm.get("change_box") or {}
    word = (vm.get("verdict") or {}).get("word") or "none"
    said = vm.get("verdict_headline") if vm.get("verdict") else vm.get("no_verdict_reason")
    said_html = f'<div class="tp-change-said">{_e(said)}</div>' if said else ""
    plan_b = (
        f'<div class="tp-change-planb"><span class="tp-tag">Plan B</span>{_e(vm["plan_b_line"])}'
        "</div>" if vm.get("plan_b_line") else ""
    )  # fmt: skip
    return (
        f'<div class="tp-change tp-change-{_e(word)}">'
        f'<div class="tp-change-title">{_e(box.get("title"))}</div>{said_html}'
        f'<div class="tp-change-text">{_e(box.get("text"))}</div>{plan_b}</div>'
    )


def timeline_html(vm: dict) -> str:
    """Journey timeline: time column, rail with dots, stop, line chip and detail; the change
    box (`change_box_html`) right after the arrival at the change station; the track note
    below."""
    rows = []
    box = vm.get("change_box")
    entries = vm.get("timeline", [])
    after = next((i for i, t in enumerate(entries) if t.get("kind") == "arrive"), 0)
    for i, t in enumerate(entries):
        chip = line_chip(t["line"]) if t.get("line") else ""
        detail = f"{chip}<span>{_e(t.get('detail'))}</span>" if chip or t.get("detail") else ""
        body = f'<div class="tp-tl-stop">{_e(t["stop"])}</div>'
        if detail:
            body += f'<div class="tp-tl-detail">{detail}</div>'
        rows.append(_timeline_row(t.get("kind", "depart"), t["time"], body))
        if box and i == after:
            change = change_box_html(vm)
            rows.append(_timeline_row("walk", "", change, dot=False))
    note = f'<div class="tp-note">{_e(vm["track_note"])}</div>' if vm.get("track_note") else ""
    return (
        '<section class="tp-card" aria-label="Your journey">'
        '<div class="tp-h3" role="heading" aria-level="2">Your journey</div>'
        f'<div class="tp-tl" role="list">{"".join(rows)}</div>{note}</section>'
    )


def bars_html(block: dict, what_if: bool = False) -> str:
    """Change-time card (bars coloured by tone) or blue bars: title, subtitle, one row per
    entry with label, count text and a bar of width `share`, note."""
    rows = []
    for r in block.get("rows", []):
        color = WHAT_IF_COLOR if what_if else TONE_COLOR.get(r.get("tone"), "#5A5A5A")
        width = f"{100 * max(0.0, min(1.0, float(r['share']))):.1f}%"
        rows.append(
            f'<div class="tp-bar-row"><div class="tp-bar-text"><span>{_e(r["label"])}</span>'
            f'<span class="tp-count">{_e(r["count_text"])}</span></div>'
            f'<div class="tp-bar-track" aria-hidden="true"><div class="tp-bar-fill" '
            f'style="width:{width};background:{color}"></div></div></div>'
        )
    note = f'<div class="tp-note">{_e(block["note"])}</div>' if block.get("note") else ""
    sub = f'<div class="tp-sub">{_e(block["subtitle"])}</div>' if block.get("subtitle") else ""
    return (
        f'<section class="tp-card" aria-label="{_e(block["title"])}">'
        f'<div class="tp-h3" role="heading" aria-level="2">{_e(block["title"])}</div>{sub}'
        f'<div class="tp-bars">{"".join(rows)}</div>{note}</section>'
    )


def what_if_html(block: dict) -> str:
    """'How late can your IC1 be?' (UC-094): a table with the feeder delay, how often it
    really was that late, and the days you would still have had the official time (with a
    blue bar of width `share`); title, subtitle and note as the other cards."""
    cols = block.get("columns") or ["", "How often it was", "You'd still have the time"]
    head = "".join(f'<th scope="col">{_e(c)}</th>' for c in cols)
    rows = []
    for r in block.get("rows", []):
        width = f"{100 * max(0.0, min(1.0, float(r['share']))):.1f}%"
        rows.append(
            f'<tr><th scope="row">{_e(r["label"])}</th>'
            f'<td class="tp-wi-n">{_e(r.get("often_text"))}</td>'
            f'<td><span class="tp-count">{_e(r["count_text"])}</span>'
            f'<div class="tp-bar-track" aria-hidden="true"><div class="tp-bar-fill" '
            f'style="width:{width};background:{WHAT_IF_COLOR}"></div></div></td></tr>'
        )
    note = f'<div class="tp-note">{_e(block["note"])}</div>' if block.get("note") else ""
    sub = f'<div class="tp-sub">{_e(block["subtitle"])}</div>' if block.get("subtitle") else ""
    return (
        f'<section class="tp-card" aria-label="{_e(block["title"])}">'
        f'<div class="tp-h3" role="heading" aria-level="2">{_e(block["title"])}</div>{sub}'
        f'<table class="tp-wi"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody>'
        f"</table>{note}</section>"
    )


def arrival_html(block: dict) -> str:
    """Arrival card (information only)."""
    note = f'<div class="tp-note">{_e(block["note"])}</div>' if block.get("note") else ""
    return (
        f'<section class="tp-card" aria-label="{_e(block["title"])}">'
        f'<div class="tp-h3" role="heading" aria-level="2">{_e(block["title"])}</div>'
        f'<div class="tp-sub">{_e(block.get("text"))}</div>{note}</section>'
    )


def header_html(vm: dict) -> str:
    """The detail's header card (UC-108), as a journey planner's: times and question, the
    trip line (stops, date, duration, changes), the verdict chip; under it the verdict note
    (recently better / worse, thin history) and, for a direct trip, the headline."""
    word = (vm.get("verdict") or {}).get("word") or "none"
    note = f'<div class="tp-vnote">{_e(vm["verdict_note"])}</div>' if vm.get("verdict_note") else ""
    direct = not vm.get("change_box")
    said = vm.get("verdict_headline") if vm.get("verdict") else vm.get("no_verdict_reason")
    said_html = f'<div class="tp-planb">{_e(said)}</div>' if direct and said else ""
    return (
        f'<section class="tp-card tp-head tp-v-{_e(word)}" aria-label="Your connection">'
        '<div class="tp-head-row"><div class="tp-head-text">'
        f'<div class="tp-h2" role="heading" aria-level="1">{_e(vm["title"])}</div>'
        f'<div class="tp-sub">{_e(vm.get("subtitle"))}</div></div>'
        f"{verdict_chip(vm.get('verdict'), big=True)}</div>{said_html}{note}"
        f"{strict_html(vm.get('strict'), detail=True)}</section>"
    )


def detail_html(vm: dict) -> str:
    """Screen 2 as the official journey planner opens it (UC-108): the header card and the
    journey with the answer at the change. Everything else is in the collapsed "How we
    know" cards below (`_detail_page`)."""
    return f'<div class="tp tp-detail">{header_html(vm)}{timeline_html(vm)}</div>'


def explanation_blocks(e: dict) -> list[tuple[str, str]]:
    """(kind, text) lines for one "Why" entry of the view model, kind in markdown / html /
    caption; the same layout as the answer view (truth bar, truth, evidence caption)."""
    blocks: list[tuple[str, str]] = [("markdown", e["sentence"])]
    if e.get("truth") is None:
        return blocks + [("caption", f"Measured share, {e['n_text']}.")]
    blocks += [("html", e["bar_html"]), ("caption", f"truth {e['truth']}")]
    if e.get("evidence_caption"):
        return blocks + [("caption", e["evidence_caption"])]
    cov = f", coverage {e['coverage']}" if e.get("coverage") else ""
    return blocks + [("caption", f"{e['n_text']}{cov}")]


def day_table(days: list[dict]) -> pd.DataFrame:
    """The view model's per-day rows with readable column names."""
    frame = pd.DataFrame(days, columns=list(DAY_COLUMNS))
    return frame.rename(columns=DAY_COLUMNS)


def missing_table_notes(data: AppData) -> list[str]:
    """Captions for the optional tables that are not loaded."""
    notes = []
    if data.hub_trips is None:
        notes.append(NO_HUB_TRIPS_NOTE)
    if data.hub_tracks is None:
        notes.append(NO_TRACKS_NOTE)
    return notes


def find_check(checks: list, cards: list[dict], key: str):
    """The ConnectionCheck of the card with this key: by itinerary key, else by the card's
    position (cards are one per check, in order). None if the key is not in the list."""
    for c in checks:
        if getattr(getattr(c, "itinerary", None), "key", None) == key:
            return c
    keys = [card["key"] for card in cards]
    if key in keys and len(checks) == len(cards):
        return checks[keys.index(key)]
    return None


# ------------------------------------------------------------------ state (query params)


def _drop_param(name: str) -> None:
    if name in st.query_params:
        del st.query_params[name]


def stop_names(arrivals: pd.DataFrame) -> list[str]:
    """The stations the data covers (every rail stop in ARRIVALS), sorted, for the From / To
    suggestions (UC-096)."""
    if arrivals.empty:
        return []
    return sorted({str(s) for s in arrivals["stop_name"].dropna().unique()})


def stop_value(typed: str | None, names: list[str], arrivals: pd.DataFrame) -> str | None:
    """A From / To value for the dropdown: None if empty, the station's own name if the text
    resolves to exactly one (`itinerary.find_stop`, e.g. 'Bumpliz Nord' -> 'Bern Bümpliz
    Nord'), else the text as typed (kept; the search then says why it does not match)."""
    text = (typed or "").strip()
    if not text:
        return None
    if text in names:
        return text
    try:
        return itin.find_stop(text, arrivals)
    except ValueError:
        return text


def stop_label(name: str) -> str:
    """Dropdown label: the station name, plus its spelling without accents when it has any
    ('Zürich HB (Zurich HB)'), so typing 'zurich' or 'bumpliz' finds it (Streamlit filters
    on the label and does not fold accents). The value stays the station name."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return name if plain == name else f"{name} ({plain})"


@st.cache_resource(show_spinner=False, max_entries=4)
def _stop_names(_data: AppData, sample: bool) -> list[str]:
    return stop_names(_data.arrivals)


def _resolve_stop(key: str, data: AppData) -> None:
    """After a name outside the list was typed and confirmed with Enter: show the station it
    names if exactly one matches ('bumpliz' -> 'Bern Bümpliz Nord'), else keep the text."""
    ss = st.session_state
    names = _stop_names(data, data.sample)
    if ss.get(key) and ss[key] not in names:
        ss[key] = stop_value(ss[key], names, data.arrivals)


def _init_widgets(today: date, data: AppData) -> None:
    """Widget values from the query parameters (or defaults) unless the session has them; the
    sample data start with their example search."""
    ss, p = st.session_state, st.query_params
    first = data.sample and "from" not in p and "to" not in p
    example = EXAMPLE if first else {}
    names = _stop_names(data, data.sample)
    if "trip_from" not in ss:
        ss["trip_from"] = stop_value(p.get("from") or example.get("from"), names, data.arrivals)
    if "trip_to" not in ss:
        ss["trip_to"] = stop_value(p.get("to") or example.get("to"), names, data.arrivals)
    if "trip_date" not in ss or ss["trip_date"] is None or ss["trip_date"] < today:
        ss["trip_date"] = parse_date(p.get("date"), today)[0]
    if "trip_time" not in ss or ss["trip_time"] is None:
        ss["trip_time"] = parse_hhmm(p.get("time")) or example.get("time") or now_rounded()


def _swap() -> None:
    ss = st.session_state
    ss["trip_from"], ss["trip_to"] = ss.get("trip_to"), ss.get("trip_from")


def _submit() -> None:
    ss = st.session_state
    st.query_params["view"] = "trip"
    st.query_params["from"] = (ss.get("trip_from") or "").strip()
    st.query_params["to"] = (ss.get("trip_to") or "").strip()
    st.query_params["date"] = ss["trip_date"].isoformat()
    st.query_params["time"] = ss["trip_time"].strftime("%H:%M")
    _drop_param("pick")


def _shift(hours: int) -> None:
    new = shift_time(st.query_params.get("time"), hours)
    st.query_params["time"] = new
    st.session_state["trip_time"] = parse_hhmm(new)
    _drop_param("pick")


def _pick(key: str) -> None:
    st.query_params["view"] = "trip"
    st.query_params["pick"] = key


def _back() -> None:
    _drop_param("pick")


def _submitted(today: date) -> dict | None:
    """The searched trip from the query parameters, None before the first search."""
    p = st.query_params
    if "from" not in p and "to" not in p:
        return None
    day, clamped = parse_date(p.get("date"), today)
    t = parse_hhmm(p.get("time")) or now_rounded()
    return {
        "origin": (p.get("from") or "").strip(),
        "destination": (p.get("to") or "").strip(),
        "travel_date": day,
        "depart_after": t.strftime("%H:%M"),
        "clamped": clamped,
    }


# ------------------------------------------------------------------ planner calls (cached)


@st.cache_resource(show_spinner="Finding your connections …", max_entries=16)
def _search(_data: AppData, sample: bool, query_json: str) -> tuple[list, dict]:
    q = planner.PlannerQuery.model_validate_json(query_json)
    connections, config = app_config(_data)
    timetable = getattr(_data, "planned", None)
    if timetable is not None and timetable.covers(q.travel_date):  # UC-101: new timetable
        checks = planner.search_planned(q, timetable, _data.arrivals, connections, _data.vocab,
                                        config, _data.hub_trips, _data.hub_tracks)  # fmt: skip
    else:
        checks = planner.search(
            q, _data.arrivals, connections, _data.vocab, config, _data.hub_trips, _data.hub_tracks
        )
    vm = planner.list_view_model(q, checks)
    return checks, {**vm, "footer": SAMPLE_FOOTER} if sample else vm


@st.cache_resource(show_spinner="Checking this connection on every day …", max_entries=32)
def _detail(_data: AppData, sample: bool, query_json: str, key: str) -> dict | None:
    checks, vm = _search(_data, sample, query_json)
    check = find_check(checks, vm["cards"], key)
    if check is None:
        return None
    detail = planner.detail_view_model(planner.PlannerQuery.model_validate_json(query_json), check)
    return {**detail, "footer": SAMPLE_FOOTER} if sample else detail


# ------------------------------------------------------------------ Streamlit screens


def _search_card(data: AppData, today: date) -> None:
    st.markdown(hero_html(), unsafe_allow_html=True)
    with st.container(key="trip_search"):
        c1, c2, c3 = st.columns([5, 1.6, 5], vertical_alignment="bottom")
        names = _stop_names(data, data.sample)
        stop_help = STOP_HELP.format(n=len(names), period=period_text(data.config))
        stop = {"options": names, "index": None, "accept_new_options": True,
                "format_func": stop_label, "help": stop_help}  # fmt: skip
        c1.selectbox("From", key="trip_from", placeholder="Type a station, e.g. Bümpliz",
                     on_change=_resolve_stop, args=("trip_from", data), **stop)  # fmt: skip
        c2.button("⇄ Swap", key="trip_swap", on_click=_swap, help="Swap From and To",
                  width="stretch")  # fmt: skip
        c3.selectbox("To", key="trip_to", placeholder="Type a station, e.g. Zürich HB",
                     on_change=_resolve_stop, args=("trip_to", data), **stop)  # fmt: skip
        d1, d2, d3 = st.columns([4, 4, 3], vertical_alignment="bottom")
        d1.date_input("Travel date", key="trip_date", min_value=today, format="DD.MM.YYYY")
        d2.time_input("Depart at", key="trip_time", step=300)
        d3.button("Search", key="trip_go", type="primary", on_click=_submit, width="stretch")
        st.caption(search_caption(list(data.config["connections"]["hubs"]),
                                  period_text(data.config)))  # fmt: skip


def _results(vm: dict) -> None:
    st.markdown(list_header_html(vm), unsafe_allow_html=True)
    st.button("‹ Earlier", key="trip_earlier", on_click=_shift, args=(-1,), width="stretch")
    if not vm["cards"]:
        st.markdown(note_html(vm.get("empty_note") or EMPTY_NOTE), unsafe_allow_html=True)
    for i, card in enumerate(vm["cards"]):
        with st.container(key=f"tripcard_{i}"):
            st.markdown(card_html(card), unsafe_allow_html=True)
            st.button(
                f"Check {card['dep']} → {card['arr']}", key=f"trip_pick_{i}", on_click=_pick,
                args=(card["key"],), width="stretch",
            )  # fmt: skip
    st.button("Later ›", key="trip_later", on_click=_shift, args=(1,), width="stretch")
    st.markdown(footer_html(vm["footer"]), unsafe_allow_html=True)


def words_link(math_: dict) -> str:
    """Link to the fuzzy-words view with this connection's share marked (UC-093)."""
    return f"?view=words&p_miss={float(math_['value']):.4f}"


def verdict_math_blocks(math_: dict) -> list[tuple[str, str]]:
    """(kind, text) lines of the "How is this verdict computed?" expander: the share, one
    membership bar per verdict word (the chosen one marked), the rule, the link."""
    rows = [
        {**r, "label": r["label"] + (" ← verdict" if r.get("chosen") else "")}
        for r in math_["rows"]
    ]
    bars = bars_html({"title": "Membership of the share in each verdict word", "rows": rows,
                      "note": math_.get("note")})  # fmt: skip
    link = (
        f'<a href="{words_link(math_)}" target="_self">See all fuzzy words (Q, S, R) and where '
        "your share lies →</a>"
    )
    return [("markdown", math_["share_text"]), ("html", f'<div class="tp">{bars}</div>'),
            ("html", f'<div class="tp tp-note">{link}</div>')]  # fmt: skip


KNOW_TITLE = "How we know"
KNOW_SUB = "Each card shows one step of how the answer was computed. All are closed; open any."


def q_caption(fp: dict) -> str:
    """Text under the Q chart: the share of days that kept the planned time, the word and
    its truth (numbers of the view model's fuzzy_parts)."""
    q = fp["q"]
    return (
        f"Share of the counted days on which you {q.get('what', 'kept the planned change time')}: "
        f"{q['share']:.2f} (recent days weigh more). The quantifier with the highest truth is "
        f"“{q['label'].lower()}” (truth {q['truth']:.2f}); a sentence is only said if its "
        f"truth reaches β."
    )


def r_text(fp: dict) -> str:
    """R in words: which days the share is taken over (crisp: a day counts or not)."""
    r = fp["r"]
    text = (
        f"**R = the {r['n']} counted {r['unit']} from {r['period']}** on which these trains "
        "ran at these planned times (the same kind of day as your travel date)."
    )
    if r["cancelled"]:
        text += f" {r['cancelled']} cancelled day(s) are left out and listed in Day by day."
    if r.get("half_life_days"):
        text += (
            f" Recent days count more: a day's weight halves every {r['half_life_days']:g} days."
        )
    return text + " R is crisp: a day is in or out (membership 1 or 0)."


def know_items(vm: dict) -> list[str]:
    """Labels of the "How we know" expanders the detail shows, in order (UC-108)."""
    labels = []
    vmath, fp = vm.get("verdict_math"), vm.get("fuzzy_parts")
    if vmath and vmath.get("cluster"):
        labels.append(
            vmath["cluster"].get("title")
            or "S · Each day at the change: kept or lost the planned time"
        )
    if fp:
        labels.append(f"Q · How many days: “{fp['q']['label'].lower()}”")
        labels.append("R · Which days count")
    if vmath:
        labels.append("Verdict · from the share of lost days to safe, at risk or risky")
    for key in ("change_time", "what_if", "arrival"):
        if vm.get(key):
            labels.append(vm[key]["title"])
    if vm.get("why"):
        labels.append("Why · the sentences and their evidence")
    if vm.get("days"):
        labels.append("Day by day")
    return labels


def _word_figure(data: AppData | None, key: str, marker: float, label: str) -> None:
    import matplotlib.pyplot as plt

    from app import words_view

    if data is None:
        return
    panel = next(p for p in words_view.panels(data.vocab, data.config) if p["key"] == key)
    fig = words_view.figure(panel, marker, marker_label=label)
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def _detail_page(vm: dict, data: AppData | None = None) -> None:
    st.button("‹ All connections", key="trip_back", type="tertiary", on_click=_back)
    st.markdown(detail_html(vm), unsafe_allow_html=True)
    items = know_items(vm)
    labels = iter(items)
    if items:
        st.markdown(
            f'<div class="tp tp-know"><div class="tp-h3" role="heading" aria-level="2">'
            f'{_e(KNOW_TITLE)}</div><div class="tp-sub">{_e(KNOW_SUB)}</div></div>',
            unsafe_allow_html=True,
        )
    vmath, fp = vm.get("verdict_math"), vm.get("fuzzy_parts")
    if vmath and vmath.get("cluster"):
        with st.expander(next(labels)):
            cluster_view.render(vmath["cluster"])
    if fp:
        with st.expander(next(labels)):
            _word_figure(data, "q_core", fp["q"]["share"], f"your share = {fp['q']['share']:.2f}")
            st.caption(q_caption(fp))
        with st.expander(next(labels)):
            st.markdown(r_text(fp))
    if vmath:
        with st.expander(next(labels)):
            if vmath.get("input") == "p_miss":
                _word_figure(
                    data, "d_verdict", vmath["value"], f"your p_miss = {vmath['value']:.2f}"
                )
            for kind, text in verdict_math_blocks(vmath):
                st.markdown(text, unsafe_allow_html=kind == "html")
    renderers = {"change_time": bars_html, "what_if": what_if_html, "arrival": arrival_html}
    for key, draw in renderers.items():
        if vm.get(key):
            with st.expander(next(labels)):
                st.markdown(f'<div class="tp">{draw(vm[key])}</div>', unsafe_allow_html=True)
    if vm.get("why"):
        with st.expander(next(labels)):
            for e in vm["why"]:
                for kind, text in explanation_blocks(e):
                    if kind == "caption":
                        st.caption(text)
                    else:
                        st.markdown(text, unsafe_allow_html=kind == "html")
    if vm.get("days"):
        with st.expander(next(labels)):
            st.dataframe(day_table(vm["days"]), hide_index=True)
    st.markdown(footer_html(vm["footer"]), unsafe_allow_html=True)


def _blocked(data: AppData) -> list[tuple[str, str]]:
    """(kind, text) notes that stop the search: missing official times."""
    if data.official_config is None:
        notes = [("warning", data.official_problem)] if data.official_problem else []
        return notes + [("write", NO_OFFICIAL_NOTE)]
    return []


def _show(kind: str, text: str) -> None:
    {"warning": st.warning, "info": st.info, "error": st.error, "caption": st.caption}.get(
        kind, st.write
    )(text)


def render(data: AppData) -> None:
    """Draw the journey-planner view: search card and connection list (screen 1), or the
    "Will I make this connection?" page of the picked card (screen 2).

    Input: the loaded AppData. Output: none (Streamlit elements). State: query parameters
    view, from, to, date, time, pick (see the module docstring)."""
    st.markdown(CSS, unsafe_allow_html=True)
    today = today_ch()
    _init_widgets(today, data)
    sub = _submitted(today)
    blocked = _blocked(data)
    notes: list[tuple[str, str]] = []
    if data.sample and sub is None:
        notes.append(("info", SAMPLE_NOTE))
    result = None
    query_json = None
    if sub is not None and not blocked:
        if not sub["origin"] or not sub["destination"]:
            notes.append(("write", ENTER_STOPS_NOTE))
        else:
            cfg = data.config.get("exact_trip", {})
            query = planner.PlannerQuery(
                origin=sub["origin"], destination=sub["destination"],
                travel_date=sub["travel_date"], depart_after=sub["depart_after"],
                max_results=int(cfg.get("max_results", 6)),
            )  # fmt: skip
            query_json = query.model_dump_json()
            try:
                result = _search(data, data.sample, query_json)
            except NotImplementedError:
                notes.append(("info", NOT_READY_NOTE))
            except ValueError as err:  # unknown / ambiguous stop (find_stop), bad query
                notes.append(("error", str(err)))
    with st.container(key=CONTAINER):
        pick = st.query_params.get("pick")
        if result is not None and pick:
            try:
                detail = _detail(data, data.sample, query_json, pick)
            except NotImplementedError:
                detail = None
                notes.append(("info", NOT_READY_NOTE))
            if detail is not None:
                _detail_page(detail, data)
                return
            if not notes:
                notes.append(("caption", PICK_GONE_NOTE))
        _search_card(data, today)
        for kind, text in blocked + notes:
            _show(kind, text)
        if blocked or result is None:
            return
        if sub["clamped"]:
            st.caption(PAST_DATE_NOTE)
        for note in missing_table_notes(data):
            st.caption(note)
        _results(result[1])
