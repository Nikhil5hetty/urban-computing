# ruff: noqa: E501  (sample view-model strings are kept on one line each)
"""Sample view models of the journey-planner view (UC-090 / UC-091, D-036).

Shapes follow `assistant/planner.py: list_view_model / detail_view_model`. Values are the
real October 2026 numbers shown on the design board (Bern Bümpliz Nord -> Zürich HB,
weekday, from 07:15), so the view can be built and tested before the backend lands. Texts
follow the D-045 change rule (the strict view = the crisp official-minimum count).
"""

from __future__ import annotations

SAFE = {"word": "safe", "label": "Safe", "color": "green"}
AT_RISK = {"word": "at_risk", "label": "At risk", "color": "orange"}


def _strict(word: dict, k: int, n: int) -> dict:
    """D-045: the strict (crisp official-minimum) verdict of a card / the detail."""
    return {
        **word,
        "caption": f"strict (official minimum 6 min): under it on {k} of {n} weekdays",
        "text": (
            f"Strict view (official minimum 6 min): a day counts as missed if you had less than "
            f"the official minimum, else as made. Under it on {k} of {n} weekdays = {k / n:.2f} → "
            f"{word['label']}."
        ),
    }


FOOTER = (
    "Verdict from past runs of the same trains at the same planned times (Ist-Daten, Oct 2026). "
    "Official minimum transfer time and planned tracks from the HRDF timetable 2026. "
    "A student seminar prototype, not an official service."
)


def list_vm() -> dict:
    return {
        "header": "Bern Bümpliz Nord → Zürich HB · Friday (weekday) · from 07:15",
        "day_note": "Connections as they ran on October 2026 weekdays.",
        "empty_note": None,
        "footer": FOOTER,
        "cards": [
            {
                "key": "S52#16223 07:19>07:26 | IR16#2163 07:36>08:54",
                "dep": "07:19",
                "arr": "08:54",
                "duration": "1 h 35",
                "changes": "1 change",
                "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR16", "kind": "long"}],
                "change_text": "Change at Bern · 10 min (official minimum 6) · planned track 13 → 12",
                "change_at": "Bern",
                "change_arr": "07:26",
                "change_dep": "07:36",
                "verdict": SAFE,
                "verdict_caption": "planned 10 min on most weekdays",
                "strict": _strict(SAFE, 0, 20),
            },
            {
                "key": "S52#16223 07:19>07:26 | IR35#2361 07:38>09:06",
                "dep": "07:19",
                "arr": "09:06",
                "duration": "1 h 47",
                "changes": "1 change",
                "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR35", "kind": "long"}],
                "change_text": "Change at Bern · 12 min (official minimum 6) · planned track 13 → 50",
                "change_at": "Bern",
                "change_arr": "07:26",
                "change_dep": "07:38",
                "verdict": SAFE,
                "verdict_caption": "planned 12 min on most weekdays",
                "strict": _strict(SAFE, 0, 20),
            },
            {
                "key": "S5#15525 07:46>07:52 | IC81#809 08:02>08:58",
                "dep": "07:46",
                "arr": "08:58",
                "duration": "1 h 12",
                "changes": "1 change",
                "lines": [{"label": "S5", "kind": "regional"}, {"label": "IC81", "kind": "long"}],
                "change_text": "Change at Bern · 10 min (official minimum 6) · planned track 13 → 2",
                "change_at": "Bern",
                "change_arr": "07:52",
                "change_dep": "08:02",
                "verdict": AT_RISK,
                "verdict_caption": "planned 10 min on most weekdays, sometimes too little time",
                "strict": _strict(AT_RISK, 1, 12),
            },
        ],
    }


def no_verdict_card() -> dict:
    return {
        "key": "S52#16223 07:19>07:26 | IR16#2163 07:36>08:54",
        "dep": "07:19",
        "arr": "08:54",
        "duration": "1 h 35",
        "changes": "1 change",
        "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR16", "kind": "long"}],
        "change_text": "Change at Bern · 10 min (official minimum 6)",
        "change_at": "Bern",
        "change_arr": "07:26",
        "change_dep": "07:36",
        "verdict": None,
        "verdict_caption": "only 3 Saturdays of history (minimum 10)",
        "strict": None,
    }


