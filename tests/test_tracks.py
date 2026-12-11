"""UC-086: planned tracks of hub journeys from HRDF GLEISE_LV95.

Fixture lines are written in the layout inferred from the 2026 timetable (no real data is
read); trip numbers and values are made up.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date

import pandas as pd
import pytest

from urban_computing.data import tracks
from urban_computing.data.transfer_times import LayoutError

START = date(2025, 12, 14)
HUBS = {"Zürich HB": "8503000", "Bern": "8507000", "Olten": "8500218"}
DAY1, DAY2, DAY3 = date(2026, 10, 6), date(2026, 10, 7), date(2026, 10, 20)


def bits(*days: date) -> str:
    """Hex bit field with the two padding bits and the given days set."""
    value = [1, 1] + [0] * 382
    for day in days:
        value[(day - START).days + 2] = 1
    return "".join(f"{int(''.join(map(str, value[i : i + 4])), 2):X}" for i in range(0, 384, 4))


BITFELD = [f"000001 {bits(DAY1)}", f"000002 {bits(DAY2, DAY3)}", f"000003 {bits(DAY1, DAY2)}"]

GLEISE = [
    # Bern: S-Bahn trip, track by date (bit field 000001 on DAY1, 000002 on DAY2/DAY3)
    "8507000 016223 000033 #0000013      000001\r\n",
    "8507000 016223 000033 #0000026      000002\r\n",
    # Bern: trip with arrival and departure rows (time column), only DAY1 and DAY2
    "8507000 000809 000011 #0000003 0756 000003",
    "8507000 000809 000011 #0000004 0802 000003",
    # Bern: no bit field = every day
    "8507000 000707 000011 #0000013      ",
    # Bern: reference without a definition
    "8507000 000999 000011 #0000099      000001",
    # Bern: two rows on DAY1 with different tracks and no time -> ambiguous
    "8507000 000555 000011 #0000003      000001",
    "8507000 000555 000011 #0000013      000003",
    # another stop: ignored
    "8500010 000002 000011 #0000001      000001",
    "8500010 #0000001 G '9'",
    "% comment",
    # Bern definitions
    "8507000 #0000013 G '13'",
    "8507000 #0000013 A 'D-F'",
    "8507000 #0000013 g A ch:1:sloid:7000:6:13",
    "8507000 #0000013 k 2599930.15072 1199800.46788 540   ",
    "8507000 #0000026 G '14'",
    "8507000 #0000003 G '2'",
    "8507000 #0000003 g A ch:1:sloid:7000:0:349752",
    "8507000 #0000004 G '2'",
    "8507000 #0000004 A 'A-D'",
    # Olten: trip with a definition but no matched journey
    "8500218 000100 000011 #0000001      ",
    "8500218 #0000001 G '7'",
]


def journeys(rows: list[tuple]) -> pd.DataFrame:
    cols = ["hub", "operating_day", "journey_id", "trip_no", "admin", "matched"]
    return pd.DataFrame(rows, columns=cols)


def resolve(rows: list[tuple]) -> tuple[pd.DataFrame, dict]:
    from urban_computing.data.transfer_times import parse_bitfeld

    assignments, definitions, _ = tracks.parse_gleise(GLEISE, set(HUBS.values()))
    return tracks.resolve_tracks(
        journeys(rows), assignments, definitions, parse_bitfeld(BITFELD), START, HUBS
    )


# ---------------------------------------------------------------------------- parser


def test_parse_keeps_only_requested_stops_and_reads_definitions():
    assignments, definitions, counts = tracks.parse_gleise(GLEISE, {"8507000"})
    assert {a["stop"] for a in assignments} == {"8507000"}
    assert counts["lines"] == len(GLEISE)
    assert counts["assignment_lines"] == 8
    assert definitions[("8507000", "#0000013")] == {
        "track": "13",
        "sectors": "D-F",
        "platform_sloid": "ch:1:sloid:7000:6:13",
        "lv95_e": 2599930.15072,
        "lv95_n": 1199800.46788,
    }
    assert definitions[("8507000", "#0000026")] == {"track": "14"}
    assert ("8500010", "#0000001") not in definitions


def test_parse_time_column_and_blank_bitfield():
    assignments, _, _ = tracks.parse_gleise(GLEISE, {"8507000"})
    by_trip = {}
    for a in assignments:
        by_trip.setdefault(a["trip_no"], []).append(a)
    assert [(a["time"], a["ref"], a["bitfield"]) for a in by_trip["000809"]] == [
        ("0756", "#0000003", "000003"),
        ("0802", "#0000004", "000003"),
    ]
    assert by_trip["016223"][0]["time"] is None
    assert by_trip["000707"][0]["bitfield"] is None
    assert by_trip["016223"][0]["admin"] == "000033"


@pytest.mark.parametrize(
    "line",
    [
        "8507000 016223 000033 X0000013      000001",  # no reference
        "8507000 016223 000033 #0000013 07:5 000001",  # time not HHMM
        "8507000 016223x000033 #0000013      000001",  # separator not blank
    ],
)
def test_parse_layout_errors(line):
    with pytest.raises(LayoutError):
        tracks.parse_gleise([line], {"8507000"})


# ---------------------------------------------------------------------------- resolution


def test_track_depends_on_operating_day():
    frame, log = resolve(
        [
            ("Bern", DAY1, "j:s52", "016223", "000033", True),
            ("Bern", DAY2, "j:s52", "016223", "000033", True),
            ("Bern", DAY3, "j:s52", "016223", "000033", True),
        ]
    )
    assert list(frame["track"]) == ["13", "14", "14"]
    assert list(frame["operating_day"]) == [DAY1, DAY2, DAY3]
    first = frame.iloc[0]
    assert first["sectors"] == "D-F" and first["platform_sloid"] == "ch:1:sloid:7000:6:13"
    assert first["lv95_e"] == pytest.approx(2599930.15072)
    assert frame.iloc[1][["sectors", "platform_sloid"]].isna().all()
    assert pd.isna(frame.iloc[1]["lv95_e"])
    assert log["coverage"]["Bern"] == {"matched": 3, "with_track": 3, "share": 1.0}


def test_time_rows_and_days_without_a_row():
    frame, log = resolve(
        [
            ("Bern", DAY1, "j:ic81", "000809", "000011", True),
            ("Bern", DAY3, "j:ic81", "000809", "000011", True),  # no row: planned cancellation
            ("Bern", DAY3, "j:ic1", "000707", "000011", True),  # no bit field: every day
        ]
    )
    times = frame["hrdf_time"].astype(object).where(frame["hrdf_time"].notna(), None)
    assert list(zip(frame["journey_id"], times, frame["track"], strict=True)) == [
        ("j:ic81", "0756", "2"),
        ("j:ic81", "0802", "2"),
        ("j:ic1", None, "13"),
    ]
    ic81 = frame.loc[frame["journey_id"] == "j:ic81"]
    assert list(ic81["hrdf_time"]) == ["0756", "0802"]
    assert list(ic81["sectors"].fillna("-")) == ["-", "A-D"]
    assert list(ic81["operating_day"]) == [DAY1, DAY1]
    ic1 = frame.loc[frame["journey_id"] == "j:ic1"]
    assert ic1["hrdf_time"].isna().all() and list(ic1["track"]) == ["13"]
    assert log["journeys_no_gleise_row"] == 1
    assert log["coverage"]["Bern"]["with_track"] == 2


def test_unmatched_missing_definition_and_ambiguous_rows():
    frame, log = resolve(
        [
            ("Bern", DAY1, "j:none", "000999", "000011", True),  # reference without definition
            ("Bern", DAY1, "j:amb", "000555", "000011", True),  # two tracks on one day
            ("Bern", DAY2, "j:amb", "000555", "000011", True),  # one row on DAY2 -> track 13
            ("Bern", DAY1, "j:unmatched", None, None, False),
            ("Olten", DAY1, "j:olten", "000100", "000011", True),
        ]
    )
    assert list(zip(frame["hub"], frame["journey_id"], frame["track"], strict=True)) == [
        ("Bern", "j:amb", "13"),
        ("Olten", "j:olten", "7"),
    ]
    assert log["rows_without_definition"] == 1
    assert log["rows_ambiguous"] == 1
    assert log["coverage"]["Bern"] == {"matched": 3, "with_track": 1, "share": 1 / 3}
    assert "j:unmatched" not in set(frame["journey_id"])


def test_empty_result_has_the_schema():
    frame, log = resolve([("Bern", DAY1, "j:unmatched", None, None, False)])
    assert frame.empty and list(frame.columns) == list(tracks.HUB_TRACKS_SCHEMA)
    assert log["coverage"] == {}
    assert all(log[k] == 0 for k in tracks.RESOLVE_COUNTS)


# ---------------------------------------------------------------------------- end to end


def test_write_hub_tracks_schema_and_determinism(tmp_path):
    zip_path = tmp_path / "hrdf.zip"
    with zipfile.ZipFile(zip_path, "w") as bundle:
        bundle.writestr("ECKDATEN", "14.12.2025\r\n12.12.2026\r\nFahrplan 2026$x$5.40.41$X\r\n")
        bundle.writestr("BITFELD", "\r\n".join(BITFELD) + "\r\n")
        bundle.writestr(tracks.GLEISE_MEMBER, "".join(x.rstrip("\r\n") + "\r\n" for x in GLEISE))
    journeys_path = tmp_path / "hub_journeys.parquet"
    journeys(
        [
            ("Bern", DAY2, "j:s52", "016223", "000033", True),
            ("Bern", DAY1, "j:s52", "016223", "000033", True),
            ("Bern", DAY1, "j:ic81", "000809", "000011", True),
            ("Olten", DAY1, "j:x", None, None, False),
        ]
    ).to_parquet(journeys_path)
    paths = tracks.write_hub_tracks(zip_path, journeys_path, HUBS, tmp_path / "out")
    frame = pd.read_parquet(paths["tracks"])
    assert list(frame.columns) == list(tracks.HUB_TRACKS_SCHEMA)
    assert not frame.duplicated(tracks.HUB_TRACKS_KEY).any()
    for column, kind in tracks.HUB_TRACKS_SCHEMA.items():
        values = frame[column].dropna()
        if kind == "date":
            assert all(isinstance(v, date) for v in values), column
        elif kind in ("float", "float64"):
            assert frame[column].dtype == "float64", column
        else:
            assert all(isinstance(v, str) for v in values), column
    assert list(zip(frame["operating_day"], frame["journey_id"], strict=True)) == [
        (DAY1, "j:ic81"),
        (DAY1, "j:ic81"),
        (DAY1, "j:s52"),
        (DAY2, "j:s52"),
    ]
    log = json.loads(paths["log"].read_text(encoding="utf-8"))
    assert log["rows"] == 4
    assert log["coverage"]["Bern"]["share"] == 1.0
    assert log["source"]["eckdaten"]["start"] == "2025-12-14"
    assert set(log["versions"]) == {"pandas", "pyarrow"}
    first = paths["tracks"].read_bytes()
    tracks.write_hub_tracks(zip_path, journeys_path, HUBS, tmp_path / "out")
    assert paths["tracks"].read_bytes() == first
