"""Swiss public-transport assistant: Streamlit prototype (UC-060).

    uv run streamlit run app/main.py                 # processed data (data/processed)
    uv run streamlit run app/main.py -- --sample     # synthetic fixture

The switcher shows three tabs (UC-108, D-044): Strict vs fuzzy punctuality (?view=explore,
the default), Strict vs fuzzy connection (?view=trip) and About (?view=about). The views
answer, official, chatbot and words stay reachable by link.

Query parameters preset a question and the view, e.g.
    ?hub=Olten&arr_line=S3&time_band=midday&day=all&margin=4&view=answer
The "Exact trip" view (?view=trip, app/trip_view.py, D-036) is a journey planner: From, To,
travel date and depart-at time give a list of connections, each with a verdict on its change
(e.g. Bern Bümpliz Nord -> Zürich HB with a change at Bern).
All texts and numbers come from the Answer via `assistant.render` (pure, tested); no LLM is
called at runtime.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import about_view, chrome, explore_view, trip_view, words_view  # noqa: E402
from app.data import (  # noqa: E402
    AppData,
    app_config,
    cached_llm_answer,
    lines_at,
    load,
    updated_since_last_check,
)
from urban_computing.assistant.contract import Question  # noqa: E402
from urban_computing.assistant.engine import (  # noqa: E402
    NoDataError,
    answer,
    hub_arrivals,
)
from urban_computing.assistant.render import answer_view_model, chatbot_view_model  # noqa: E402
from urban_computing.assistant.transfer import cell_minimum  # noqa: E402

VIEWS = {  # every view; the switcher shows TABS only (UC-108, D-044)
    "explore": "Strict vs fuzzy punctuality",
    "trip": "Strict vs fuzzy connection",
    "about": "About",
    "answer": "Answer",
    "official": "Official view",
    "chatbot": "Chatbot view",
    "words": "Fuzzy words",
}
# SRQ1 (punctuality: is the answer about my trip?) and SRQ2 (connection: at risk for whom?)
# plus About. The other views stay reachable by link (?view=words is linked from both pages;
# the paper's figures and backup slides use answer / official / chatbot).
TABS = ("explore", "trip", "about")
DAYS = {
    "all": "All days",
    "weekday": "Weekdays",
    "monday": "Mondays",
    "friday": "Fridays",
    "weekend": "Weekends",
}
BADGE_COLORS = {"green": "#1a7f37", "amber": "#b26a00", "red": "#c62828", "gray": "#6e7781"}


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="use the synthetic fixture")
    return ap.parse_known_args(sys.argv[1:])[0]


@st.cache_resource(show_spinner="Loading data …")
def _data(sample: bool) -> AppData:
    return load(sample)


def _param(name: str, default: str | None = None) -> str | None:
    return st.query_params.get(name, default)


def _pick(label: str, options: list[str], value: str | None, fmt=str, key: str | None = None):
    index = options.index(value) if value in options else 0
    return st.selectbox(label, options, index=index, format_func=fmt, key=key)


BADGE_WORD = {"green": "safe", "orange": "at_risk", "red": "risky"}  # same pills as Exact trip
CARD_CSS = """<style>
[class*="st-key-ans_"] { background: #FFFFFF; border: 1px solid #DCDCDC; border-radius: 14px;
  padding: 16px 18px;
  box-shadow: 0 1px 2px rgba(23,24,26,.05), 0 4px 14px rgba(23,24,26,.05); }
[class*="st-key-ans_"] h3 { padding-top: 0; }
.ans-badge { display: inline-block; font-weight: 700; font-size: 1.2rem; line-height: 1.2;
  padding: 8px 18px; border-radius: 999px; white-space: nowrap; }
