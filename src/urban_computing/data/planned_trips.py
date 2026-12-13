"""The timetable the passenger will travel on (UC-101, D-040): rail trips of an HRDF release.

From FPLAN (HaCon HRDF 5.40, as `data/transfer_times.scan_fplan`): every trip with at least
two stops among `rail_stops` (the stations of the Ist-Daten history), one row per (trip, rail
stop) with planned arrival / departure (minutes after midnight of the trip's operating day)
and the bit fields of the *A VE sections covering that stop. The line name is the *G
category plus the *L line number ("IC" + "1" = "IC1", "S" + "52" = "S52"), the naming of the
Ist-Daten. Repeated trips (Takt) are skipped as in `scan_fplan`. Pass-throughs (a time with
`-`) are dropped. Output in `out_dir`:

- `stops.parquet`: trip_key, trip_no (leading zeros stripped, as `itinerary.train_number`),
  admin, line, stop (HRDF number = Ist stop_id), route_index, arr_min, dep_min, bitfields;
- `meta.json`: ECKDATEN period, release file, SHA-256, counts;
- `transfer.json`: official minimum transfer times at `hubs` (UMSTEIGB stop default and the
  UMSTEIGZ trip pairs at them), for the "offered" rule on the new timetable.

`Timetable.on(day)` gives the stop rows running that day.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from urban_computing.data.transfer_times import (
    _col,
    _member_stream,
    _route_index,
    hrdf_minutes,
    parse_bitfeld,
    parse_eckdaten,
    parse_umsteigb,
    parse_umsteigz,
    runs_on,
)

STOPS_FILE, META_FILE, TRANSFER_FILE = "stops.parquet", "meta.json", "transfer.json"


def scan_rail_trips(lines, rail_stops: set[str]) -> tuple[list[dict], dict]:
    """Rows of `stops.parquet` (without the parquet types) and counts, from FPLAN lines."""
    rows: list[dict] = []
    counts = {"trips": 0, "rail_trips": 0, "takt_skipped": 0, "ve_unresolved": 0}
    trip: dict | None = None
    key = 0

    def flush(t: dict | None) -> None:
        nonlocal key
        if t is None:
            return
        route = [line[:7] for line in t["route"]]
        if sum(stop in rail_stops for stop in route) < 2:
            return
        if t["takt"]:
            counts["takt_skipped"] += 1
            return
        counts["rail_trips"] += 1
        key += 1
        sections = []
        for start, end, bitfield in t["ve"] or [("", "", "")]:
            first = _route_index(start, route, last=False)
            last = _route_index(end, route, last=True)
            if first is None or last is None:
                counts["ve_unresolved"] += 1
                continue
            sections.append((first, last, bitfield or ""))
        line = f"{t['category']}{t['line_no']}" if t["line_no"] else t["category"]
        for index, raw in enumerate(t["route"]):
            stop = route[index]
            arr_field, dep_field = _col(raw, 30, 35), _col(raw, 37, 42)
            if stop not in rail_stops or "-" in arr_field + dep_field:
                continue
            rows.append({
                "trip_key": key,
                "trip_no": t["trip_no"].lstrip("0") or "0",
                "admin": t["admin"],
                "category": t["category"],
                "line": line,
                "stop": stop,
                "route_index": index,
                "arr_min": hrdf_minutes(arr_field),
                "dep_min": hrdf_minutes(dep_field),
                "bitfields": [b for first, last, b in sections if first <= index <= last],
            })  # fmt: skip

    for raw in lines:
        line = raw.rstrip("\r\n")
        if line.startswith("*Z"):
            flush(trip)
            counts["trips"] += 1
            trip = {
                "trip_no": _col(line, 4, 9),
                "admin": _col(line, 11, 16),
                "takt": _col(line, 24, 26).strip().strip("0"),
                "category": "",
                "line_no": "",
                "ve": [],
                "route": [],
            }
        elif trip is None or not line.strip() or line.startswith("%"):
            continue
        elif line.startswith("*G"):
            trip["category"] = _col(line, 4, 6).strip()
        elif line.startswith("*L"):
            trip["line_no"] = _col(line, 4, 11).strip()
        elif line.startswith("*A VE"):
            trip["ve"].append(
                (_col(line, 7, 13).strip(), _col(line, 15, 21).strip(), _col(line, 23, 28).strip())
            )
        elif not line.startswith("*"):
            trip["route"].append(line)
    flush(trip)
    return rows, counts


def parse_zugart_classes(lines) -> dict[str, int]:
    """ZUGART: category code (cols 1-3) -> product class (col 6), e.g. EC -> 1, B -> 6.
    Classes 0 and 1 are the IC classes of UMSTEIGB's first column ([norm] §8.1)."""
    out = {}
    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line or line.startswith(("*", "<", "%")) or len(line) < 6:
            continue
        code, cls = line[0:3].strip(), line[5:6]
        if code and cls.isdigit():
            out[code] = int(cls)
    return out


