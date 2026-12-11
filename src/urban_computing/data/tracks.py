"""Planned tracks of hub journeys from the HRDF file GLEISE_LV95 (UC-086, D-035 proposed).

Source: the same pinned HRDF release as UC-076 (`data/download.py: HRDF_*`), member
`GLEISE_LV95` (36.3 M lines, 1.6 GB, streamed once; only the lines of the hub stops are
kept). The layout below was inferred from the file on 11 Dec 2026; the field meanings are
TODO(verify) against HaCon "HAFAS Rohdatenformat" 5.40.41 (file GLEISE) and the SKI
realisation guide V 2.0.7. Columns are 1-based and inclusive, as in `transfer_times.py`.

Assignment line (a trip uses a track reference at a stop on the days of a bit field)::

    8507000 000809 000011 #0000003 0756 292117
    cols 1-7 stop, 9-14 trip number, 16-21 administration, 23-30 track reference `#nnnnnnn`,
    32-35 time HHMM (optional; present when a trip has several rows at the stop, e.g. arrival
    and departure), 37-42 bit field number (optional; blank = every day, [norm] §7.1.3).

Definition lines (per stop; references are local to the stop)::

    8507000 #0000041 G '13'                              track
    8507000 #0000041 A 'A-C'                             sectors
    8507000 #0000041 g A ch:1:sloid:7000:6:13            platform SLOID (last token)
    8507000 #0000041 k 2599930.15072 1199800.46788 540   LV95 E, N (third value unknown)
    cols 1-7 stop, 9-16 reference, 18 kind, 20ff value.

A journey of `hub_journeys.parquet` (UC-076, matched to one HRDF trip) gets, per operating day,
the assignment rows of its (stop, trip number, administration) whose bit field contains the
day (`transfer_times.runs_on`). Rows are grouped by their time column; a group whose
references resolve to different tracks is ambiguous and left out (counted in the log).
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pandas as pd

from urban_computing.data.transfer_times import (
    LayoutError,
    _blank,
    _col,
    _member_lines,
    _member_stream,
    as_date,
    check_bitfield_padding,
    parse_bitfeld,
    parse_eckdaten,
    runs_on,
)

GLEISE_MEMBER = "GLEISE_LV95"

# Output schema of data/processed/hub_tracks.parquet (pandas dtypes; "date" = datetime.date
# objects written as Parquet date32). One row per (hub, operating_day, journey_id, hrdf_time).
HUB_TRACKS_SCHEMA: dict[str, str] = {
    "hub": "str",
    "operating_day": "date",
    "journey_id": "str",
    "trip_no": "str",
    "admin": "str",
    "hrdf_time": "str",  # "HHMM" or None
    "track": "str",
    "sectors": "str",  # or None
    "platform_sloid": "str",  # or None
    "lv95_e": "float64",  # metres (LV95 east), or NaN
    "lv95_n": "float64",  # metres (LV95 north), or NaN
}
HUB_TRACKS_KEY = ["hub", "operating_day", "journey_id", "hrdf_time"]
RESOLVE_COUNTS = (
    "journeys_no_gleise_row",  # matched journey, no assignment row on its day
    "journeys_timed_and_untimed",  # rows with and without the time column on one day
    "rows_without_definition",  # reference without a G (track) line at the stop
    "rows_ambiguous",  # one (journey, day, time) with references to different definitions
)


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    return value


def parse_gleise(lines: Iterable[str], stops: set[str]) -> tuple[list[dict], dict, Counter]:
    """Read GLEISE lines and keep only those of `stops` (7-digit stop numbers).

    Returns (assignments, definitions, counts):
    - assignments: dicts stop, trip_no, admin, ref ("#nnnnnnn"), time ("HHMM" or None),
      bitfield (6 digits or None = every day);
    - definitions: {(stop, ref): {"track", "sectors", "platform_sloid", "lv95_e", "lv95_n"}}
      with only the kinds present (G, A, g, k); lv95 values in metres;
    - counts: lines read, kept assignment / definition lines, unknown definition kinds.
    Raises LayoutError on a kept line that does not follow the inferred layout.
    """
    assignments: list[dict] = []
    definitions: dict[tuple[str, str], dict] = defaultdict(dict)
    counts: Counter = Counter()
    for raw in lines:
        counts["lines"] += 1
        stop = raw[:7]
        if stop not in stops:
            continue
        line = raw.rstrip()
        if not line or line.startswith("%"):
            continue
        if _col(line, 9, 9) == "#":
            _blank(line, "GLEISE", 8, 17, 19)
            ref, kind, value = _col(line, 9, 16), _col(line, 18, 18), line[19:].strip()
            entry = definitions[(stop, ref)]
            if kind == "G":
                entry["track"] = _unquote(value)
            elif kind == "A":
                entry["sectors"] = _unquote(value)
            elif kind == "g":
                entry["platform_sloid"] = value.split()[-1]
            elif kind == "k":
                east, north = value.split()[:2]
                entry["lv95_e"], entry["lv95_n"] = float(east), float(north)
            else:
                counts[f"definition_kind_{kind}"] += 1
                continue
            counts["definition_lines"] += 1
            continue
        _blank(line, "GLEISE", 8, 15, 22, 31, 36)
        ref = _col(line, 23, 30)
        if not ref.startswith("#") or not ref[1:].isdigit():
            raise LayoutError(f"GLEISE: no track reference in columns 23-30 of {line!r}")
        time = _col(line, 32, 35).strip() or None
        bitfield = _col(line, 37, 42).strip() or None
        if time is not None and not (len(time) == 4 and time.isdigit()):
            raise LayoutError(f"GLEISE: time in columns 32-35 is not HHMM in {line!r}")
        assignments.append(
            {
                "stop": stop,
                "trip_no": _col(line, 9, 14),
                "admin": _col(line, 16, 21),
                "ref": ref,
                "time": time,
                "bitfield": bitfield,
            }
        )
        counts["assignment_lines"] += 1
    return assignments, dict(definitions), counts


def resolve_tracks(
    journeys: pd.DataFrame,
    assignments: list[dict],
    definitions: dict,
    bitfields: dict[str, str],
    period_start: date,
    hub_numbers: dict[str, str],
) -> tuple[pd.DataFrame, dict]:
    """Planned track of each matched hub journey per operating day.

    `journeys`: hub_journeys.parquet rows (hub, operating_day, journey_id, trip_no, admin,
    matched); only matched rows are used. `period_start`: first day of the HRDF period
    (ECKDATEN); day offset = (operating_day - period_start) in days. `hub_numbers`: hub name
    -> 7-digit stop number. Returns (DataFrame with HUB_TRACKS_SCHEMA sorted by
    HUB_TRACKS_KEY, counts dict).
    """
    index: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for a in assignments:
        index[(a["stop"], a["trip_no"], a["admin"])].append(a)
    counts: Counter = Counter(dict.fromkeys(RESOLVE_COUNTS, 0))
    rows = []
    matched = journeys.loc[journeys["matched"].astype(bool)]
    for hub, day, journey_id, trip_no, admin in zip(
        matched["hub"],
        as_date(matched["operating_day"]),
        matched["journey_id"],
        matched["trip_no"],
        matched["admin"],
        strict=True,
    ):
        stop = hub_numbers[hub]
        offset = (day - period_start).days
        groups: dict[str | None, set[str]] = defaultdict(set)
        for a in index.get((stop, trip_no, admin), ()):
            if runs_on(bitfields, a["bitfield"], offset):
                groups[a["time"]].add(a["ref"])
        if not groups:
            counts["journeys_no_gleise_row"] += 1
            continue
        if None in groups and len(groups) > 1:
            counts["journeys_timed_and_untimed"] += 1
        for time, refs in groups.items():
            found = [definitions.get((stop, ref), {}) for ref in sorted(refs)]
            if any("track" not in d for d in found):
                counts["rows_without_definition"] += 1
                continue
            distinct = {tuple(sorted(d.items())) for d in found}
            if len(distinct) > 1:
                counts["rows_ambiguous"] += 1
                continue
            d = found[0]
            rows.append(
                {
                    "hub": hub,
                    "operating_day": day,
                    "journey_id": journey_id,
                    "trip_no": trip_no,
                    "admin": admin,
                    "hrdf_time": time,
                    "track": d["track"],
                    "sectors": d.get("sectors"),
                    "platform_sloid": d.get("platform_sloid"),
                    "lv95_e": d.get("lv95_e"),
                    "lv95_n": d.get("lv95_n"),
                }
            )
    frame = pd.DataFrame(rows, columns=list(HUB_TRACKS_SCHEMA))
    frame = frame.astype({"lv95_e": "float64", "lv95_n": "float64"})
    frame = frame.sort_values(HUB_TRACKS_KEY, na_position="first", kind="mergesort")
    frame = frame.reset_index(drop=True)
    covered = frame[["hub", "operating_day", "journey_id"]].drop_duplicates()["hub"].value_counts()
    coverage = {}
    for hub in sorted(set(matched["hub"])):
        n = int((matched["hub"] == hub).sum())
        k = int(covered.get(hub, 0))
        coverage[hub] = {"matched": n, "with_track": k, "share": k / n if n else None}
    return frame, {"coverage": coverage, **dict(sorted(counts.items()))}


def build_hub_tracks(
    zip_path: Path, journeys: pd.DataFrame, hub_numbers: dict[str, str]
) -> tuple[pd.DataFrame, dict]:
    """(hub_tracks frame, log dict) from the HRDF zip (ECKDATEN, BITFELD, GLEISE_LV95
    streamed) and the hub journeys of UC-076."""
    eck = parse_eckdaten(_member_lines(zip_path, "ECKDATEN"))
    bitfields = parse_bitfeld(_member_lines(zip_path, "BITFELD"))
    check_bitfield_padding(bitfields)
    stops = set(hub_numbers.values())
    assignments, definitions, parse_counts = parse_gleise(
        _member_stream(zip_path, GLEISE_MEMBER), stops
    )
    frame, counts = resolve_tracks(
        journeys, assignments, definitions, bitfields, date.fromisoformat(eck["start"]), hub_numbers
    )
    log = {
        "source": {"zip": zip_path.name, "member": GLEISE_MEMBER, "eckdaten": eck},
        "hub_numbers": hub_numbers,
        "rows": len(frame),
        "gleise": dict(sorted(parse_counts.items())),
        "definitions": len(definitions),
        **counts,
    }
    return frame, log


def write_hub_tracks(
    zip_path: Path, journeys_path: Path, hub_numbers: dict[str, str], out_dir: Path
) -> dict[str, Path]:
    """Write hub_tracks.parquet and hub_tracks_log.json (rows, coverage per hub, counts,
    library versions) into out_dir; return their paths."""
    import pyarrow

    journeys = pd.read_parquet(journeys_path)
    frame, log = build_hub_tracks(zip_path, journeys, hub_numbers)
    log["versions"] = {
        "pandas": pd.__version__,
        "pyarrow": pyarrow.__version__,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"tracks": out_dir / "hub_tracks.parquet", "log": out_dir / "hub_tracks_log.json"}
    frame.to_parquet(paths["tracks"], index=False)
    paths["log"].write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return paths
