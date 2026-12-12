#!/usr/bin/env python3
"""Smoke test of the app's data window (UC-099, batch J2): load the app data and print a
weekday and a Saturday search Bern Bümpliz Nord -> Zürich HB with their verdicts."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT))

import data as appdata  # noqa: E402
from urban_computing.assistant import planner  # noqa: E402


def main() -> int:
    path = appdata.app_config_path()
    print(f"config: {path or 'config/study.yaml (no app window built)'}")
    d = appdata.load(sample=False)
    conns, cfg = appdata.app_config(d)
    print(
        f"period: {cfg['data']['period']}; arrivals {len(d.arrivals):,}; connections {len(conns):,}"
    )
    for day in (date(2026, 12, 16), date(2026, 12, 19)):
        q = planner.PlannerQuery(origin="Bern Bümpliz Nord", destination="Zürich HB",
                                 travel_date=day, depart_after="07:15")  # fmt: skip
        timetable = d.planned  # as the app (trip_view._search): the new timetable if it covers
        if timetable is not None and timetable.covers(day):
            checks = planner.search_planned(q, timetable, d.arrivals, conns, d.vocab, cfg,
                                            d.hub_trips, d.hub_tracks)  # fmt: skip
        else:
            checks = planner.search(q, d.arrivals, conns, d.vocab, cfg, d.hub_trips, d.hub_tracks)
        vm = planner.list_view_model(q, checks)
        print(f"{day:%a %d %b}: {len(checks)} connections; {vm['day_note']}")
        for card in vm["cards"]:
            verdict = card["verdict"]["label"] if card["verdict"] else "no verdict"
            print(f"  {card['dep']} {' > '.join(x['label'] for x in card['lines'])}: {verdict} "
                  f"({card['verdict_caption']})")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
