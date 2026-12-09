"""Required minimum transfer time per connection under the official rule (UC-076, D-033).

Precedence of the HRDF transfer files ([norm] = HAFAS Rohdatenformat 5.40.41, §8 p. 208),
applied to one arriving-departing pair at a hub:

1. trip-pair rule (UMSTEIGZ), if both journeys are matched to HRDF trips (SJYID match,
   `data/transfer_times.py: match_journeys`) and the rule's days contain the departure day;
2. line rule at the stop (UMSTEIGL), matched on the line labels (`IC5` = category `IC`,
   line `5`); the rule's operators are checked when both journeys are matched;
3. operator rule at the stop (UMSTEIGV), if both journeys are matched (operator known);
4. the stop default (UMSTEIGB).

Unmatched pairs fall back to the next level. UMSTEIGZ 999 = not offered (inference, D-033).
Among UMSTEIGL rules that fit, the one with the fewest placeholders `*` wins ([norm] §8.3);
equally specific rules with different minutes resolve to the larger value (cautious) and are
counted. Rules for a single direction and `#` line ids cannot be matched (our data has no
direction and no line ids) and are skipped.

T_cell, the minimum for a question cell, uses the line or operator rule only if the question
names both lines; UMSTEIGZ never sets it (it differs per train pair).
"""

from __future__ import annotations

import re
from datetime import timedelta

import numpy as np
import pandas as pd

from urban_computing.data.transfer_times import NOT_OFFERED, as_date

MAX_PLANNED_GAP_MIN = 15.0  # D-009 connection window, unchanged
_LABEL = re.compile(r"^([A-Za-z]+)\s*(.*)$")
SOURCES = ("trip_pair", "line", "operator", "stop")


def split_label(label: str | None) -> tuple[str, str]:
    """Line label -> (category, line number): 'IC5' -> ('IC', '5'), 'S12' -> ('S', '12'),
    'EC' -> ('EC', ''). Unparsable labels -> ('', label)."""
    if not label:
        return "", ""
    match = _LABEL.match(label.strip())
    return (match.group(1), match.group(2).strip()) if match else ("", label)


def stop_default(hub_rules: dict) -> float:
    """UMSTEIGB minutes of a hub. The file has an IC-IC and an 'all other' value ([norm]
    §8.1); our tables carry no product class, so they must be equal (they are at the
    three hubs in the 2026 timetable)."""
    b = hub_rules["umsteigb"]
    if b["ic_ic"] != b["other"]:
        raise ValueError(f"UMSTEIGB IC-IC {b['ic_ic']} != other {b['other']}: needs product class")
    return float(b["other"])


def _fits(rule_value: str, value: str | None) -> bool:
    return rule_value == "*" or (value is not None and rule_value == value)


def line_rule(
    rules: list[dict],
    arr_label: str | None,
    dep_label: str | None,
    arr_admin: str | None = None,
    dep_admin: str | None = None,
) -> tuple[float | None, bool]:
    """(minutes, ambiguous) of the most specific UMSTEIGL rule for a line pair; operators
    are checked only when known. (None, False) if no rule fits."""
    if not arr_label or not dep_label:
        return None, False
    (cat1, line1), (cat2, line2) = split_label(arr_label), split_label(dep_label)
    best: tuple[int, set[float]] | None = None
    for r in rules:
        if r["line1"].startswith("#") or r["line2"].startswith("#"):
            continue
        if r["direction1"] not in ("*", "") or r["direction2"] not in ("*", ""):
            continue
        if not (_fits(r["category1"], cat1) and _fits(r["category2"], cat2)):
            continue
        if not (_fits(r["line1"], line1 or None) and _fits(r["line2"], line2 or None)):
            continue
        if arr_admin is not None and not _fits(r["admin1"], arr_admin):
            continue
        if dep_admin is not None and not _fits(r["admin2"], dep_admin):
            continue
        fields = ("admin1", "category1", "line1", "direction1")
        stars = sum(r[f] == "*" for f in fields) + sum(
            r[f.replace("1", "2")] == "*" for f in fields
        )
        if best is None or stars < best[0]:
            best = (stars, {float(r["minutes"])})
        elif stars == best[0]:
            best[1].add(float(r["minutes"]))
    if best is None:
        return None, False
    return max(best[1]), len(best[1]) > 1


def operator_rule(rules: list[dict], arr_admin: str | None, dep_admin: str | None) -> float | None:
    """UMSTEIGV minutes at the stop for two known operators, else None."""
    if arr_admin is None or dep_admin is None:
        return None
    for r in rules:
        if r["admin1"] == arr_admin and r["admin2"] == dep_admin:
            return float(r["minutes"])
    return None


