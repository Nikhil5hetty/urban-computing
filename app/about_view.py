"""About page (UC-108, D-044, `?view=about`): the seminar, what the prototype does, its data
and limits, the team and how to reach us. App only.

Every number on the page comes from the loaded config (data period, hubs, beta, recency
half-life, the minimum of counted days), none is typed by hand. Plain HTML in the app's
theme (`chrome.THEME`); no university, programme or operator logo (AGENTS.md §4.8).
"""

from __future__ import annotations

import html
from datetime import date

import pandas as pd
import streamlit as st

from app import chrome

TITLE = "About this prototype"
SEMINAR = (
    "Seminar Urban Computing, Human-IST Institute, University of Fribourg, autumn semester "
    "2026, in the Swiss Joint Master of Science in Computer Science (Universities of Bern, "
    "Neuchâtel and Fribourg)."
)
TEAM = (  # (name, email); shown as text and as mailto links
    ("Nikhil Shetty", "nikhil.shetty@students.unibe.ch"),
    ("Rajeshwar Thota", "rajeshwar.thota@students.unibe.ch"),
)
MAIN_RQ = (
    "Can fuzzy linguistic summaries tell passengers, in the journey planner they use, whether "
    "their connection is reliable, and explain why?"
)

_T = chrome.THEME
CSS = f"""<style>
.ab {{ font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  color: {_T["ink"]}; line-height: 1.5; }}
.ab-hero {{ background: linear-gradient(135deg, {_T["navy"]} 0%, {_T["navy_dark"]} 100%);
  color: #FFFFFF; border-radius: 16px; border-top: 4px solid {_T["amber"]};
  padding: 26px 24px; margin-bottom: 18px; }}
.ab-hero h1 {{ color: #FFFFFF; font-size: 2rem; margin: 0 0 6px; padding: 0; line-height: 1.15; }}
.ab-hero p {{ color: #FFFFFF; margin: 0; max-width: 70ch; }}
.ab-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px; }}
.ab-card {{ background: {_T["card"]}; border: 1px solid {_T["line"]}; border-radius: 16px;
  padding: 18px 20px; min-width: 0; }}
.ab-card h2 {{ font-size: 1.1rem; margin: 0 0 8px; padding: 0 0 6px; color: {_T["ink"]};
  border-bottom: 3px solid {_T["amber"]}; display: inline-block; }}
.ab-card p, .ab-card li {{ font-size: .95rem; color: {_T["ink"]}; }}
.ab-card ul {{ margin: 0; padding-left: 1.1rem; }}
.ab-card a {{ color: {_T["navy"]}; font-weight: 600; }}
.ab-muted {{ color: {_T["ink3"]}; font-size: .85rem; }}
.ab-mail {{ font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: .9rem;
  user-select: all; }}
@media (max-width: 700px) {{ .ab-hero {{ padding: 18px 16px; }}
  .ab-hero h1 {{ font-size: 1.5rem; }} }}
</style>"""


def _e(text) -> str:
    return html.escape(str(text), quote=True)


