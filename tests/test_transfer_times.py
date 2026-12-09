"""UC-076 (D-033): HRDF parsers, operating days, FPLAN scan, SJYID match, pinned download.

Fixture lines are hand-written in the column layout of HAFAS Rohdatenformat 5.40.41; the
real-looking lines copy the format of the 2026 timetable (no real data is read).
"""

from __future__ import annotations

import hashlib
import json
import stat
from datetime import date

import pandas as pd
import pytest
import yaml

from urban_computing.data import download
from urban_computing.data import transfer_times as tt
from urban_computing.data.transfer_times import LayoutError

CONFIG = yaml.safe_load(open("config/study.yaml", encoding="utf-8"))
HUBS = {"Zürich HB": "8503000", "Bern": "8507000", "Olten": "8500218"}


# ---------------------------------------------------------------------------- parsers


def test_umsteigb_fields_and_default():
    rows = tt.parse_umsteigb(["9999999 02 02 STANDARD\r\n", "8503000 07 07 Zürich HB", "% note"])
    assert rows["9999999"] == {"ic_ic": 2, "other": 2, "name": "STANDARD"}
    assert rows["8503000"] == {"ic_ic": 7, "other": 7, "name": "Zürich HB"}


def test_umsteigv_fields_global_and_stop():
    rows = tt.parse_umsteigv(["@@@@@@@ 000011 000011 02", "8507000 000088 000088 03 Bern"])
    assert rows[0] == {"stop": "@@@@@@@", "admin1": "000011", "admin2": "000011", "minutes": 2}
    assert rows[1]["stop"] == "8507000" and rows[1]["minutes"] == 3


def test_umsteigl_fields():
    (rule,) = tt.parse_umsteigl(
        ["8503000 000011 S   14       * 000011 S   12       * 008  Zürich HB"]
    )
    assert rule == {
        "stop": "8503000", "admin1": "000011", "category1": "S", "line1": "14",
        "direction1": "*", "admin2": "000011", "category2": "S", "line2": "12",
        "direction2": "*", "minutes": 8, "guaranteed": False,
    }  # fmt: skip


def test_umsteigz_fields_999_guaranteed_and_bitfield():
    rows = tt.parse_umsteigz(
        [
            "8500010 000007 000011 009219 000011 999  000077 Basel SBB",
            "8002010 003079 80____ 003189 80____ 002! 000001 Flieden",
            "8014558 087658 L7____ 003042 800693 015         Singen (Hohentwiel)",
        ]
    )
    assert rows[0]["minutes"] == tt.NOT_OFFERED == 999 and rows[0]["bitfield"] == "000077"
    assert rows[1]["guaranteed"] and rows[1]["minutes"] == 2 and rows[1]["trip2"] == "003189"
    assert rows[2]["bitfield"] is None and rows[2]["admin2"] == "800693"


def test_metabhf_transfers_attributes_and_groups():
    out = tt.parse_metabhf(
        ["8500218 8572352 005", "*A Y", "0100020 0012105 004S30", "8500218:  8500218  8572352"]
    )
    assert out["transfers"][0] == {
        "from": "8500218", "to": "8572352", "minutes": 5, "seconds": 0, "attributes": ["Y"]
    }  # fmt: skip
    assert out["transfers"][1]["seconds"] == 30
    assert out["groups"] == {"8500218": ["8500218", "8572352"]}


@pytest.mark.parametrize(
    "parser,line",
    [
        (tt.parse_umsteigb, "9999999X02 02 STANDARD"),
        (tt.parse_umsteigv, "8507000 000088X000088 03 Bern"),
        (tt.parse_umsteigl, "8503000 000011 S   14      ** 000011 S   12       * 008  Zürich HB"),
        (tt.parse_umsteigz, "8500010 000007 000011 009219 000011 999 0000077 Basel SBB"),
        (tt.parse_metabhf, "8500218X8572352 005"),
    ],
)
def test_separator_columns_must_be_blank(parser, line):
    with pytest.raises(LayoutError):
        parser([line])


def test_eckdaten_bahnhof_betrieb():
    eck = tt.parse_eckdaten(
        ["14.12.2025", "12.12.2026", "Fahrplan 2026$29.09.2026 21:05:22$5.40.41$INFO+"]
    )
    assert eck["start"] == "2025-12-14" and eck["format"] == "5.40.41"
    assert tt.parse_bahnhof(["8500218     Olten$<1>$OL$<3>"]) == {"8500218": "Olten"}
    ops = tt.parse_betrieb(['00414 K "SBB" L "SBB" V "SBB"', "00414 : 000011"])
    assert ops == {"000011": "SBB"}


