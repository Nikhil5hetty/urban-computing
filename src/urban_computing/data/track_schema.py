"""Table contract of the planned hub tracks (D-035; INTERFACE, guarded by
tests/test_exact_trip_interfaces.py). Kept out of the frozen `data/schemas.py`.

data/processed/hub_tracks.parquet — written by UC-086 from the HRDF timetable
(GLEISE_LV95): one row per (hub, operating_day, journey_id, hrdf_time), the PLANNED track
of a hub journey. Ist-Daten has no platform-level ids for trains, so this is never the
actual platform (D-035). Logical dtypes as in `data/schemas.py`.
"""

from __future__ import annotations

HUB_TRACKS: dict[str, str] = {
    "hub": "str",  # study hub key (config/study.yaml connections.hubs)
    "operating_day": "date",
    "journey_id": "str",  # SJYID, same string as arrivals / connections journey ids
    "trip_no": "str",  # HRDF trip number
    "admin": "str",  # HRDF administration (operator)
    "hrdf_time": "str",  # "HHMM" as in HRDF (the stop time the track entry refers to)
    "track": "str",  # planned track label, e.g. "7" or "21"
    "sectors": "str",  # planned sectors, e.g. "AB"
    "platform_sloid": "str",  # SLOID of the planned platform / quay
    "lv95_e": "float",  # LV95 easting of the platform, metres
    "lv95_n": "float",  # LV95 northing of the platform, metres
}

HUB_TRACKS_NULLABLE: set[str] = {"hrdf_time", "sectors", "platform_sloid", "lv95_e", "lv95_n"}

HUB_TRACKS_KEY: tuple[str, ...] = ("hub", "operating_day", "journey_id", "hrdf_time")