</style>"""


def _badge(label: str, color: str) -> str:
    """Verdict pill in the Exact trip colours (pale ground, dark text, >= 4.5:1)."""
    bg, fg = trip_view.VERDICT_STYLE.get(BADGE_WORD.get(color), trip_view.VERDICT_STYLE[None])
    return f'<span class="ans-badge" style="background:{bg};color:{fg}">{label}</span>'


def _form(data: AppData) -> tuple[Question | None, str]:
    cfg = data.config
    with st.sidebar:
        st.header("Your connection")
        hub = _pick("Station (hub)", list(cfg["connections"]["hubs"]), _param("hub"))
        lines = lines_at(data, hub) or ["(no data)"]
        arr = _pick("Arriving train (line)", lines, _param("arr_line"))
        deps = ["any"] + lines_at(data, hub, "dep_line")
        dep = _pick("Departing train (line)", deps, _param("dep_line", "any"))
        bands = list(cfg["time_bands"])
        band = _pick(
            "Time of day", bands, _param("time_band", "morning_peak"), lambda b: b.replace("_", " ")
        )
        day = _pick("Days", list(DAYS), _param("day", "all"), DAYS.get)
        margin = st.slider(
            "Your time to change (minutes)", 2.0, 15.0, float(_param("margin", "4")), 0.5
        )
        if data.official_config is not None and arr != "(no data)":
            probe = Question.model_construct(
                hub=hub, arr_line=arr, dep_line=None if dep == "any" else dep
            )
            minimum, _, label = cell_minimum(probe, data.official_config["connections"]["official"])
            rule = f" ({label})" if label else ""
            st.caption(f"Official minimum transfer time at {hub}{rule}: {minimum:g} min.")
        st.caption("Stations and times come from the study configuration.")
    if arr == "(no data)":
        return None, "No connections are available for this station."
    q = Question(
        hub=hub,
        arr_line=arr,
        dep_line=None if dep == "any" else dep,
        time_band=band,
        weekday_group=day,
        margin_min=margin,
    )
    return q, ""


def _rule_caption(vm: dict) -> str:
    minimum = vm["official_minimum"]
    if minimum is None:
        return "Transfer rule: fixed 2-minute minimum transfer time."
    return (
        f"Transfer rule: official minimum transfer time ({minimum['minutes']:g} min, "
        "Swiss timetable 2026)."
    )


def _answer_view(vm: dict) -> None:
    with st.container(key="ans_verdict"):
        st.markdown(
            _badge(vm["decision"]["label"], vm["decision"]["color"]), unsafe_allow_html=True
        )
        st.caption(vm["question"])
        st.caption(_rule_caption(vm))
        if vm["official_note"]:
            st.warning(vm["official_note"])
    with st.container(key="ans_why"):
        st.subheader("Why")
        if vm["evidence_note"]:
            st.caption(vm["evidence_note"])
        for e in vm["explanations"]:
            st.markdown(f"**{e['sentence']}**")
            if e["truth"] is None:
                st.caption(f"Measured share, {e['n_text']}.")
            elif e["evidence_caption"]:  # evidence rule (UC-078): range, not the coverage line
                st.markdown(e["bar_html"], unsafe_allow_html=True)
                st.caption(f"truth {e['truth']}")
                st.caption(e["evidence_caption"])
            else:
                st.markdown(e["bar_html"], unsafe_allow_html=True)
                st.caption(f"truth {e['truth']}")
                cov = f", coverage {e['coverage']}" if e["coverage"] else ""
                st.caption(f"{e['n_text']}{cov}")
        if vm["fallback_note"]:
            st.info(vm["fallback_note"])


def _official_view(vm: dict) -> None:
    left, right = st.columns(2)
    left, right = left.container(key="ans_own"), right.container(key="ans_official")
    with left:
        st.subheader("Your view")
        st.markdown(
            _badge(vm["decision"]["label"], vm["decision"]["color"]), unsafe_allow_html=True
        )
        st.caption("Based on your time to change.")
        st.caption(_rule_caption(vm))
        if vm["official_note"]:
            st.warning(vm["official_note"])
        for s in vm["own_sentences"]:
            st.markdown(s)
    with right:
        st.subheader("Official view")
        if vm["official"] is None:
            st.write("No official punctuality figure for this train.")
        else:
            off = vm["official"]
            st.markdown(_badge(off["label"], off["color"]), unsafe_allow_html=True)
            st.caption("Punctual = less than 3 minutes late; your time to change is ignored.")
            for s in off["sentences"]:
                st.markdown(s)


CHATBOT_LABEL = (
    "Apertus-8B, answers written with the official transfer rule and evidence-checked "
    "sentences (Batch G); checkable claims checked against the data; others marked as not "
    "checkable"
)


def _chatbot_view(data: AppData, q: Question) -> None:
    st.caption(CHATBOT_LABEL)
    cached = cached_llm_answer(q)
    if cached is None:
        st.write(
            "No cached chatbot answer for this question. The prototype never calls a "
            "language model; answers exist only for questions of the evaluation set."
        )
        return
    from urban_computing.evaluation.srq3 import checker_values
    from urban_computing.llm.checkers import check
    from urban_computing.llm.parser import load_lexicon, parse_output

    qid, raw = cached
    # the stored answers were written, and are checked, on the app's rules (D-034)
    connections, config = app_config(data)
    values = checker_values(q, hub_arrivals(q, data.arrivals, config), connections, config)
    claims = parse_output(qid, raw, load_lexicon())
    vm = chatbot_view_model(raw, [check(c, values, data.vocab, config) for c in claims])
    with st.container(key="ans_chat_text"):
        st.markdown(vm["text"])
    with st.container(key="ans_chat_claims"):
        _claims(vm)


def _claims(vm: dict) -> None:
    st.subheader("Claims checked against the data")
    for c in vm["claims"]:
        color = BADGE_COLORS[c["badge"]]
        value = c["truth"] if c["truth"] is not None else c["note"]
        st.markdown(
            f"<span style='color:{color}'>●</span> {c['text']} — {value}", unsafe_allow_html=True
        )


def main() -> None:
    args = _args()
    st.set_page_config(page_title=chrome.APP_NAME, layout="wide")
    st.markdown(chrome.CSS + CARD_CSS, unsafe_allow_html=True)
    view = _param("view", TABS[0])
    view = view if view in VIEWS else TABS[0]
    keys = list(TABS)
    with st.container(key=chrome.NAV_KEY):  # app bar + view tabs (UC-098)
        st.markdown(chrome.bar_html(), unsafe_allow_html=True)
        choice = st.radio(
            "View",
            keys,
            index=keys.index(view) if view in keys else None,  # a linked view: no tab lit
            format_func=VIEWS.get,
            horizontal=True,
            label_visibility="collapsed",
        )
    choice = choice or view
    head = st.container()  # the title depends on the view (the journey planner has its own)
    if updated_since_last_check():  # UC-101: new days or a new timetable from app_update.py
        st.cache_resource.clear()
    data = _data(args.sample)
    if data.sample:
        st.warning("Synthetic sample data (test fixture), not real measurements.")
    if choice == "about":  # the seminar, the two views, the team and contact (UC-108)
        about_view.render(data)
        return
    if choice not in ("trip", "words", "explore"):  # those views have their own heading
        head.title("Is my connection reliable?")
    if choice == "trip":  # journey planner with its own search card and heading (D-036, UC-091)
        trip_view.render(data)
        return
    if choice == "words":  # membership functions of Q, S, R and the verdict words (UC-093)
        words_view.render(data)
        return
    if choice == "explore":  # the passenger builds R: line, station, time, days (UC-107)
        explore_view.render(data)
        return
    q, problem = _form(data)
    if q is None:
        st.write(problem)
        return
    if data.official_problem:
        st.warning(data.official_problem)
    connections, config = app_config(data)
    try:
        ans = answer(q, connections, data.arrivals, data.vocab, config)
    except NoDataError as err:
        st.write(f"Not enough data to answer: {err}")
        return
    vm = answer_view_model(ans)
    if choice == "answer":
        _answer_view(vm)
    elif choice == "official":
        _official_view(vm)
    else:
        _chatbot_view(data, q)
    st.divider()
    st.caption(vm["footer"])


main()