# ---------------------------------------------------------------------------- days, times


def _bits(days: list[int], n_digits: int = 96) -> str:
    bits = [1, 1] + [0] * (4 * n_digits - 2)
    for d in days:
        bits[d + 2] = 1
    return "".join(
        f"{int(''.join(map(str, bits[i : i + 4])), 2):X}" for i in range(0, len(bits), 4)
    )


def test_bitfield_days_with_two_padding_bits():
    fields = {"000001": _bits([0, 5, 291])}
    assert tt.runs_on(fields, "000001", 0) and tt.runs_on(fields, "000001", 5)
    assert tt.runs_on(fields, "000001", 291) and not tt.runs_on(fields, "000001", 1)
    assert tt.runs_on(fields, None, 3) and tt.runs_on(fields, "000000", 3)  # daily
    tt.check_bitfield_padding(fields)
    with pytest.raises(LayoutError):
        tt.check_bitfield_padding({"000002": "7" + "0" * 95})


def test_hrdf_minutes():
    assert tt.hrdf_minutes(" 02505") == 25 * 60 + 5  # after midnight of the operating day
    assert tt.hrdf_minutes("-00530") == 330  # informational time: no boarding / alighting
    assert tt.hrdf_minutes("      ") is None


# ---------------------------------------------------------------------------- FPLAN


def _route(stop: str, name: str, arr: str, dep: str) -> str:
    return f"{stop} {name:<21}{arr:>6} {dep:>6}"


def test_scan_fplan_hub_rows_sections_takt_and_jy():
    lines = [
        "*Z 000777 000011   101",
        "*A VE 8500010 8500218 000001",
        "*A VE 8500218 8503000 000002",
        "*I JY" + " " * 24 + "000000042",
        _route("8500010", "Basel SBB", "", "00700"),
        _route("8500218", "Olten", "00725", "00728"),
        _route("8503000", "Zürich HB", "00758", ""),
        "*Z 000778 000011       003 030",  # Takt: repeated trip -> skipped
        _route("8500218", "Olten", "", "00800"),
        "*Z 000779 000011   101",  # no hub stop -> ignored
        _route("8500010", "Basel SBB", "", "00900"),
    ]
    rows, counts = tt.scan_fplan(lines, set(HUBS.values()))
    assert counts == {"trips": 3, "hub_trips": 2, "takt_skipped": 1, "no_jy": 0,
                      "ve_unresolved": 0}  # fmt: skip
    olten, zurich = rows
    assert olten["jy"] == "000000042" and olten["trip_no"] == "000777"
    assert (olten["arr_min"], olten["dep_min"]) == (445, 448)
    assert olten["bitfields"] == ["000001", "000002"]  # boundary stop: both sections
    assert zurich["bitfields"] == ["000002"] and zurich["dep_min"] is None


def _synthetic(tmp_path):
    return tt.synthetic_hrdf(tmp_path / "hrdf.zip")


def test_synthetic_zip_transfer_times(tmp_path):
    out = tt.build_transfer_times(_synthetic(tmp_path), HUBS, {"file": "x"}, CONFIG)
    assert out["network_default"] == {"ic_ic": 2, "other": 2}
    z = out["hubs"]["Zürich HB"]
    assert z["umsteigb"] == {"ic_ic": 7, "other": 7}
    assert [r["minutes"] for r in z["umsteigz"]] == [999, 2]
    assert z["umsteigz"][0]["days"] is None and z["umsteigz"][1]["days"] == ["2026-10-02"]
    assert out["hubs"]["Bern"]["umsteigv"][0]["minutes"] == 3
    assert out["hubs"]["Olten"]["metabhf"]["transfers"][0]["to_name"] == "Olten, Bahnhof"
    assert out["global_rules"]["umsteigv"] == 1


def test_hub_trips_carry_sjyid_and_days(tmp_path):
    trips, counts = tt.build_hub_trips(_synthetic(tmp_path), HUBS, CONFIG)
    assert counts["takt_skipped"] == 0 and counts["no_sjyid_text"] == 0
    row = trips.loc[trips["sjyid"] == "fixture:IC1:1:A"].iloc[0]
    assert (row["trip_no"], row["admin"], row["hub"]) == ("001001", "000011", "Zürich HB")
    assert row["operating_day"] == date(2026, 10, 2) and row["arr_min"] == 6 * 60


