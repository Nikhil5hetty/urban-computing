"""The "Exact trip" view of the Streamlit prototype (UC-089, D-035). App only.

A passenger names one exact trip with at most one change at a study hub, e.g.
Bern Bümpliz Nord -> Bern -> Zürich HB on weekdays, leaving 07:00-08:00:
step 1 lists the train combinations found in the data (`itinerary.find_itineraries`),
step 2 answers for the one the passenger picks (`itinerary.replay` / `plan_b` /
`planned_tracks`, `trip_answer.trip_answer`). Everything step 2 shows comes from
`trip_answer.trip_view_model`; step 1 only formats the `Itinerary` fields. No number is
computed here. Tracks are always the *planned* track (D-035).

Query parameters preset the trip (all optional), e.g.
    ?view=trip&from=Bern Bümpliz Nord&to=Zürich HB&change=Bern&day=weekday
     &dep_from=07:00&dep_to=08:00&my_change=4&trip=<itinerary key>

The finder and verdict modules are called through their modules (`itin.find_stop`, …), so
tests can replace them with `monkeypatch` (AGENTS.md §5.2).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import time

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from app.data import AppData, app_config, stop_names
from urban_computing.assistant import itinerary as itin
from urban_computing.assistant import trip_answer as ta
from urban_computing.assistant.trip_contract import NOT_OFFERED_MIN, Itinerary, TripQuestion

NO_CHANGE = "none"
NO_HUB_TRIPS_NOTE = (
    "The timetable's hub trips (hrdf_hub_trips.parquet) are not built: a day counts as not "
    "planned only when a train of your trip has no row in the data that day."
)
NO_TRACKS_NOTE = "Planned tracks are not built (hub_tracks.parquet), so no track is shown."
NO_OFFICIAL_NOTE = (
    "The exact trip needs the official minimum transfer times; it does not answer without them."
)
NOT_READY_NOTE = (
    "The exact-trip finder is not available in this version of the prototype yet (UC-087 / UC-088)."
)
SAMPLE_NOTE = (
    "The synthetic sample data hold single arrivals at the hubs only (no runs over several "
    "stops), so the exact trip finds no matching trip here. Run the app on the processed data."
)
SCOPE_NOTE = (
    "One trip with at most one change at Zürich HB, Bern or Olten; rail only; October 2026. "
    "You name the change station; there is no route search."
)
DAY_COLUMNS = {
    "day": "Day",
    "status": "Status",
    "slack": "Time to spare at the change",
    "delay": "Arrival delay",
    "caught": "Train taken",
}


# ------------------------------------------------------------------ pure render helpers


def leg_text(it: Itinerary) -> str:
    """'S52 07:20 → Bern 07:29 · IC1 07:34 → Zürich HB 08:28' (planned times)."""
    return " · ".join(f"{g.line} {g.planned_dep} → {g.to_stop} {g.planned_arr}" for g in it.legs)


def offered_flag(it: Itinerary) -> str | None:
    """Flag for a change the timetable does not offer (D-033, D-035), else None:
    'not offered by the timetable: below the official minimum of 6 min (you have 5 min)'."""
    if it.offered or it.required_min is None or it.planned_change_min is None:
        return None
    if it.required_min >= NOT_OFFERED_MIN:
        return "not offered by the timetable: this change is excluded"
    return (
        "not offered by the timetable: below the official minimum of "
        f"{it.required_min:g} min (you have {it.planned_change_min:g} min)"
    )


def itinerary_label(it: Itinerary) -> str:
    """One line for the picker: the legs plus the not-offered flag if any."""
    flag = offered_flag(it)
    return leg_text(it) + (f"  ({flag})" if flag else "")


def itinerary_rows(its: list[Itinerary]) -> list[dict]:
    """Step-1 table, one row per combination (planned times from the Itinerary fields).

    Output columns: Trains, Departs, Change (min), Arrives, Days observed, Note."""
    rows = []
    for it in its:
        change = "direct" if it.planned_change_min is None else f"{it.planned_change_min:g}"
        rows.append(
            {
                "Trains": " → ".join(g.line for g in it.legs),
                "Departs": it.legs[0].planned_dep,
                "Change (min)": change,
                "Arrives": it.planned_arrival,
                "Days observed": it.n_days,
                "Note": offered_flag(it) or "",
            }
        )
    return rows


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


def has_multi_stop_runs(arrivals: pd.DataFrame) -> bool:
    """True if some run (journey on one day) calls at two or more stops, which the exact
    trip needs (the synthetic sample has single hub arrivals only)."""
    if arrivals.empty:
        return False
    stops = arrivals.groupby(["operating_day", "journey_id"])["stop_name"].nunique()
    return bool((stops >= 2).any())


def missing_table_notes(data: AppData) -> list[str]:
    """Captions for the optional tables that are not loaded."""
    notes = []
    if data.hub_trips is None:
        notes.append(NO_HUB_TRIPS_NOTE)
    if data.hub_tracks is None:
        notes.append(NO_TRACKS_NOTE)
    return notes


# ------------------------------------------------------------------ Streamlit


def _param(name: str, default: str | None = None) -> str | None:
    return st.query_params.get(name, default)


def _hhmm(value: str | None, default: time) -> time:
    try:
        hour, minute = (value or "").split(":")
        return time(int(hour), int(minute))
    except ValueError:
        return default


def _stop_box(label: str, options: list[str], value: str, key: str) -> str:
    opts = options if value in options or not value else [value, *options]
    index = opts.index(value) if value in opts else None
    chosen = st.selectbox(
        label, opts, index=index, key=key, accept_new_options=True,
        placeholder="Type a stop name",
    )  # fmt: skip
    return chosen or ""


@st.cache_resource(show_spinner=False, max_entries=4)
def _stops(_data: AppData, sample: bool) -> list[str]:
    return stop_names(_data)


def _form(data: AppData, days: dict[str, str]) -> dict:
    """Sidebar inputs of the exact trip (raw, unresolved)."""
    hubs = list(data.config["connections"]["hubs"])
    with st.sidebar:
        st.header("Your trip")
        names = _stops(data, data.sample)
        origin = _stop_box("From", names, _param("from", "Bern Bümpliz Nord"), "trip_from")
        dest = _stop_box("To", names, _param("to", "Zürich HB"), "trip_to")
        changes = [*hubs, NO_CHANGE]
        change = _param("change", "Bern")
        change = st.selectbox(
            "Change at", changes, index=changes.index(change) if change in changes else 0,
            format_func=lambda h: "no change (direct train)" if h == NO_CHANGE else h,
            key="trip_change",
        )  # fmt: skip
        keys = list(days)
        day = _param("day", "weekday")
        day = st.selectbox(
            "Days", keys, index=keys.index(day) if day in keys else 0, format_func=days.get,
            key="trip_day",
        )  # fmt: skip
        dep_from = st.time_input(
            "Leave between", _hhmm(_param("dep_from"), time(7, 0)), step=300, key="trip_dep_from"
        )
        dep_to = st.time_input(
            "and", _hhmm(_param("dep_to"), time(8, 0)), step=300, key="trip_dep_to"
        )
        try:
            mine = float(_param("my_change") or "nan")
        except ValueError:
            mine = float("nan")
        if not 0.5 <= mine <= 30.0:  # outside the input's range (or NaN): official minimum
            mine = float("nan")
        my_change = st.number_input(
            "I need … min to change (empty: official minimum)", min_value=0.5, max_value=30.0,
            value=None if math.isnan(mine) else mine, step=0.5, key="trip_my_change",
        )  # fmt: skip
    return {
        "origin": origin,
        "destination": dest,
        "change_at": None if change == NO_CHANGE else change,
        "weekday_group": day,
        "depart_from": dep_from.strftime("%H:%M"),
        "depart_to": dep_to.strftime("%H:%M"),
        "my_change_min": my_change,
    }


def _resolve(raw: dict, data: AppData) -> dict | None:
    """Origin and destination resolved by `itinerary.find_stop`; shows the message and
    returns None on no / ambiguous match."""
    out = dict(raw)
    for field, label in (("origin", "From"), ("destination", "To")):
        typed = (raw[field] or "").strip()
        if not typed:
            st.write(f"{label}: enter a stop name.")
            return None
        try:
            out[field] = itin.find_stop(typed, data.arrivals)
        except ValueError as err:
            st.error(f"{label}: {err}")
            return None
        if out[field] != typed:
            st.caption(f"{label}: “{typed}” is {out[field]}.")
    return out


@st.cache_resource(show_spinner="Finding your trains …", max_entries=16)
def _itineraries(_data: AppData, sample: bool, question_json: str) -> list[Itinerary]:
    q = TripQuestion.model_validate_json(question_json)
    connections, config = app_config(_data)
    return itin.find_itineraries(q, _data.arrivals, connections, config)


@st.cache_resource(show_spinner="Replaying your trip on every day …", max_entries=16)
def _view_model(_data: AppData, sample: bool, question_json: str, itinerary_json: str) -> dict:
    q = TripQuestion.model_validate_json(question_json)
    it = Itinerary.model_validate_json(itinerary_json)
    connections, config = app_config(_data)
    days = itin.replay(it, q, _data.arrivals, connections, config, _data.hub_trips)
    pb = itin.plan_b(it, q, _data.arrivals, connections, config, _data.hub_tracks)
    tracks = None
    if _data.hub_tracks is not None:
        tracks = itin.planned_tracks(it, days, _data.hub_tracks)
    ans = ta.trip_answer(q, it, days, _data.vocab, config, plan_b=pb, tracks=tracks)
    return ta.trip_view_model(ans)


def _answer_card(vm: dict, badge: Callable[[str, str], str]) -> None:
    st.markdown(badge(vm["decision"]["label"], vm["decision"]["color"]), unsafe_allow_html=True)
    st.caption(vm["question"])
    for line in vm["itinerary"]:
        st.caption(line)
    if vm["offered_note"]:
        st.warning(vm["offered_note"])
    st.subheader("Why")
    for e in vm["explanations"]:
        for kind, text in explanation_blocks(e):
            if kind == "caption":
                st.caption(text)
            else:
                st.markdown(text, unsafe_allow_html=kind == "html")
    if vm["plan_b_text"]:
        st.markdown(f"**Plan B:** {vm['plan_b_text']}")
    if vm["tracks_text"]:
        st.caption(vm["tracks_text"])
    st.markdown("**Day by day**")
    st.dataframe(day_table(vm["days"]), hide_index=True)
    if vm["skipped_note"]:
        st.caption(vm["skipped_note"])
    st.divider()
    st.caption(vm["footer"])


def render(data: AppData, badge: Callable[[str, str], str], days: dict[str, str]) -> None:
    """Draw the "Exact trip" view: sidebar form, step 1 (combinations), step 2 (answer).

    Inputs: the loaded AppData, the app's badge HTML function (label, color) and the
    weekday-group labels of the app. Output: none (Streamlit elements)."""
    raw = _form(data, days)
    st.subheader("Exact trip")
    st.caption(SCOPE_NOTE)
    if data.official_config is None:
        if data.official_problem:
            st.warning(data.official_problem)
        st.write(NO_OFFICIAL_NOTE)
        return
    if data.sample and not has_multi_stop_runs(data.arrivals):
        st.info(SAMPLE_NOTE)
        return
    for note in missing_table_notes(data):
        st.caption(note)
    try:
        resolved = _resolve(raw, data)
        if resolved is None:
            return
        try:
            question = TripQuestion(**resolved)
        except ValidationError as err:
            for e in err.errors():
                st.error(str(e["msg"]).removeprefix("Value error, "))
            return
        its = _itineraries(data, data.sample, question.model_dump_json())
        st.markdown("**1 · Train combinations**")
        if not its:
            st.write("No train combination found for this trip and time window.")
            if data.sample:
                st.info(SAMPLE_NOTE)
            return
        st.dataframe(pd.DataFrame(itinerary_rows(its)), hide_index=True)
        by_key = {it.key: it for it in its}
        keys = list(by_key)
        want = _param("trip")
        pick = st.selectbox(
            "Your trains", keys, index=keys.index(want) if want in keys else 0,
            format_func=lambda k: itinerary_label(by_key[k]), key="trip_pick",
        )  # fmt: skip
        st.markdown("**2 · Your answer**")
        vm = _view_model(
            data, data.sample, question.model_dump_json(), by_key[pick].model_dump_json()
        )
    except NotImplementedError:
        st.info(NOT_READY_NOTE)
        return
    except ValueError as err:  # includes engine.NoDataError: no counted day
        st.write(f"Not enough data to answer: {err}")
        return
    _answer_card(vm, badge)
