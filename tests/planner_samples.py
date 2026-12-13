# ruff: noqa: E501  (sample view-model strings are kept on one line each)
"""Sample view models of the journey-planner view (UC-090 / UC-091, D-036).

Shapes follow `assistant/planner.py: list_view_model / detail_view_model`. Values are the
real October 2026 numbers shown on the design board (Bern Bümpliz Nord -> Zürich HB,
weekday, from 07:15), so the view can be built and tested before the backend lands.
"""

from __future__ import annotations

SAFE = {"word": "safe", "label": "Safe", "color": "green"}
AT_RISK = {"word": "at_risk", "label": "At risk", "color": "orange"}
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
                "verdict": SAFE,
                "verdict_caption": "made the change on 20 of 20 weekdays",
            },
            {
                "key": "S52#16223 07:19>07:26 | IR35#2361 07:38>09:06",
                "dep": "07:19",
                "arr": "09:06",
                "duration": "1 h 47",
                "changes": "1 change",
                "lines": [{"label": "S52", "kind": "regional"}, {"label": "IR35", "kind": "long"}],
                "change_text": "Change at Bern · 12 min (official minimum 6) · planned track 13 → 50",
                "verdict": SAFE,
                "verdict_caption": "made the change on 20 of 20 weekdays",
            },
            {
                "key": "S5#15525 07:46>07:52 | IC81#809 08:02>08:58",
                "dep": "07:46",
                "arr": "08:58",
                "duration": "1 h 12",
                "changes": "1 change",
                "lines": [{"label": "S5", "kind": "regional"}, {"label": "IC81", "kind": "long"}],
                "change_text": "Change at Bern · 10 min (official minimum 6) · planned track 13 → 2",
                "verdict": AT_RISK,
                "verdict_caption": "missed on 1 of 12 weekdays (IC81 cancelled)",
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
        "verdict": None,
        "verdict_caption": "only 3 Saturdays of history (minimum 10)",
    }


def detail_vm() -> dict:
    return {
        "title": "07:19 → 08:54 · will I make the change at Bern?",
        "subtitle": "Bern Bümpliz Nord → Zürich HB · Fri 11 Dec 2026 · 1 h 35 · 1 change",
        "verdict": SAFE,
        "verdict_headline": "You made this change on 20 of 20 weekdays in October.",
        "no_verdict_reason": None,
        "plan_b_line": (
            "If you do miss it: the IR35 leaves 2 min later from planned track 50 and reaches "
            "Zürich HB at 09:06 (+12 min)."
        ),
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
            "text": "Official minimum 6 min, so 4 min to spare. Planned track 13 → 12.",
        },
        "track_note": "Tracks are planned tracks from the timetable; the actual platform may differ.",
        "feeder": {
            "title": "How late was your S52 at Bern?",
            "subtitle": "20 weekdays, October 2026",
            "rows": [
                {
                    "label": "on time or up to 2 min late",
                    "count_text": "18 days",
                    "share": 0.9,
                    "tone": "good",
                },
                {"label": "2 to 4 min late", "count_text": "1 day", "share": 0.05, "tone": "warn"},
                {
                    "label": "more than your 4 spare min",
                    "count_text": "1 day",
                    "share": 0.05,
                    "tone": "bad",
                },
            ],
            "note": "On 12 Oct your S52 was 6.5 min late, and you still made the change: the IR16 left Bern 19 min late.",
        },
        "what_if": {
            "title": "What if your S52 is late?",
            "subtitle": "Would you still have caught the IR16, given how late it really left Bern on the same 20 weekdays?",
            "rows": [
                {"label": "up to 5 min late", "count_text": "20 of 20 days", "share": 1.0},
                {"label": "6 min late", "count_text": "12 of 20 days", "share": 0.6},
                {"label": "8 min late", "count_text": "4 of 20 days", "share": 0.2},
                {"label": "10 min late", "count_text": "2 of 20 days", "share": 0.1},
            ],
            "note": "You have 4 spare minutes, and the IR16 itself left Bern about 1–3 min late on 15 of 20 weekdays.",
        },
        "arrival": {
            "title": "Arrival in Zürich HB",
            "text": "On 13 of 15 weekdays with this timetable you arrived at most 3 min late; almost 5 min late on 1 day, 8 min late on 1 day.",
            "note": "Shown for information; the verdict is about the change.",
        },
        "why": [
            {
                "sentence": "You made the change at Bern on all 20 weekdays.",
                "truth": None,
                "n_text": "based on 20 observations",
                "bar_html": None,
                "evidence_caption": None,
            },
        ],
        "days": [
            {
                "day": "Thu 2026-10-01",
                "status": "change made",
                "slack": "+7.1 min",
                "delay": "+0.2 min",
                "caught": "IR16 #2163",
            },
        ],
        "footer": FOOTER,
        "verdict_math": {
            "title": "How is this verdict computed?",
            "share_text": "Share of the 20 counted weekdays on which you missed the change: p_miss = 0.00 (missed on 0 of 20; a change missed by only a few seconds counts partly).",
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
        },
    }
