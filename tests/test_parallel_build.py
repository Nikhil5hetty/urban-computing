"""UC-099 (D-040): ingest and arrivals in parallel give the same output as one worker.

The parallel builds run in a fresh Python process (`_isolated`): worker processes started
with "spawn" (macOS) re-import the parent's __main__, which inside the full test session can
be a Streamlit app script left by the AppTest runs."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from tests.test_arrivals import inputs  # noqa: F401  (pytest fixture)
from urban_computing.data.arrivals import build_arrivals_file
from urban_computing.data.ingest import ingest_all

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "ist_sample"


def _isolated(code: str) -> None:
    """Run `code` in a fresh interpreter at the repository root (see module docstring)."""
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_parallel_ingest_equals_serial(tmp_path):
    serial = ingest_all(FIXTURE, tmp_path / "a" / "ist", workers=1)
    _isolated(
        "from pathlib import Path; from urban_computing.data.ingest import ingest_all; "
        f"ingest_all(Path({str(FIXTURE)!r}), Path({str(tmp_path / 'b' / 'ist')!r}), workers=3)"
    )
    assert json_report(tmp_path / "a") == json_report(tmp_path / "b")
    assert len(serial) == 3
    names = sorted(p.name for p in (tmp_path / "a" / "ist").glob("*.parquet"))
    assert names == sorted(p.name for p in (tmp_path / "b" / "ist").glob("*.parquet"))
    for name in names:
        a = pq.read_table(tmp_path / "a" / "ist" / name)
        b = pq.read_table(tmp_path / "b" / "ist" / name)
        assert a.equals(b), name
    assert not [p for p in (tmp_path / "b" / "ist").iterdir() if p.name.startswith(".")]


def test_parallel_arrivals_equal_serial(tmp_path, inputs):  # noqa: F811
    events, points, config = inputs
    atlas = tmp_path / "atlas.csv"
    points.to_csv(atlas, sep=";", index=False)
    config_path = tmp_path / "study.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    interim = tmp_path / "interim"
    (interim / "ist").mkdir(parents=True)
    half = len(events) // 2  # two day files, so the parallel path has work to split
    events.iloc[:half].to_parquet(interim / "ist" / "2026-10-01.parquet", index=False)
    events.iloc[half:].to_parquet(interim / "ist" / "2026-10-02.parquet", index=False)
    one = build_arrivals_file(interim, atlas, config_path, tmp_path / "one" / "arrivals.parquet")
    two = tmp_path / "two" / "arrivals.parquet"
    _isolated(
        "from pathlib import Path; from urban_computing.data.arrivals import build_arrivals_file; "
        f"build_arrivals_file(Path({str(interim)!r}), Path({str(atlas)!r}), "
        f"Path({str(config_path)!r}), Path({str(two)!r}), workers=2)"
    )
    assert pq.read_table(one).equals(pq.read_table(two))
    log = "arrivals_log.json"
    assert (one.parent / log).read_text() == (two.parent / log).read_text()
    assert [p.name for p in two.parent.iterdir()] and not [
        p for p in two.parent.iterdir() if p.name.startswith(".day-")
    ]


def json_report(base: Path) -> list:
    """The per-file entries of ingest_report.json (written beside the ist folder)."""
    import json

    return json.loads((base / "ingest_report.json").read_text())["files"]
