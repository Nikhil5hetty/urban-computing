"""Swiss public-transport assistant: Streamlit prototype.

    uv run streamlit run app/main.py                 # processed data (data/processed)
    uv run streamlit run app/main.py -- --sample     # synthetic data (app/sample.py)

Three tabs:
- Strict vs fuzzy punctuality (?view=explore, SRQ1): the passenger narrows the network to a
  line, station, time band and days and sees the official share next to the sentence that
  holds there.
- Strict vs fuzzy connection (?view=trip, SRQ2): a journey planner whose connections carry a
  verdict on their change (safe / at risk / risky), its reason and the crisp official view.
- About (?view=about).
The page ?view=words shows every fuzzy word as a graph; the other pages link to it.
All texts and numbers come from the engine; no language model is called.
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
from app.data import AppData, load, updated_since_last_check  # noqa: E402

VIEWS = {
    "explore": "Strict vs fuzzy punctuality",
    "trip": "Strict vs fuzzy connection",
    "about": "About",
    "words": "Fuzzy words",
}
TABS = ("explore", "trip", "about")  # the view switcher; "words" is reached by link
RENDER = {
    "explore": explore_view.render,
    "trip": trip_view.render,
    "about": about_view.render,
    "words": words_view.render,
}


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="use the synthetic data of app/sample.py")
    return ap.parse_known_args(sys.argv[1:])[0]


@st.cache_resource(show_spinner="Loading data …")
def _data(sample: bool) -> AppData:
    return load(sample)


def main() -> None:
    args = _args()
    st.set_page_config(page_title=chrome.APP_NAME, layout="wide")
    st.markdown(chrome.CSS, unsafe_allow_html=True)
    view = st.query_params.get("view", TABS[0])
    view = view if view in VIEWS else TABS[0]
    keys = list(TABS)
    with st.container(key=chrome.NAV_KEY):  # app bar + view tabs
        st.markdown(chrome.bar_html(), unsafe_allow_html=True)
        choice = st.radio(
            "View",
            keys,
            index=keys.index(view) if view in keys else None,  # a linked page: no tab lit
            format_func=VIEWS.get,
            horizontal=True,
            label_visibility="collapsed",
        )
    choice = choice or view
    if updated_since_last_check():  # new days or a new timetable from scripts/app_update.py
        st.cache_resource.clear()
    data = _data(args.sample)
    if data.sample:
        st.warning("Synthetic sample data, not real measurements.")
    RENDER[choice](data)


main()