def detail_vm() -> dict:
    return {
        "title": "07:19 → 08:54 · will I make the change at Bern?",
        "subtitle": "Bern Bümpliz Nord → Zürich HB · Fri 11 Dec 2026 · 1 h 35 · 1 change",
        "verdict": SAFE,
        "strict": _strict(SAFE, 0, 20),
        "verdict_headline": "On most weekdays you have enough time to change at Bern.",
        "verdict_note": None,
        "no_verdict_reason": None,
        "plan_b_line": "Missed the IR16? Next train to Zürich HB: 07:38 (IR35, planned track 50), arrives 09:06 (+12 min).",
        "timeline": [
            {
                "time": "07:19",
                "stop": "Bern Bümpliz Nord",
                "line": {"label": "S52", "kind": "regional"},
                "detail": "to Bern",
                "kind": "start",
            },
            {
                "time": "07:26",
                "stop": "Bern",
                "line": None,
                "detail": "arrive on planned track 13, sectors D–F",
                "kind": "arrive",
            },
            {
                "time": "07:36",
                "stop": "Bern",
                "line": {"label": "IR16", "kind": "long"},
                "detail": "from planned track 12, to Zürich HB",
                "kind": "depart",
            },
            {"time": "08:54", "stop": "Zürich HB", "line": None, "detail": "", "kind": "end"},
        ],
        "change_box": {
            "title": "Change at Bern · 10 min",
            "text": "10 min planned (official minimum 6). Any delay of the S52 cuts into it. Planned track 13 → 12.",
        },
        "track_note": "Tracks are planned tracks from the timetable; the actual platform may differ.",
        "change_time": {
            "title": "How much time did you really have at Bern?",
            "subtitle": "S52 actual arrival → IR16 actual departure, 20 weekdays in October 2026",
            "rows": [
                {
                    "label": "9 min or more (planned 10)",
                    "count_text": "20 days",
                    "share": 1.0,
                    "tone": "good",
                },
                {
                    "label": "6 to 9 min (official minimum or more)",
                    "count_text": "0 days",
                    "share": 0.0,
                    "tone": "warn",
                },
                {"label": "5 to 6 min", "count_text": "0 days", "share": 0.0, "tone": "warn"},
                {"label": "4 to 5 min", "count_text": "0 days", "share": 0.0, "tone": "warn"},
                {"label": "3 to 4 min", "count_text": "0 days", "share": 0.0, "tone": "warn"},
                {"label": "under 3 min", "count_text": "0 days", "share": 0.0, "tone": "bad"},
            ],
            "note": "Your S52 arrived 1.2 min early to 6.5 min late (median 1.3 min late); the IR16 left 1.1 to 18.9 min late.",
        },
        "what_if": {
            "title": "How late can your S52 be?",
            "subtitle": "Bern, 20 weekdays in October 2026",
            "columns": ["S52", "How often it was", "You'd still have 9+ min"],
            "rows": [
                {
                    "label": "on time",
                    "often_text": "8 of 20 days",
                    "count_text": "20 of 20 days",
                    "share": 1.0,
                },
                {
                    "label": "1 min late",
                    "often_text": "12 of 20 days",
                    "count_text": "20 of 20 days",
                    "share": 1.0,
                },
                {
                    "label": "2 min late",
                    "often_text": "2 of 20 days",
                    "count_text": "20 of 20 days",
                    "share": 1.0,
                },
                {
                    "label": "3 min late",
                    "often_text": "2 of 20 days",
                    "count_text": "12 of 20 days",
                    "share": 0.6,
                },
                {
                    "label": "5 min late",
                    "often_text": "1 of 20 days",
                    "count_text": "4 of 20 days",
                    "share": 0.2,
                },
                {
                    "label": "7 min late",
                    "often_text": "0 of 20 days",
                    "count_text": "2 of 20 days",
                    "share": 0.1,
                },
            ],
            "note": 'How often it was: "on time" = under 1 min late, the other rows = at least that late. You\'d still have 9+ min: uses how late the IR16 really left Bern on each day.',
        },
        "arrival": {
            "title": "Arrival in Zürich HB",
            "text": "On 13 of 15 weekdays with this timetable you arrived at most 3 min late; almost 5 min late on 1 day, 8 min late on 1 day.",
            "note": "Shown for information; the verdict is about the change.",
        },
        "why": [
            {
                "sentence": "On most weekdays you have enough time to change at Bern (planned 10 min, official minimum 6 min).",
                "truth": None,
                "n_text": "based on 20 observations",
                "bar_html": None,
                "evidence_caption": None,
            },
        ],
        "days": [
            {
                "day": "Thu 2026-10-01",
                "status": "kept the planned time",
                "slack": "+3.1 min",
                "delay": "+0.2 min",
                "caught": "IR16 #2163",
            },
        ],
        "footer": FOOTER,
        "verdict_math": {
            "title": "How is this verdict computed?",
            "share_text": "Share of the 20 counted weekdays on which you had too little time to change at Bern: p_miss = 0.00. A day counts fully as missed from 3 min under the official 6 min, at least half from 1 min under it; with less than the planned 10 min (more than 1 min less) it counts partly, at most half.",
            "rows": [
                {
                    "label": "Safe",
                    "count_text": "membership 1.00",
                    "share": 1.0,
                    "tone": "good",
                    "chosen": True,
                },
                {
                    "label": "At risk",
                    "count_text": "membership 0.00",
                    "share": 0.0,
                    "tone": "warn",
                    "chosen": False,
                },
                {
                    "label": "Risky",
                    "count_text": "membership 0.00",
                    "share": 0.0,
                    "tone": "bad",
                    "chosen": False,
                },
            ],
            "note": "Each verdict word is a fuzzy set over this share. The verdict is the word with the highest membership; a tie goes to the more cautious word.",
            "input": "p_miss",
            "value": 0.0,
            "cluster": {
                "n_unmeasured": 0,
                "curve": {"slack": [-3.0, -1.0, 0.0], "mu": [1.0, 0.0, 0.0]},
                "planned": 10.0,
                "official": 6.0,
                "grace": 1.0,
                "full": 3.0,
                "value": 0.0,
                "half_life_days": 28,
                "word": "Safe",
                "points": [
                    {"day": "Thu 1 Oct", "change": 13.1, "mu": 0.0, "zone": "kept", "weight": 0.5},
                    {"day": "Fri 2 Oct", "change": 9.6, "mu": 0.0, "zone": "kept", "weight": 0.52},
                ],
            },
        },
        "fuzzy_parts": {  # UC-108: Q, R and p_miss for the detail's expanders
            "q": {"share": 1.0, "word": "most", "label": "Most", "truth": 1.0},
            "r": {
                "n": 20,
                "unit": "weekdays",
                "period": "1 Oct – 31 Oct 2026",
                "cancelled": 0,
                "half_life_days": 28,
            },
            "p_miss": 0.0,
        },
    }