def facts(config: dict) -> dict:
    """The numbers the page names, all from `config`: period (start, end as dates), weeks,
    hubs, beta, half-life (days), the minimum of counted days of the exact trip and the
    official punctuality threshold (minutes)."""
    period = config["data"]["period"]
    start, end = date.fromisoformat(str(period["start"])), date.fromisoformat(str(period["end"]))
    trip = config.get("exact_trip") or {}
    return {
        "start": start,
        "end": end,
        "weeks": round(((end - start).days + 1) / 7),
        "hubs": list(config["connections"]["hubs"]),
        "beta": float(config["mining"]["beta"]),
        "half_life": trip.get("half_life_days"),
        "min_days": trip.get("min_days"),
        "threshold": float(config["crisp_baseline"]["punctual_threshold_minutes"]),
    }


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def page_html(config: dict, newest: date | None = None, sample: bool = False) -> str:
    """The whole About page as HTML (hero and cards). `newest`: the last day in the loaded
    data; `sample`: the synthetic data are loaded."""
    f = facts(config)
    hubs = (
        ", ".join(f["hubs"][:-1]) + f" and {f['hubs'][-1]}" if len(f["hubs"]) > 1 else f["hubs"][0]
    )
    half = (
        f" Recent days count more (a day's weight halves every {f['half_life']:g} days)."
        if f["half_life"] else ""
    )  # fmt: skip
    newest_day = f" The newest day in the data is {_day(newest)}." if newest else ""
    synthetic = (
        "<li><b>The app now runs on synthetic sample data:</b> its stations, trains and delays "
        "are invented.</li>" if sample else ""
    )  # fmt: skip
    min_days = f" at least {f['min_days']} counted days," if f["min_days"] else ""
    team = "".join(
        f'<li>{_e(name)}: <a class="ab-mail" href="mailto:{_e(mail)}">{_e(mail)}</a></li>'
        for name, mail in TEAM
    )
    cards = [
        (
            "What this is",
            f"<p>A student prototype of the {_e(SEMINAR)} It is not an official "
            "service and not a journey planner of any operator.</p>"
            f"<p><b>Our question.</b> {_e(MAIN_RQ)}</p>",
        ),
        (
            "The two views",
            "<ul>"
            '<li><a href="?view=explore" target="_self">Strict vs fuzzy punctuality</a>: is the '
            "answer about my trip? Official figures give one share for the whole network. Here you "
            "pick a trip between two stations, or a line, station, time and days, and see the "
            f"strict {f['threshold']:g}-minute share next to the fuzzy sentence that holds for "
            "your choice.</li>"
            '<li><a href="?view=trip" target="_self">Strict vs fuzzy connection</a>: at risk for '
            "whom? Search a trip with one change; each connection gets a strict verdict (a day "
            "counts as missed if you had less than the official minimum transfer time) next to "
            "the fuzzy verdict (safe, at risk, risky) from past runs of the same trains, which "
            "uses the same official rule with a soft edge of one minute around the official "
            "minimum, and a sentence such as “On most weekend days you have enough time to "
            "change at Bern.”</li></ul>",
        ),
        (
            "How it works",
            "<p>Sentences have the form <b>“Q of the R trains are S”</b>: "
            "Q a fuzzy quantifier (few, about half, most), R the trains or days you chose, S a "
            "fuzzy word such as on time or late. Each sentence has a truth between 0 and 1; we "
            f"only say it if its truth is at least β = {f['beta']:g} and it passes an evidence "
            "check over independent train runs. The verdict and its sentence come from the same "
            "computation, so the explanation is faithful by construction. The approach follows "
            "Pincay, Portmann and Terán (2021), our baseline.</p>"
            '<p><a href="?view=words" target="_self">See every fuzzy word as a graph →</a></p>',
        ),
        (
            "Data and limits",
            f"<ul>{synthetic}"
            f"<li>Measured arrivals of all operators (Ist-Daten, opentransportdata.swiss), "
            f"{f['weeks']} weeks from {_e(_day(f['start']))} to {_e(_day(f['end']))}."
            f"{_e(newest_day)}{_e(half)}</li>"
            f"<li>Changes only at {_e(hubs)};{_e(min_days)} rail only.</li>"
            "<li>A train has no time at its first stop in the data, so a trip whose train starts "
            "at your station has no history.</li>"
            "<li>Cancelled trains: left out of the connection verdict and listed by day.</li>"
            "<li>We did not run a user study; the prototype makes no claim about what passengers "
            "prefer.</li></ul>",
        ),
        (
            "Team and contact",
            f"<ul>{team}</ul><p><b>Questions or feedback?</b> Write to us at either address.</p>",
        ),
    ]
    body = "".join(f'<section class="ab-card"><h2>{_e(t)}</h2>{c}</section>' for t, c in cards)
    return (
        f'<div class="ab"><div class="ab-hero"><h1>{_e(TITLE)}</h1><p>{_e(chrome.TAGLINE)} · '
        f'{_e(chrome.SEMINAR)}</p></div><div class="ab-grid">{body}</div>'
        f'<p class="ab-muted">{_e(chrome.APP_NAME)} · a student seminar prototype.</p></div>'
    )


def render(data) -> None:
    """Draw the About page. Input: the loaded AppData (config, days). Output: none."""
    st.markdown(CSS, unsafe_allow_html=True)
    newest = pd.to_datetime(data.arrivals["operating_day"]).max()
    newest = None if pd.isna(newest) else newest.date()
    st.markdown(page_html(data.config, newest, data.sample), unsafe_allow_html=True)
