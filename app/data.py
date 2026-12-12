"""Data loading for the prototype (UC-060): processed tables, or the fixture with --sample.

The "Exact trip" view (D-035, UC-089) also uses the HRDF hub trips and the planned tracks
at the hubs when they are built (`load_trip_tables`).

No LLM is called: the "Chatbot view" only reads the stored revised outputs in
data/interim/llm_revised/ (Batch G, D-034) for questions of eval/questions_llm_revised.jsonl.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from urban_computing.assistant.contract import Question
from urban_computing.evaluation import registry
from urban_computing.evaluation.invariants import _i4_tables
from urban_computing.fuzzy.vocabulary import Vocabulary, load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
RAW_KEYS = ("raw_output", "raw", "output", "text")  # TODO(verify): UC-040 record field name
# D-034 (UC-080): the chatbot view shows only the revised (Batch G) answers.
LLM_QUESTIONS = Path("eval") / "questions_llm_revised.jsonl"
LLM_ANSWERS = Path("data") / "interim" / "llm_revised" / "fuzzy_grounded"
HUB_TRIPS_FILE = "hrdf_hub_trips.parquet"  # UC-076, D-035
HUB_TRACKS_FILE = "hub_tracks.parquet"  # UC-086, D-035


@dataclass
class AppData:
    config: dict
    vocab: Vocabulary
    arrivals: pd.DataFrame
    connections: pd.DataFrame
    sample: bool
    tmp: Any = field(default=None, repr=False)  # keeps the sample's temp dir alive
    # Official transfer rule (D-033, UC-076): connections annotated with T_pair / offered and
    # the config with `transfer_rule: official`; None if transfer_times.json is missing.
    official_connections: pd.DataFrame | None = None
    official_config: dict | None = None
    official_problem: str | None = None
    # Exact trip (D-035, UC-089): HRDF hub trips (`hrdf_hub_trips.parquet`, UC-076) and
    # planned tracks at the hubs (`hub_tracks.parquet`, UC-086); None if not built.
    hub_trips: pd.DataFrame | None = None
    hub_tracks: pd.DataFrame | None = None
    # UC-101 (D-040): the timetable passengers travel on (newest HRDF release, e.g. 2027),
    # data/app/processed/planned/; None if not built.
    planned: Any = None


def app_config_path(root: Path = ROOT) -> Path | None:
    """UC-099 (D-040): the app's derived config (`UC_APP_CONFIG`, else data/app/study.yaml)
    if it exists and its processed data is built; else None (the study's October data)."""
    env = os.environ.get("UC_APP_CONFIG")
    path = Path(env) if env else root / "data" / "app" / "study.yaml"
    if not path.exists():
        return None
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("data") or {}
    processed = root / str(data.get("processed_dir", ""))
    return path if (processed / "connections.parquet").exists() else None


def load(sample: bool, root: Path = ROOT) -> AppData:
    """Study config, vocabulary and tables. `sample`: build arrivals / connections from the
    synthetic fixture (tests/fixtures/ist_sample), exactly like invariant I4."""
    config_path = root / "config" / "study.yaml"
    if not sample:  # UC-099 (D-040): the Exact trip's own data window when it is built
        config_path = app_config_path(root) or config_path
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    vocab_path = root / "config" / "vocabulary.yaml"
    tmp = None
    if sample:
        tmp = tempfile.TemporaryDirectory(prefix="uc-app-")
        base = Path(tmp.name)
        (base / "interim").mkdir()
        (base / "processed").mkdir()
        fixtures = root / "tests" / "fixtures" / "ist_sample"
        paths = {"raw_dir": str(fixtures), "service_points_dir": str(fixtures),
                 "interim_dir": str(base / "interim"), "processed_dir": str(base / "processed"),
                 "arrivals": str(base / "processed" / "arrivals.parquet"),
                 "connections": str(base / "processed" / "connections.parquet"),
                 "vocabulary": str(vocab_path)}  # fmt: skip
    else:
        data = config["data"]
        processed = root / data["processed_dir"]
        paths = {"raw_dir": str(root / data["raw_dir"]),
                 "service_points_dir": str(root / data["service_points_dir"]),
                 "interim_dir": str(root / data["interim_dir"]), "processed_dir": str(processed),
                 "arrivals": str(processed / "arrivals.parquet"),
                 "connections": str(processed / "connections.parquet"),
                 "vocabulary": str(vocab_path)}  # fmt: skip
    ctx = registry.Context(config=config, sample=sample, paths=paths, seed=config["study"]["seed"])
    arrivals, connections, hub_ids = _i4_tables(ctx)
    if hub_ids:
        config = {**config, "connections": {**config["connections"], "hub_stop_ids": hub_ids}}
    data = AppData(config, load_vocabulary(vocab_path), arrivals, connections, sample, tmp)
    _load_official(data, Path(paths["processed_dir"]), Path(paths["interim_dir"]), hub_ids)
    # with --sample the synthetic HRDF outputs are written to processed/official
    trip_dir = Path(paths["processed_dir"]) / ("official" if sample else "")
    data.hub_trips, data.hub_tracks = load_trip_tables(trip_dir)
    if not sample:
        data.planned = load_planned(root)
    return data


UPDATE_STAMP = Path("data") / "app" / "updated_at"  # written by scripts/app_update.py
_SEEN: dict[str, str | None] = {}


def updated_since_last_check(root: Path = ROOT) -> bool:
    """UC-101: True once after scripts/app_update.py wrote a new stamp (the running app then
    clears its cached data and searches); False on the first check and when unchanged."""
    path = root / UPDATE_STAMP
    stamp = path.read_text(encoding="utf-8").strip() if path.exists() else None
    first = "stamp" not in _SEEN
    changed = not first and stamp != _SEEN["stamp"]
    _SEEN["stamp"] = stamp
    return changed


def load_planned(root: Path = ROOT):
    """UC-101: the built planned timetable (`UC_PLANNED_DIR`, else data/app/processed/planned),
    or None."""
    from urban_computing.data.planned_trips import Timetable

    env = os.environ.get("UC_PLANNED_DIR")
    return Timetable.load(Path(env) if env else root / "data" / "app" / "processed" / "planned")


def load_trip_tables(processed: Path) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    """Tables of the "Exact trip" view (D-035, UC-089), each None if its file is missing.

    Input: the processed-data directory. Output: (hub_trips from `hrdf_hub_trips.parquet`
    of `make data-transfer-times`, hub_tracks from `hub_tracks.parquet` of
    `make data-hub-tracks`, schema `data/track_schema.py: HUB_TRACKS`).
    """
    frames = []
    for name in (HUB_TRIPS_FILE, HUB_TRACKS_FILE):
        path = Path(processed) / name
        frames.append(pd.read_parquet(path) if path.exists() else None)
    return frames[0], frames[1]


def stop_names(data: AppData) -> list[str]:
    """Distinct stop names of the arrivals table (sorted), for the exact-trip suggestions."""
    names = data.arrivals["stop_name"].dropna().astype(str)
    return sorted(n for n in names.unique() if n)


def _load_official(data: AppData, processed: Path, interim: Path, hub_ids) -> None:
    """Official transfer times (D-033): data/processed/transfer_times.json and
    hub_journeys.parquet (`make data-transfer-times`); the synthetic HRDF with --sample."""
    from urban_computing.assistant.transfer import with_official
    from urban_computing.data import transfer_times as hrdf

    if data.sample:
        zip_path = hrdf.synthetic_hrdf(processed / "official" / "synthetic_hrdf.zip")
        source = {"file": zip_path.name, "release": "synthetic", "url": None, "sha256": None}
        paths = hrdf.write_outputs(
            zip_path, interim, hub_ids, data.config, processed / "official", source
        )
        tt_path, journeys_path = paths["transfer_times"], paths["hub_journeys"]
    else:
        tt_path = processed / "transfer_times.json"
        journeys_path = processed / "hub_journeys.parquet"
    if not tt_path.exists():
        data.official_problem = (
            "Official transfer times are not built (`make data-transfer-times`); "
            "this answer uses the fixed 2-minute rule."
        )
        return
    journeys = pd.read_parquet(journeys_path) if journeys_path.exists() else None
    data.official_connections, data.official_config = with_official(
        data.connections, data.config, hrdf.load_transfer_times(tt_path), journeys
    )


def app_config(data: AppData) -> tuple[pd.DataFrame, dict]:
    """The connections table and config the app answers with: the official transfer rule
    (D-033) when the official transfer times are loaded, else the fixed rule, and the
    `evidence` explanation rule (H1.1, D-032 R2, UC-078). Shared by app/main.py and
    scripts/example_answers.py, so the paper's example answers are the app's (UC-079)."""
    from urban_computing.assistant.engine import with_app_rules
    from urban_computing.assistant.transfer import pin_fixed

    # Without the official transfer times the app falls back to the fixed 2-minute rule
    # (with the warning `official_problem`); the default is official (D-034).
    connections, config = data.connections, pin_fixed(data.config)
    if data.official_config is not None:  # the app's default: official rule (D-033)
        connections, config = data.official_connections, data.official_config
    return connections, with_app_rules(config)


def lines_at(data: AppData, hub: str, column: str = "arr_line") -> list[str]:
    """Lines observed at the hub in the connections table (sorted), for the dropdowns."""
    c = data.connections
    values = c.loc[c["hub"] == hub, column].dropna().astype(str)
    return sorted(v for v in values.unique() if v)


def cached_llm_answer(question: Question, root: Path = ROOT) -> tuple[str, str] | None:
    """(question_id, raw LLM output) stored for this question, or None.

    D-034 (UC-080): only the revised (Batch G) answers. Looks the question up in
    eval/questions_llm_revised.jsonl (same fields except the id) and then in
    data/interim/llm_revised/fuzzy_grounded/**/*.jsonl (temperature 0 first). Never reads the
    Batch C answers in data/interim/llm/ and never calls an LLM.
    """
    qfile = root / LLM_QUESTIONS
    llm_dir = root / LLM_ANSWERS
    if not qfile.exists() or not llm_dir.exists():
        return None
    want = question.model_dump(exclude={"question_id"})
    qid = None
    for line in qfile.read_text(encoding="utf-8").splitlines():
        if line.strip():
            q = Question.model_validate_json(line)
            if q.model_dump(exclude={"question_id"}) == want:
                qid = q.question_id
                break
    if qid is None:
        return None
    for path in sorted(llm_dir.rglob("*.jsonl"), key=lambda p: ("/0.0/" not in str(p), str(p))):
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line) if line.strip() else {}
            if rec.get("question_id") == qid and rec.get("rules") == "revised":
                raw = next((rec[k] for k in RAW_KEYS if isinstance(rec.get(k), str)), None)
                if raw:
                    return qid, raw
    return None
