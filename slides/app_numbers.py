#!/usr/bin/env python3
"""Numbers of the app's 13-week data window for the slides (UC-102, D-040).

    make app-data                                   # data/app/ (Batch J, UC-099)
    uv run python slides/app_numbers.py             # -> slides/deck/app.json
    python3 slides/build_deck.py                    # fills {{app:Name}} from it

The demo runs the app on its own data window (data/app/, 12 Sep - 11 Dec 2026 on
12 Dec), not on the study's October data. Slides that describe what the demo shows take
their numbers from this file, generated from the same data the app reads, so nothing is
typed by hand (invariant I6 for the deck) and the deck and the demo agree. Results of the
study (SRQ1-SRQ3) stay in paper/numbers.tex.

Written values are display strings (counts grouped "12,732,172", dates "12 Sep 2026").
Reads only the build logs and data/app/study.yaml; changes nothing under data/.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "data" / "app"
OUT = ROOT / "slides" / "deck" / "app.json"
TRIP = ROOT / "slides" / "deck" / "demo_trip.json"
HUBS = {"Zürich HB": "ZurichHB", "Bern": "Bern", "Olten": "Olten"}


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def window(app: Path = APP) -> dict[str, str]:
    """The data window: period, number of days, measured arrivals and connections per hub,
    from data/app/study.yaml and the build logs of data/app/processed/."""
    study = yaml.safe_load((app / "study.yaml").read_text(encoding="utf-8"))
    start, end = study["data"]["period"]["start"], study["data"]["period"]["end"]
    processed = app / "processed"
    arrivals = json.loads((processed / "arrivals_log.json").read_text(encoding="utf-8"))
    conns = json.loads((processed / "connections_log.json").read_text(encoding="utf-8"))
    pairs = {HUBS[h]: v["pairs"] for h, v in conns["hubs"].items() if h in HUBS}
    out = {
        "WindowStart": _day(start),
        "WindowEnd": _day(end),
        "WindowDays": str((end - start).days + 1),
        "WindowWeeks": str(((end - start).days + 1) // 7),
        "Arrivals": f"{arrivals['rows_out']:,}",
        "Connections": f"{sum(pairs.values()):,}",
    }
    out.update({f"Connections{k}": f"{v:,}" for k, v in pairs.items()})
    # each hub's official minimum transfer time: the station default of the timetable
    # (HRDF UMSTEIGB, transfer.py), which decides which connections the app offers
    official = json.loads((processed / "transfer_times.json").read_text(encoding="utf-8"))
    for hub, key in HUBS.items():
        out[f"Transfer{key}"] = f"{official['hubs'][hub]['umsteigb']['other']:g}"
    meta = processed / "planned" / "meta.json"
    if meta.is_file():
        eck = json.loads(meta.read_text(encoding="utf-8"))["eckdaten"]
        out["TimetableYear"] = str(date.fromisoformat(eck["end"]).year)
    return out


def _pct(x: float) -> str:
    return f"{round(100 * x)}%"


def trip(spec_path: Path = TRIP) -> dict[str, str]:
    """The demo trip as the app answers it (app/data.load on the app window, then the
    journey planner's search and detail page, exactly as app/trip_view.py does): Trip*
    values for the slides. Loads the app's tables (a few minutes the first time)."""
    sys.path.insert(0, str(ROOT / "app"))
    sys.path.insert(0, str(ROOT))
    import data as appdata  # app/data.py
    from urban_computing.assistant import planner

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    d = appdata.load(sample=False)
    conns, cfg = appdata.app_config(d)
    q = planner.PlannerQuery(origin=spec["origin"], destination=spec["destination"],
                             travel_date=date.fromisoformat(spec["travel_date"]),
                             depart_after=spec["depart_after"])  # fmt: skip
    tt = d.planned
    if tt is not None and tt.covers(q.travel_date):
        checks = planner.search_planned(q, tt, d.arrivals, conns, d.vocab, cfg, d.hub_trips,
                                        d.hub_tracks)  # fmt: skip
    else:
        checks = planner.search(q, d.arrivals, conns, d.vocab, cfg, d.hub_trips, d.hub_tracks)
    cards = planner.list_view_model(q, checks)["cards"]
    found = [c for c, card in zip(checks, cards, strict=True)
             if str(card["key"]) == spec["connection"]]  # fmt: skip
    if not found:
        raise SystemExit(f"demo connection {spec['connection']!r} not in the app's results")
    check = found[0]
    vm = planner.detail_view_model(q, check)
    card = next(c for c in cards if str(c["key"]) == spec["connection"])
    f = check.feeder
    delays = f.feeder_delays
    math_ = vm["verdict_math"]
    member = {r["label"]: r["share"] for r in math_["rows"]}
    return {
        "TripFrom": spec["origin"],
        "TripTo": spec["destination"],
        "TripDate": f"{q.travel_date:%a} {_day(q.travel_date)}",
        "TripDep": card["dep"],
        "TripArr": card["arr"],
        "TripFeeder": f.feeder_line,
        "TripConnecting": f.connecting_line,
        "TripHub": f.hub,
        "TripPlanned": f"{f.required_min + f.spare_min:g}",
        "TripMinimum": f"{f.required_min:g}",
        "TripDays": str(check.change_days),
        "TripKept": str(check.change_made),
        # days with less real change time than the official minimum: the buckets below it
        # (FeederEvidence: the buckets at or above the minimum have tone "good")
        "TripBelowMinimum": str(sum(b.days for b in f.buckets if b.tone != "good")),
        "TripShareLost": f"{check.p_miss:.2f}",
        "TripShareLostPct": _pct(check.p_miss),
        "TripVerdict": vm["verdict"]["label"],
        "TripMembershipChosen": f"{max(member.values()):.2f}",
        "TripFeederPunctualDays": str(sum(1 for x in delays if x < 3)),
        "TripFeederDays": str(len(delays)),
        "TripHeadline": vm["verdict_headline"],
        "TripWhy": vm["why"][0]["sentence"] if vm.get("why") else "",
        "TripPlanB": vm.get("plan_b_line") or "",
        "TripRecent": vm.get("verdict_note") or "",
        "TripHalfLife": f"{check.half_life_days:g}" if check.half_life_days else "",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--app", type=Path, default=APP, help="the app's data dir (data/app)")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-trip", action="store_true", help="skip the demo trip (fast)")
    args = ap.parse_args(argv)
    if not (args.app / "study.yaml").is_file():
        print(f"{args.app}/study.yaml missing: build the app window first (make app-data)",
              file=sys.stderr)  # fmt: skip
        return 1
    values = window(args.app)
    if not args.no_trip:
        values |= trip()
    args.out.write_text(json.dumps(values, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}"
          f" ({len(values)} values)")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