def _sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def build(zip_path: Path, rail_stops: set[str], hubs: dict[str, str], out_dir: Path) -> Path:
    """Scan the HRDF release `zip_path` into `out_dir` (see module docstring). `hubs`: hub
    name -> HRDF stop number. Returns out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, counts = scan_rail_trips(_member_stream(zip_path, "FPLAN"), rail_stops)
    frame = pd.DataFrame(rows)
    frame.to_parquet(out_dir / STOPS_FILE, index=False)
    bitfields = parse_bitfeld(_member_stream(zip_path, "BITFELD"))
    eck = parse_eckdaten(_member_stream(zip_path, "ECKDATEN"))
    numbers = set(hubs.values())
    umsteigb = parse_umsteigb(_member_stream(zip_path, "UMSTEIGB"))
    pairs = [
        p for p in parse_umsteigz(_member_stream(zip_path, "UMSTEIGZ")) if p["stop"] in numbers
    ]
    transfer = {
        "network_default": umsteigb.get("9999999"),
        "hubs": {name: umsteigb.get(number) for name, number in hubs.items()},
        "hub_numbers": hubs,
        "pairs": pairs,
    }
    (out_dir / TRANSFER_FILE).write_text(json.dumps(transfer, indent=1) + "\n", encoding="utf-8")
    meta = {
        "eckdaten": eck,
        "classes": parse_zugart_classes(_member_stream(zip_path, "ZUGART")),
        "release": zip_path.name,
        "sha256": _sha256(zip_path),
        "counts": {**counts, "rows": len(frame)},
        "bitfields": bitfields,
    }
    (out_dir / META_FILE).write_text(json.dumps(meta) + "\n", encoding="utf-8")
    return out_dir


@dataclass
class Timetable:
    """A built planned timetable (`build` output)."""

    stops: pd.DataFrame
    meta: dict
    transfer: dict

    @classmethod
    def load(cls, directory: Path) -> Timetable | None:
        """The timetable in `directory`, or None if it is not built."""
        if not (Path(directory) / META_FILE).exists():
            return None
        meta = json.loads((Path(directory) / META_FILE).read_text(encoding="utf-8"))
        transfer = json.loads((Path(directory) / TRANSFER_FILE).read_text(encoding="utf-8"))
        return cls(pd.read_parquet(Path(directory) / STOPS_FILE), meta, transfer)

    @property
    def start(self) -> date:
        return date.fromisoformat(self.meta["eckdaten"]["start"])

    @property
    def end(self) -> date:
        return date.fromisoformat(self.meta["eckdaten"]["end"])

    def covers(self, day: date) -> bool:
        return self.start <= day <= self.end

    def on(self, day: date) -> pd.DataFrame:
        """Stop rows of the trips that run on `day` at that stop (any covering *A VE bit
        field runs; none = every day). Evaluated once per distinct bit-field set, cached
        per day."""
        cache = self.__dict__.setdefault("_days", {})
        if day in cache:
            return cache[day]
        offset = (day - self.start).days
        bits = self.meta["bitfields"]
        sets = self.__dict__.get("_sets")
        if sets is None:
            sets = self.stops["bitfields"].map(lambda f: ",".join(f) if f is not None else "")
            self.__dict__["_sets"] = sets
        runs = {}
        for combo in sets.unique():
            fields = [f for f in combo.split(",")] if combo else []
            runs[combo] = not fields or any(runs_on(bits, f or None, offset) for f in fields)
        mask = sets.map(runs).astype(bool)
        out = self.stops.loc[mask].drop(columns=["bitfields"]).reset_index(drop=True)
        cache.clear()  # one day at a time is enough for a search
        cache[day] = out
        return out

    def minimum(
        self, hub: str, trip1: str, admin1: str, cat1: str, trip2: str, admin2: str, cat2: str
    ) -> float | None:
        """Official minimum transfer time at `hub` for the trip pair: an UMSTEIGZ pair entry,
        else the hub's UMSTEIGB default (IC column if both categories are product class 0 or
        1, else the other column), else the network default."""
        number = self.transfer["hub_numbers"].get(hub)
        for p in self.transfer["pairs"]:
            if (p["stop"] == number and p["trip1"].lstrip("0") == trip1 and p["admin1"] == admin1
                    and p["trip2"].lstrip("0") == trip2 and p["admin2"] == admin2):  # fmt: skip
                return float(p["minutes"])
        default = self.transfer["hubs"].get(hub) or self.transfer.get("network_default")
        if not default:
            return None
        classes = self.meta.get("classes") or {}
        ic = classes.get(cat1, 9) <= 1 and classes.get(cat2, 9) <= 1
        return float(default["ic_ic"] if ic else default["other"])


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]
