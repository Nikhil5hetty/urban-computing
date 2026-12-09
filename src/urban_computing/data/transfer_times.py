"""Official minimum transfer times from the HRDF timetable (UC-076, D-033).

Source: opentransportdata.swiss "Timetable 2026 (HRDF)", the release of 29 Sep 2026
(`data/download.py: HRDF_*`). Column layouts follow the format the files declare in
ECKDATEN, HaCon "HAFAS Rohdatenformat" version 5.40.41 (24 Jan 2019), cited as [norm]:

- UMSTEIGB stop-level transfer times, [norm] §8.1 p. 209
- UMSTEIGV transfer times between administrations (operators), [norm] §8.2 p. 211
- UMSTEIGL line- and direction-related transfer times, [norm] §8.3 p. 212-213
- UMSTEIGZ trip-pair transfer times, [norm] §8.5 p. 217-218
- precedence of the four files, [norm] §8 p. 208
- METABHF transfers and stop groups, [norm] §6.10.1 p. 117 and §6.10.2 p. 126
- BITFELD operating-day bit fields, [norm] §5.2 p. 35
- FPLAN trips: *Z (§7.1.2), *A VE (§7.1.3) and route lines (§7.1)

The Swiss realisation guide (SKI "HRDF-Realisierungsvorgaben" V 2.0.7, 28 May 2024) refers
to the norm for these layouts. It adds that FPLAN carries each trip's Swiss Journey ID as an
`*I JY` info text (§7.1.3), which is how a journey of the Ist-Daten (`journey_id` = SJYID) is
matched to an HRDF trip (D-033).

Columns in the norm are 1-based and inclusive. Every separator column the norm defines as
blank is checked, so a layout mismatch raises `LayoutError` instead of producing wrong values.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

HRDF_FORMAT = "5.40.41"
NOT_OFFERED = 999  # UMSTEIGZ value read as "transfer not offered" (inference, D-033)
DEFAULT_STOP = "9999999"  # UMSTEIGB line with the network default ([norm] §8.1)
ALL_STOPS = "@@@@@@@"  # global UMSTEIGV / UMSTEIGL rule ([norm] §8.2, §8.3)
TIME_TOLERANCE_MIN = 1  # planned time of a matched trip at the hub, +-1 minute (D-033)
_SEVEN_DIGITS = re.compile(r"^[0-9]{7}$")


class LayoutError(ValueError):
    """A line does not follow the HRDF column layout."""


def _col(line: str, first: int, last: int) -> str:
    """Columns first..last (1-based, inclusive) of a fixed-width HRDF line."""
    return line[first - 1 : last]


def _blank(line: str, file: str, *columns: int) -> None:
    for column in columns:
        if len(line) >= column and line[column - 1] != " ":
            raise LayoutError(f"{file}: column {column} is not blank in {line!r}")


def _records(lines: Iterable[str]) -> Iterator[str]:
    for raw in lines:
        line = raw.rstrip("\r\n")
        if line.strip() and not line.startswith("%"):
            yield line


# ---------------------------------------------------------------------------- transfer files


def parse_umsteigb(lines: Iterable[str]) -> dict[str, dict]:
    """[norm] §8.1: cols 1-7 stop (9999999 = network default), 9-10 minutes IC to IC
    (product classes 0/1), 12-13 minutes for all other combinations, 15ff name."""
    out = {}
    for line in _records(lines):
        _blank(line, "UMSTEIGB", 8, 11, 14)
        out[_col(line, 1, 7)] = {
            "ic_ic": int(_col(line, 9, 10)),
            "other": int(_col(line, 12, 13)),
            "name": line[14:].strip(),
        }
    return out


def parse_umsteigv(lines: Iterable[str]) -> list[dict]:
    """[norm] §8.2: cols 1-7 stop or @@@@@@@, 9-14 administration 1, 16-21 administration 2,
    23-24 minimum transfer minutes, 26ff name."""
    out = []
    for line in _records(lines):
        _blank(line, "UMSTEIGV", 8, 15, 22, 25)
        out.append(
            {
                "stop": _col(line, 1, 7),
                "admin1": _col(line, 9, 14),
                "admin2": _col(line, 16, 21),
                "minutes": int(_col(line, 23, 24)),
            }
        )
    return out


def parse_umsteigl(lines: Iterable[str]) -> list[dict]:
    """[norm] §8.3: cols 1-7 stop or @@@@@@@, 9-14 admin 1, 16-18 category 1, 20-27 line 1
    (`*` = any; `#` = line id of file LINIE), 29 direction 1 (`*` = any), 31-36 admin 2,
    38-40 category 2, 42-49 line 2, 51 direction 2, 53-55 minutes, 56 `!` = guaranteed."""
    out = []
    for line in _records(lines):
        _blank(line, "UMSTEIGL", 8, 15, 19, 28, 30, 37, 41, 50, 52)
        out.append(
            {
                "stop": _col(line, 1, 7),
                "admin1": _col(line, 9, 14).strip(),
                "category1": _col(line, 16, 18).strip(),
                "line1": _col(line, 20, 27).strip(),
                "direction1": _col(line, 29, 29).strip(),
                "admin2": _col(line, 31, 36).strip(),
                "category2": _col(line, 38, 40).strip(),
                "line2": _col(line, 42, 49).strip(),
                "direction2": _col(line, 51, 51).strip(),
                "minutes": int(_col(line, 53, 55)),
                "guaranteed": _col(line, 56, 56) == "!",
            }
        )
    return out


def parse_umsteigz(lines: Iterable[str]) -> list[dict]:
    """[norm] §8.5: cols 1-7 stop, 9-14 trip number 1, 16-21 admin 1, 23-28 trip number 2,
    30-35 admin 2, 37-39 minutes (999 kept), 40 `!` = guaranteed, 42-47 bit field (optional;
    the days refer to the departure of trip 2 at the stop)."""
    out = []
    for line in _records(lines):
        _blank(line, "UMSTEIGZ", 8, 15, 22, 29, 36, 41)
        out.append(
            {
                "stop": _col(line, 1, 7),
                "trip1": _col(line, 9, 14),
                "admin1": _col(line, 16, 21),
                "trip2": _col(line, 23, 28),
                "admin2": _col(line, 30, 35),
                "minutes": int(_col(line, 37, 39)),
                "guaranteed": _col(line, 40, 40) == "!",
                "bitfield": _col(line, 42, 47).strip() or None,
            }
        )
    return out


def parse_metabhf(lines: Iterable[str]) -> dict:
    """[norm] §6.10.1: transfer lines (cols 1-7 stop 1, 9-15 stop 2, 17-19 minutes, optional
    `S` + seconds in 20-22) with `*A` attribute lines (cols 4-5) for the transfer above;
    §6.10.2: group lines (cols 1-7 group, col 8 `:`, then member stops)."""
    transfers, groups, last = [], {}, None
    for line in _records(lines):
        if line.startswith("*"):
            if line.startswith("*A") and last is not None:
                last["attributes"].append(_col(line, 4, 5).strip())
            continue
        if _col(line, 8, 8) == ":":
            groups[_col(line, 1, 7)] = line[8:].split()
            last = None
            continue
        _blank(line, "METABHF", 8, 16)
        last = {
            "from": _col(line, 1, 7),
            "to": _col(line, 9, 15),
            "minutes": int(_col(line, 17, 19)),
            "seconds": int(_col(line, 21, 22)) if _col(line, 20, 20) == "S" else 0,
            "attributes": [],
        }
        transfers.append(last)
    return {"transfers": transfers, "groups": groups}


def parse_bahnhof(lines: Iterable[str]) -> dict[str, str]:
    """Stop number (cols 1-7) -> first name (text before the first `$`)."""
    return {
        line[:7]: line[12:].split("$")[0].strip() for line in _records(lines) if line[:7].isdigit()
    }


def parse_betrieb(lines: Iterable[str]) -> dict[str, str]:
    """Administration code -> operator abbreviation (`K`), from BETRIEB_DE:
    `nnnnn K "SBB" ...` lines and `nnnnn : 000011 ...` lines share the number nnnnn."""
    abbr, admins = {}, {}
    for line in _records(lines):
        number, _, rest = line.partition(" ")
        if rest.startswith(":"):
            admins.setdefault(number, []).extend(rest[1:].split())
        elif (match := re.match(r'K "([^"]*)"', rest)) is not None:
            abbr[number] = match.group(1)
    return {admin: abbr[n] for n, codes in admins.items() if n in abbr for admin in codes}


def parse_eckdaten(lines: Iterable[str]) -> dict:
    """ECKDATEN: first and last day of the timetable period (DD.MM.YYYY) and the label line
    `name$created$format$source`."""
    records = list(_records(lines))
    start, end = (datetime.strptime(x[:10], "%d.%m.%Y").date() for x in records[:2])
    label = records[2].split("$") if len(records) > 2 else []
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "label": records[2] if len(records) > 2 else None,
        "created": label[1] if len(label) > 1 else None,
        "format": label[2] if len(label) > 2 else None,
    }


# ---------------------------------------------------------------------------- operating days


def parse_bitfeld(lines: Iterable[str]) -> dict[str, str]:
    """[norm] §5.2: cols 1-6 bit-field number, 8ff hexadecimal digits (4 days per digit)."""
    out = {}
    for line in _records(lines):
        _blank(line, "BITFELD", 7)
        out[_col(line, 1, 6)] = line[7:].strip()
    return out


def check_bitfield_padding(bitfields: dict[str, str]) -> None:
    """[norm] §5.2: two bits before the first day of the period are fixed to 1.
    Raise LayoutError if a bit field does not start with them (wrong day offset)."""
    for number, digits in bitfields.items():
        if digits and int(digits[0], 16) >> 2 != 0b11:
            raise LayoutError(f"BITFELD {number}: padding bits are not 11")


def runs_on(bitfields: dict[str, str], number: str | None, day_offset: int) -> bool:
    """True if bit field `number` contains the day `day_offset` days after the period
    start. Number None, empty or 000000 = every day ([norm] §7.1.3). Bit index = offset + 2
    (the two padding bits of [norm] §5.2), most significant bit of each digit first."""
    if not number or number == "000000":
        return True
    digits = bitfields.get(number)
    if digits is None:
        raise KeyError(f"unknown bit field {number}")
    if day_offset < 0:
        return False
    index = day_offset + 2
    if index // 4 >= len(digits):
        return False
    return bool((int(digits[index // 4], 16) >> (3 - index % 4)) & 1)


def study_days(config: dict) -> list[date]:
    """Operating days of the study period (config data.period), inclusive."""
    period = config["data"]["period"]
    start, end = (date.fromisoformat(str(period[k])) for k in ("start", "end"))
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def _days(bitfields: dict, number: str | None, period_start: date, days: list[date]) -> list[str]:
    return [d.isoformat() for d in days if runs_on(bitfields, number, (d - period_start).days)]


# ---------------------------------------------------------------------------- FPLAN trips


def hrdf_minutes(field: str) -> int | None:
    """Route-line time [V]HHHMM (hours may exceed 24; `-` = informational, no boarding or
    alighting) -> minutes after midnight of the trip's operating day; blank -> None."""
    text = field.strip().lstrip("+-")
    if not text:
        return None
    value = int(text)
    return (value // 100) * 60 + value % 100


def _route_index(spec: str, stops: list[str], *, last: bool) -> int | None:
    if not spec:
        return len(stops) - 1 if last else 0
    if spec.startswith("#"):
        return int(spec[1:])
    if spec not in stops:
        return None
    return len(stops) - 1 - stops[::-1].index(spec) if last else stops.index(spec)


def scan_fplan(lines: Iterable[str], stops: set[str]) -> tuple[list[dict], dict]:
    """Trips of FPLAN that stop at one of `stops`, one row per (trip, hub stop).

    *Z cols 4-9 trip number, 11-16 administration, 24-26 number of repetitions (Takt; such
    trips are counted and skipped). *A VE cols 7-13 / 15-21 from / to (stop number, `#index`
    or blank), 23-28 bit field. *I JY cols 30-38 info-text number of the Swiss Journey ID.
    Route lines cols 1-7 stop, 30-35 arrival, 37-42 departure. A hub stop's days are the
    bit fields of the *A VE sections that cover its position in the route.
    """
    rows: list[dict] = []
    counts = {"trips": 0, "hub_trips": 0, "takt_skipped": 0, "no_jy": 0, "ve_unresolved": 0}
    trip: dict | None = None

    def flush(t: dict | None) -> None:
        if t is None or not any(line[:7] in stops for line in t["route"]):
            return
        counts["hub_trips"] += 1
        if t["takt"]:
            counts["takt_skipped"] += 1
            return
        if t["jy"] is None:
            counts["no_jy"] += 1
        route = [line[:7] for line in t["route"]]
        sections = []
        for start, end, bitfield in t["ve"] or [("", "", "")]:
            first = _route_index(start, route, last=False)
            last = _route_index(end, route, last=True)
            if first is None or last is None:
                counts["ve_unresolved"] += 1
                continue
            sections.append((first, last, bitfield or None))
        for index, line in enumerate(t["route"]):
            if route[index] not in stops:
                continue
            rows.append(
                {
                    "jy": t["jy"],
                    "trip_no": t["trip_no"],
                    "admin": t["admin"],
                    "stop": route[index],
                    "route_index": index,
                    "arr_min": hrdf_minutes(_col(line, 30, 35)),
                    "dep_min": hrdf_minutes(_col(line, 37, 42)),
                    "bitfields": [b for first, last, b in sections if first <= index <= last],
                }
            )

    for raw in lines:
        line = raw.rstrip("\r\n")
        if line.startswith("*Z"):
            flush(trip)
            counts["trips"] += 1
            _blank(line, "FPLAN *Z", 3, 10)
            trip = {
                "trip_no": _col(line, 4, 9),
                "admin": _col(line, 11, 16),
                "takt": _col(line, 24, 26).strip().strip("0"),
                "ve": [],
                "jy": None,
                "route": [],
            }
        elif trip is None or not line.strip() or line.startswith("%"):
            continue
        elif line.startswith("*A VE"):
            _blank(line, "FPLAN *A VE", 6, 14, 22)
            trip["ve"].append(
                (_col(line, 7, 13).strip(), _col(line, 15, 21).strip(), _col(line, 23, 28).strip())
            )
        elif line.startswith("*I JY"):
            trip["jy"] = _col(line, 30, 38).strip() or None
        elif not line.startswith("*"):
            trip["route"].append(line)
    flush(trip)
    return rows, counts


def jy_texts(lines: Iterable[str], wanted: set[str]) -> dict[str, str]:
    """INFOTEXT: cols 1-9 info-text number, 11ff text; only the numbers in `wanted`."""
    out = {}
    for raw in lines:
        number = raw[:9]
        if number in wanted:
            out[number] = raw[10:].strip()
    return out


# ---------------------------------------------------------------------------- zip members


def _member_lines(zip_path: Path, name: str) -> list[str]:
    with zipfile.ZipFile(zip_path) as bundle:
        return bundle.read(name).decode("utf-8").splitlines()


def _member_stream(zip_path: Path, name: str) -> Iterator[str]:
    with zipfile.ZipFile(zip_path) as bundle, bundle.open(name) as raw:
        yield from io.TextIOWrapper(raw, encoding="utf-8", errors="replace")


def hrdf_hub_numbers(hub_stop_ids: dict[str, list[str]]) -> dict[str, str]:
    """Hub -> its 7-digit stop number (HRDF uses DiDok numbers; SLOIDs are skipped)."""
    out = {}
    for hub, ids in hub_stop_ids.items():
        numbers = sorted({i for i in ids if _SEVEN_DIGITS.match(i)})
        if len(numbers) != 1:
            raise ValueError(f"expected one 7-digit stop number for {hub!r}, got {numbers}")
        out[hub] = numbers[0]
    return out


def build_transfer_times(
    zip_path: Path, hub_numbers: dict[str, str], source: dict, config: dict
) -> dict:
    """transfer_times.json content: source, network default and, per hub, its UMSTEIGB
    value, the UMSTEIGL / UMSTEIGV rules at the stop, the UMSTEIGZ trip-pair rules (999 kept;
    `days` = study days on which the rule's bit field applies, None = every day) and the
    METABHF transfers and groups that contain the stop."""
    eck = parse_eckdaten(_member_lines(zip_path, "ECKDATEN"))
    if eck["format"] and eck["format"] != HRDF_FORMAT:
        raise LayoutError(f"HRDF format {eck['format']} is not {HRDF_FORMAT}")
    umsteigb = parse_umsteigb(_member_lines(zip_path, "UMSTEIGB"))
    umsteigv = parse_umsteigv(_member_lines(zip_path, "UMSTEIGV"))
    umsteigl = parse_umsteigl(_member_lines(zip_path, "UMSTEIGL"))
    umsteigz = parse_umsteigz(_member_lines(zip_path, "UMSTEIGZ"))
    metabhf = parse_metabhf(_member_lines(zip_path, "METABHF"))
    names = parse_bahnhof(_member_lines(zip_path, "BAHNHOF"))
    operators = parse_betrieb(_member_lines(zip_path, "BETRIEB_DE"))
    bitfields = parse_bitfeld(_member_lines(zip_path, "BITFELD"))
    check_bitfield_padding(bitfields)
    if DEFAULT_STOP not in umsteigb:
        raise LayoutError("UMSTEIGB has no network default line 9999999")
    period_start = date.fromisoformat(eck["start"])
    days = study_days(config)
    hubs = {}
    for hub, stop in hub_numbers.items():
        if stop not in umsteigb:
            raise ValueError(f"UMSTEIGB has no entry for {hub} ({stop})")
        rules_z = []
        for rule in (r for r in umsteigz if r["stop"] == stop):
            rule_days = None
            if rule["bitfield"] and rule["bitfield"] != "000000":
                rule_days = _days(bitfields, rule["bitfield"], period_start, days)
            rules_z.append({**{k: v for k, v in rule.items() if k != "stop"}, "days": rule_days})
        admins = {
            a
            for r in [*umsteigv, *umsteigl, *umsteigz]
            if r["stop"] == stop
            for a in (r["admin1"], r["admin2"])
        }
        hubs[hub] = {
            "stop_id": stop,
            "name": names.get(stop),
            "umsteigb": {k: umsteigb[stop][k] for k in ("ic_ic", "other")},
            "umsteigl": [
                {k: v for k, v in r.items() if k != "stop"} for r in umsteigl if r["stop"] == stop
            ],
            "umsteigv": [
                {k: v for k, v in r.items() if k != "stop"} for r in umsteigv if r["stop"] == stop
            ],
            "umsteigz": rules_z,
            "metabhf": {
                "transfers": [
                    {**t, "from_name": names.get(t["from"]), "to_name": names.get(t["to"])}
                    for t in metabhf["transfers"]
                    if stop in (t["from"], t["to"])
                ],
                "groups": {
                    g: members
                    for g, members in metabhf["groups"].items()
                    if stop in members or g == stop
                },
            },
            "operators": {a: operators.get(a) for a in sorted(admins) if "*" not in a},
        }
    return {
        "source": {**source, "eckdaten": eck, "norm": f"HAFAS Rohdatenformat {HRDF_FORMAT}"},
        "network_default": {k: umsteigb[DEFAULT_STOP][k] for k in ("ic_ic", "other")},
        "global_rules": {
            "umsteigv": sum(r["stop"] == ALL_STOPS for r in umsteigv),
            "umsteigl": sum(r["stop"] == ALL_STOPS for r in umsteigl),
            "note": "below the stop default in precedence ([norm] §8), so never used at the hubs",
        },
        "study_days": [d.isoformat() for d in days],
        "hubs": hubs,
    }


def build_hub_trips(zip_path: Path, hub_numbers: dict[str, str], config: dict) -> tuple:
    """(DataFrame, counts): one row per (HRDF trip, hub, study day) with the trip's SJYID,
    trip number, administration and planned minutes at the hub (FPLAN streamed once)."""
    stop_hub = {stop: hub for hub, stop in hub_numbers.items()}
    rows, counts = scan_fplan(_member_stream(zip_path, "FPLAN"), set(stop_hub))
    texts = jy_texts(_member_stream(zip_path, "INFOTEXT_DE"), {r["jy"] for r in rows if r["jy"]})
    bitfields = parse_bitfeld(_member_lines(zip_path, "BITFELD"))
    eck = parse_eckdaten(_member_lines(zip_path, "ECKDATEN"))
    period_start = date.fromisoformat(eck["start"])
    days = study_days(config)
    out = []
    for r in rows:
        sjyid = texts.get(r["jy"]) if r["jy"] else None
        running = {d for b in r["bitfields"] for d in _days(bitfields, b, period_start, days)}
        for day in sorted(running):
            out.append(
                {
                    "sjyid": sjyid,
                    "trip_no": r["trip_no"],
                    "admin": r["admin"],
                    "hub": stop_hub[r["stop"]],
                    "operating_day": date.fromisoformat(day),
                    "arr_min": r["arr_min"],
                    "dep_min": r["dep_min"],
                }
            )
    counts["rows"] = len(out)
    counts["no_sjyid_text"] = sum(1 for r in rows if r["jy"] and r["jy"] not in texts)
    columns = ["sjyid", "trip_no", "admin", "hub", "operating_day", "arr_min", "dep_min"]
    frame = pd.DataFrame(out, columns=columns)
    return frame.astype({"arr_min": "Int64", "dep_min": "Int64"}), counts


# ---------------------------------------------------------------------------- journey match


def hub_events(interim_dir: Path, hub_stop_ids: dict[str, list[str]], config: dict) -> pd.DataFrame:
    """Planned stop events at the hubs from data/interim/ist (STOP_EVENTS), in the same
    scope as the connection builder (period, products, no additional trips, no pass-through):
    hub, operating_day, journey_id, operator_abbr, planned arrival / departure as minutes
    after midnight of the operating day (local wall-clock time, like HRDF)."""
    from urban_computing.data.connections import _stop_key
    from urban_computing.data.schemas import TZ

    files = sorted((interim_dir / "ist").glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No STOP_EVENTS Parquet files in {interim_dir / 'ist'}")
    data = config["data"]
    keys = pd.DataFrame(
        [(hub, k.strip()) for hub, ids in hub_stop_ids.items() for k in ids],
        columns=["hub", "stop_key"],
        dtype="string",
    ).drop_duplicates()

    def minutes(column: str) -> str:
        local = f"timezone('{TZ}', {column})"
        return f"date_diff('minute', CAST(e.operating_day AS TIMESTAMP), {local})"

    with duckdb.connect() as db:
        db.read_parquet([str(p) for p in files]).create_view("stop_events")
        db.register("hub_ids", keys)
        return db.execute(
            f"""
            SELECT coalesce(s.hub, n.hub) AS hub, CAST(e.operating_day AS DATE) AS operating_day,
                   e.journey_id, e.operator_abbr, e.cancelled,
                   {minutes("e.planned_arrival")} AS planned_arr_min,
                   {minutes("e.planned_departure")} AS planned_dep_min
            FROM stop_events e
            LEFT JOIN hub_ids s ON s.stop_key = {_stop_key("e.sloid")}
            LEFT JOIN hub_ids n ON n.stop_key = {_stop_key("e.stop_id")}
            WHERE coalesce(s.hub, n.hub) IS NOT NULL
              AND CAST(e.operating_day AS DATE) BETWEEN ?::DATE AND ?::DATE
              AND e.product IN (SELECT unnest(?))
              AND (NOT ? OR NOT e.additional_trip)
              AND (NOT ? OR NOT e.pass_through)
              AND (e.planned_arrival IS NOT NULL OR e.planned_departure IS NOT NULL)
            ORDER BY hub, operating_day, journey_id
            """,
            [
                str(data["period"]["start"]),
                str(data["period"]["end"]),
                data["scope_products"],
                data["exclude_additional_trips"],
                data["exclude_pass_through"],
            ],
        ).df()


def as_date(values: pd.Series) -> pd.Series:
    """Dates as `datetime.date` objects (Parquet / DuckDB give dates or timestamps)."""
    return pd.to_datetime(values).dt.date


def match_journeys(events: pd.DataFrame, trips: pd.DataFrame) -> pd.DataFrame:
    """Match each hub stop event to an HRDF trip (D-033): same SJYID (`journey_id`), same
    hub and operating day (bit field), and every planned time the event has within
    +-1 minute of the trip's time at the hub. `matched` = exactly one candidate trip
    (trip_no, admin). An event that occurs twice for one (hub, day, journey) is unmatched.
    Returns one row per (hub, operating_day, journey_id) with trip_no / admin if matched."""
    keys = ["hub", "operating_day", "journey_id"]
    ev = events.copy()
    ev["operating_day"] = as_date(ev["operating_day"])
    trips = trips.assign(operating_day=as_date(trips["operating_day"]))
    ev["n_events"] = ev.groupby(keys)["journey_id"].transform("size")
    ev = ev.drop_duplicates(keys)
    cand = ev.merge(
        trips.rename(columns={"sjyid": "journey_id"}),
        on=keys,
        how="inner",
    )
    ok = pd.Series(True, index=cand.index)
    for mine, theirs in (("planned_arr_min", "arr_min"), ("planned_dep_min", "dep_min")):
        have = cand[mine].notna()
        diff = (cand[mine].astype("float64") - cand[theirs].astype("float64")).abs()
        ok &= ~have | (diff <= TIME_TOLERANCE_MIN)
    cand = cand.loc[ok, [*keys, "trip_no", "admin"]].drop_duplicates()
    n = cand.groupby(keys).size().rename("n_candidates")
    unique = cand.merge(n, left_on=keys, right_index=True)
    unique = unique.loc[unique["n_candidates"] == 1]
    out = ev.merge(n, left_on=keys, right_index=True, how="left").merge(
        unique[[*keys, "trip_no", "admin"]], on=keys, how="left"
    )
    out["n_candidates"] = out["n_candidates"].fillna(0).astype(int)
    out["matched"] = out["trip_no"].notna() & (out["n_events"] == 1)
    out.loc[~out["matched"], ["trip_no", "admin"]] = None
    return out.drop(columns=["n_events"]).reset_index(drop=True)


def match_report(journeys: pd.DataFrame) -> dict:
    """Share of hub arrivals (events with a planned arrival) and departures matched to
    exactly one HRDF trip, per hub and overall (D-033: >= 0.95 -> "applied", else
    "partly applied"; match-dependent rules apply wherever a match exists)."""

    def rate(rows: pd.DataFrame) -> dict:
        n = len(rows)
        k = int(rows["matched"].sum())
        return {"n": n, "matched": k, "rate": k / n if n else None}

    out = {"hubs": {}}
    arrivals = journeys.loc[journeys["planned_arr_min"].notna()]
    departures = journeys.loc[journeys["planned_dep_min"].notna()]
    for hub in sorted(journeys["hub"].unique()):
        out["hubs"][hub] = {
            "arrivals": rate(arrivals.loc[arrivals["hub"] == hub]),
            "departures": rate(departures.loc[departures["hub"] == hub]),
        }
    out["arrivals"] = rate(arrivals)
    out["departures"] = rate(departures)
    overall = out["arrivals"]["rate"]
    out["status"] = "applied" if overall is not None and overall >= 0.95 else "partly applied"
    return out


def write_outputs(
    zip_path: Path,
    interim_dir: Path,
    hub_stop_ids: dict[str, list[str]],
    config: dict,
    out_dir: Path,
    source: dict,
) -> dict[str, Path]:
    """Write transfer_times.json, hrdf_hub_trips.parquet, hub_journeys.parquet and
    hub_journeys_log.json (match report and FPLAN counts) into out_dir."""
    numbers = hrdf_hub_numbers(hub_stop_ids)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "transfer_times": out_dir / "transfer_times.json",
        "hub_trips": out_dir / "hrdf_hub_trips.parquet",
        "hub_journeys": out_dir / "hub_journeys.parquet",
        "log": out_dir / "hub_journeys_log.json",
    }
    tt = build_transfer_times(zip_path, numbers, source, config)
    paths["transfer_times"].write_text(
        json.dumps(tt, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    trips, counts = build_hub_trips(zip_path, numbers, config)
    trips.to_parquet(paths["hub_trips"], index=False)
    journeys = match_journeys(hub_events(interim_dir, hub_stop_ids, config), trips)
    journeys.to_parquet(paths["hub_journeys"], index=False)
    log = {
        "match": match_report(journeys),
        "fplan": counts,
        "versions": {"duckdb": duckdb.__version__, "pandas": pd.__version__},
    }
    paths["log"].write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")
    return paths


def load_transfer_times(path: Path) -> dict:
    """Read transfer_times.json."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------- fixture


def synthetic_hrdf(zip_path: Path) -> Path:
    """Write a tiny HRDF zip that matches the synthetic Ist-Daten fixture
    (data/synthetic.py; tests/fixtures/ist_sample). Values are made up for tests: stop
    defaults Zürich HB 7, Bern 6, Olten 5 (as in the real file), a Zürich HB line rule
    IC1 -> S3 of 3 min, two UMSTEIGZ pairs (999 and 2), a Bern operator rule and one walk
    transfer. Every fixture journey is an FPLAN trip whose `*I JY` text is its fixture
    journey id, except the Zürich HB arrival `fixture:IC1:24:A` (left out, so the match rate
    is below 1)."""
    start = date(2025, 12, 14)

    def bits(day: date) -> str:
        index = (day - start).days + 2
        value = [1, 1] + [0] * 382
        value[index] = 1
        return "".join(f"{int(''.join(map(str, value[i : i + 4])), 2):X}" for i in range(0, 384, 4))

    def hhmm(minutes: int) -> str:
        return f" {minutes // 60:03d}{minutes % 60:02d}"

    def route(stop: str, name: str, arr: int | None, dep: int | None) -> str:
        line = f"{stop} {name:<21}" + (hhmm(arr) if arr is not None else " " * 6)
        return line + " " + (hhmm(dep) if dep is not None else " " * 6)

    fplan, infotext, number = [], [], 0
    oct1 = date(2026, 10, 1)

    def trip(trip_no: int, jy: str, stop: str, name: str, *, arrive: int | None, depart: int | None,
             day: date) -> None:  # fmt: skip
        nonlocal number
        fplan.append(f"*Z {trip_no:06d} 000011   101")
        fplan.append(f"*G IC  {stop} {stop}")
        fplan.append("*A VE" + " " * 17 + f"{day.day:06d}")
        fplan.append("*I JY" + " " * 24 + f"{number:09d}")
        if arrive is not None:
            fplan.append(route("8500001", "Origin", None, arrive - 30))
            fplan.append(route(stop, name, arrive, None))
        else:
            fplan.append(route(stop, name, None, depart))
            fplan.append(route("8500002", "Destination", depart + 30, None))
        infotext.append(f"{number:09d} {jy}")
        number += 1

    hubs = {"zurich": ("8503000", "Zürich HB"), "olten": ("8500218", "Olten")}
    for index in range(25):  # Zürich HB IC1 -> S3, 4-min planned gap (data/synthetic.py)
        slot, day = divmod(index, 3)
        minute = 6 * 60 + 20 * slot
        when = oct1 + timedelta(days=day)
        if index != 24:
            trip(1000 + index, f"fixture:IC1:{index}:A", *hubs["zurich"], arrive=minute,
                 depart=None, day=when)  # fmt: skip
        trip(2000 + index, f"fixture:IC1:{index}:B", *hubs["zurich"], arrive=None,
             depart=minute + 4, day=when)  # fmt: skip
    for index, gap in enumerate((1, 2, 4, 15, 16, 4)):  # Olten S3 -> S9
        slot, day = divmod(index, 3)
        minute = 11 * 60 + 20 * slot
        when = oct1 + timedelta(days=day)
        trip(3000 + index, f"fixture:S3:{index}:A", *hubs["olten"], arrive=minute, depart=None,
             day=when)  # fmt: skip
        trip(4000 + index, f"fixture:S3:{index}:B", *hubs["olten"], arrive=None,
             depart=minute + gap, day=when)  # fmt: skip

    members = {
        "ECKDATEN": "14.12.2025\n12.12.2026\nFahrplan 2026$29.09.2026 21:05:22$5.40.41$fixture\n",
        "BITFELD": "".join(f"{d:06d} {bits(oct1 + timedelta(days=d - 1))}\n" for d in (1, 2, 3)),
        "UMSTEIGB": "9999999 02 02 STANDARD\n8500218 05 05 Olten\n8503000 07 07 Zürich HB\n"
        "8507000 06 06 Bern\n",
        "UMSTEIGV": "@@@@@@@ 000011 000011 02\n8507000 000088 000088 03 Bern\n",
        "UMSTEIGL": "8503000 000011 IC  1        * 000011 S   3        * 003  Zürich HB\n"
        "8503000 000011 S   12       * 000011 S   14       * 010  Zürich HB\n",
        "UMSTEIGZ": "8503000 001000 000011 002000 000011 999         Zürich HB\n"
        "8503000 001001 000011 002001 000011 002  000002 Zürich HB\n",
        "METABHF": "8500218 8572352 005\n*A Y\n8572352 8500218 005\n*A Y\n"
        "8500218:  8500218  8572352\n",
        "BAHNHOF": "8500218     Olten$<1>\n8503000     Zürich HB$<1>\n8507000     Bern$<1>\n"
        "8572352     Olten, Bahnhof$<1>\n",
        "BETRIEB_DE": '00414 K "SBB" L "SBB" V "Schweizerische Bundesbahnen SBB"\n'
        "00414 : 000011\n"
        '00370 K "RBS" L "RBS" V "Regionalverkehr Bern-Solothurn"\n00370 : 000088\n',
        "FPLAN": "\n".join(fplan) + "\n",
        "INFOTEXT_DE": "\n".join(infotext) + "\n",
    }
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, text in members.items():
            bundle.writestr(name, text)
    return zip_path