def _journey_side(connections: pd.DataFrame, journeys: pd.DataFrame | None, side: str):
    cols = [f"{side}_trip", f"{side}_admin", f"{side}_dep_min"]
    if journeys is None or journeys.empty:
        return pd.DataFrame(None, index=connections.index, columns=cols, dtype=object)
    keys = ["hub", "operating_day", f"{side}_journey_id"]
    j = journeys.loc[journeys["matched"].astype(bool)]
    j = (
        j.assign(operating_day=as_date(j["operating_day"]))
        .rename(
            columns={
                "journey_id": f"{side}_journey_id",
                "trip_no": f"{side}_trip",
                "admin": f"{side}_admin",
                "planned_dep_min": f"{side}_dep_min",
            }
        )[[*keys, *cols]]
        .drop_duplicates(keys)
    )
    left = connections[keys].assign(
        operating_day=as_date(connections["operating_day"]), _row=np.arange(len(connections))
    )
    merged = left.merge(j, on=keys, how="left").sort_values("_row")
    out = merged[cols].astype(object).where(merged[cols].notna(), None)
    return out.set_axis(connections.index)


def required_transfer(
    connections: pd.DataFrame, transfer_times: dict, journeys: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Per connection row: `t_pair` (minutes; 999 = not offered), `t_source` (trip_pair /
    line / operator / stop), the matched trips and operators (`arr_admin`, `dep_admin`, None
    if unmatched) and `line_ambiguous`. Index-aligned with `connections`."""
    hubs = transfer_times["hubs"]
    arr = _journey_side(connections, journeys, "arr")
    dep = _journey_side(connections, journeys, "dep")
    out = pd.concat([arr, dep], axis=1)
    out["t_pair"] = connections["hub"].map({h: stop_default(r) for h, r in hubs.items()})
    out["t_source"] = "stop"
    out["line_ambiguous"] = False

    # UMSTEIGL / UMSTEIGV per distinct (hub, lines, operators) combination.
    frame = pd.concat(
        [connections[["hub", "arr_line", "dep_line"]], out[["arr_admin", "dep_admin"]]], axis=1
    ).astype(object)
    frame = frame.where(frame.notna(), None)
    combos = {}
    for key in frame.drop_duplicates().itertuples(index=False, name=None):
        hub, arr_line, dep_line, arr_admin, dep_admin = key
        rules = hubs.get(hub) or {}
        minutes, ambiguous = line_rule(
            rules.get("umsteigl", []), arr_line, dep_line, arr_admin, dep_admin
        )
        if minutes is not None:
            combos[key] = (minutes, "line", ambiguous)
            continue
        minutes = operator_rule(rules.get("umsteigv", []), arr_admin, dep_admin)
        if minutes is not None:
            combos[key] = (minutes, "operator", False)
    if combos:
        keys = pd.Series(list(frame.itertuples(index=False, name=None)), index=frame.index)
        hit = keys.map(lambda k: combos.get(k))
        sel = hit.notna()
        out.loc[sel, "t_pair"] = [v[0] for v in hit[sel]]
        out.loc[sel, "t_source"] = [v[1] for v in hit[sel]]
        out.loc[sel, "line_ambiguous"] = [v[2] for v in hit[sel]]

    # UMSTEIGZ: both journeys matched, rule days contain the departure's calendar day.
    rows = [
        {"hub": hub, "arr_trip": r["trip1"], "arr_admin": r["admin1"], "dep_trip": r["trip2"],
         "dep_admin": r["admin2"], "z_minutes": float(r["minutes"]), "z_days": r.get("days")}
        for hub, rules in hubs.items() for r in rules.get("umsteigz", [])
    ]  # fmt: skip
    both = out["arr_trip"].notna() & out["dep_trip"].notna()
    if rows and both.any():
        z = pd.DataFrame(rows)
        left = pd.concat([connections[["hub", "operating_day"]], out], axis=1)
        left = left.assign(operating_day=as_date(left["operating_day"]), _row=np.arange(len(left)))
        cols = ["hub", "arr_trip", "arr_admin", "dep_trip", "dep_admin"]
        m = left.loc[both.to_numpy()].merge(z, on=cols, how="inner")
        if not m.empty:
            offset = (m["dep_dep_min"].astype("float64").fillna(0) // 1440).astype(int)
            dep_day = [
                d + timedelta(days=int(o)) for d, o in zip(m["operating_day"], offset, strict=True)
            ]
            on_day = [
                days is None or day.isoformat() in days
                for days, day in zip(m["z_days"], dep_day, strict=True)
            ]
            m = m.loc[on_day].drop_duplicates("_row")
            rows_at = out.index[m["_row"].to_numpy()]
            out.loc[rows_at, "t_pair"] = m["z_minutes"].to_numpy()
            out.loc[rows_at, "t_source"] = "trip_pair"
    out["t_pair"] = out["t_pair"].astype("float64")
    return out


def offered_mask(connections: pd.DataFrame, required: pd.DataFrame) -> pd.Series:
    """Pairs the timetable offers: T != 999 and T <= planned gap <= 15 min (D-033)."""
    gap = connections["planned_gap_min"].astype("float64")
    t = required["t_pair"].astype("float64")
    return (t != NOT_OFFERED) & (gap >= t) & (gap <= MAX_PLANNED_GAP_MIN)


def line_admins(annotated: pd.DataFrame) -> dict[str, dict[str, str]]:
    """Hub -> line -> the operator of its matched journeys, if unique (for T_cell)."""
    parts = []
    for side in ("arr", "dep"):
        rows = annotated[["hub", f"{side}_line", f"{side}_admin"]].dropna()
        parts.append(rows.set_axis(["hub", "line", "admin"], axis=1))
    both = pd.concat(parts).drop_duplicates()
    unique = both.groupby(["hub", "line"])["admin"].agg(
        lambda s: s.iloc[0] if len(s) == 1 else None
    )
    out: dict[str, dict[str, str]] = {}
    for (hub, line), admin in unique.dropna().items():
        out.setdefault(hub, {})[line] = admin
    return out


def cell_minimum(question, official: dict) -> tuple[float, str, str | None]:
    """(T_cell, source, label) for a question: the UMSTEIGL or UMSTEIGV rule of the
    question's two lines if it names both and a rule applies, else the stop default. The
    label ('S2 to S14') names a line or operator rule. UMSTEIGZ never sets T_cell."""
    rules = official["hubs"][question.hub]
    if question.arr_line and question.dep_line:
        admins = (official.get("line_admins") or {}).get(question.hub, {})
        arr_admin, dep_admin = admins.get(question.arr_line), admins.get(question.dep_line)
        label = f"{question.arr_line} to {question.dep_line}"
        minutes, _ = line_rule(
            rules.get("umsteigl", []), question.arr_line, question.dep_line, arr_admin, dep_admin
        )
        if minutes is not None:
            return minutes, "line", label
        minutes = operator_rule(rules.get("umsteigv", []), arr_admin, dep_admin)
        if minutes is not None:
            return minutes, "operator", label
    return stop_default(rules), "stop", None


def with_official(
    connections: pd.DataFrame,
    config: dict,
    transfer_times: dict,
    journeys: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict]:
    """(annotated connections, config) for the official rule. Adds `t_pair`, `t_source`,
    `offered`, matched trips / operators to a copy of the connections (the file is not
    rewritten) and sets `connections.transfer_rule: official` plus the hub rules and line
    operators the engine needs for T_cell (`connections.official`)."""
    required = required_transfer(connections, transfer_times, journeys)
    annotated = pd.concat([connections, required], axis=1)
    annotated["offered"] = offered_mask(connections, required)
    official = {
        "hubs": {
            hub: {k: rules[k] for k in ("umsteigb", "umsteigl", "umsteigv")}
            for hub, rules in transfer_times["hubs"].items()
        },
        "line_admins": line_admins(annotated),
    }
    settings = {**config["connections"], "transfer_rule": "official", "official": official}
    return annotated, {**config, "connections": settings}


def pin_fixed(config: dict) -> dict:
    """Copy of `config` on the fixed 2-minute rule (D-009), as used by H2a, H2b, SRQ3 and
    I4 (D-033): `transfer_rule: fixed`, no official rules."""
    settings = {k: v for k, v in (config.get("connections") or {}).items() if k != "official"}
    return {**config, "connections": {**settings, "transfer_rule": "fixed"}}


def usable_mask(segment: pd.DataFrame, margin_min: float) -> pd.Series:
    """Offered pairs a passenger with `margin_min` minutes can use: T_pair <= margin
    (D-033, PM review: a connection needing more time than planned is not offered)."""
    return segment["offered"].astype(bool) & (segment["t_pair"].astype("float64") <= margin_min)