# ---------------------------------------------------------------------------- SJYID match


def _events(**kw):
    base = {"hub": "Olten", "operating_day": date(2026, 10, 1), "journey_id": "J1",
            "operator_abbr": "SBB", "cancelled": False, "planned_arr_min": 600.0,
            "planned_dep_min": 603.0}  # fmt: skip
    return {**base, **kw}


def _trip(**kw):
    base = {"sjyid": "J1", "trip_no": "000001", "admin": "000011", "hub": "Olten",
            "operating_day": date(2026, 10, 1), "arr_min": 600, "dep_min": 603}  # fmt: skip
    return {**base, **kw}


def test_match_exact_tolerance_ambiguity_and_day():
    events = pd.DataFrame(
        [
            _events(),
            _events(journey_id="J2"),  # time off by 2 min
            _events(journey_id="J3"),  # two candidate trips
            _events(journey_id="J4", operating_day=date(2026, 10, 2)),  # trip not that day
            _events(journey_id="J5", planned_arr_min=None),  # departure only, 1 min off
        ]
    )
    trips = pd.DataFrame(
        [
            _trip(),
            _trip(sjyid="J2", arr_min=602),
            _trip(sjyid="J3", trip_no="000003"),
            _trip(sjyid="J3", trip_no="000004"),
            _trip(sjyid="J4"),
            _trip(sjyid="J5", trip_no="000005", dep_min=604),
        ]
    )
    out = tt.match_journeys(events, trips).set_index("journey_id")
    assert out["matched"].to_dict() == {"J1": True, "J2": False, "J3": False, "J4": False,
                                        "J5": True}  # fmt: skip
    assert out.loc["J1", "trip_no"] == "000001" and out.loc["J3", "n_candidates"] == 2
    report = tt.match_report(out.reset_index())
    assert report["arrivals"] == {"n": 4, "matched": 1, "rate": 0.25}
    assert report["status"] == "partly applied"


# ---------------------------------------------------------------------------- download


def test_download_rejects_wrong_sha256(tmp_path):
    copy = tmp_path / "copy.zip"
    copy.write_bytes(b"not the timetable")
    with pytest.raises(ValueError, match="SHA-256"):
        download.download_hrdf(tmp_path / "data" / "raw", source=copy)
    assert not (tmp_path / "data" / "raw" / "hrdf" / download.HRDF_NAME).exists()


def test_download_accepts_manual_copy_with_pinned_hash_read_only(tmp_path):
    copy = tmp_path / "copy.zip"
    copy.write_bytes(b"pinned bytes")
    digest = hashlib.sha256(b"pinned bytes").hexdigest()
    raw = tmp_path / "data" / "raw"
    target = download.download_hrdf(raw, source=copy, sha256=digest)
    assert target == raw / "hrdf" / download.HRDF_NAME
    assert target.read_bytes() == b"pinned bytes" and not target.stat().st_mode & stat.S_IWUSR
    assert download.download_hrdf(raw, sha256=digest) == target  # kept, no refetch
    with pytest.raises(ValueError, match="mismatch"):
        download.download_hrdf(raw)  # existing copy vs the real pinned hash


def test_download_network_error_explains_manual_copy(tmp_path, monkeypatch):
    def offline(url, target):
        raise OSError("blocked")

    monkeypatch.setattr(download, "_fetch", offline)
    with pytest.raises(OSError, match="--hrdf-zip"):
        download.download_hrdf(tmp_path / "data" / "raw")


def test_pinned_source_constants_and_manifest_url(tmp_path, capsys):
    assert len(download.HRDF_SHA256) == 64
    assert download.HRDF_NAME.lower() in download.HRDF_URL
    download.download_hrdf(tmp_path / "raw", dry_run=True)
    assert capsys.readouterr().out.strip() == download.HRDF_URL
    copy = tmp_path / "copy.zip"
    copy.write_bytes(b"x")
    raw = tmp_path / "data" / "raw"
    target = download.download_hrdf(raw, source=copy, sha256=hashlib.sha256(b"x").hexdigest())
    download.write_manifest([target], tmp_path / "data" / "MANIFEST.json")
    entry = json.loads((tmp_path / "data" / "MANIFEST.json").read_text())["files"][0]
    assert entry["url"] == download.HRDF_URL and entry["path"] == f"raw/hrdf/{download.HRDF_NAME}"
