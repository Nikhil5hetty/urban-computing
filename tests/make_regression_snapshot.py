"""Write the fixture regression snapshot for D-033 (UC-076).

    uv run python -m tests.make_regression_snapshot

Runs the sample evaluation (`make eval-sample`) in a temporary copy of the repository's
config, eval and fixture files and keeps what the D-033 change must not alter: hypotheses
H1a-H3c and H11 (every Result field and details), the baseline tables and the ablation rows.
The snapshot was written on main at 8a072a2, before any D-033 edit;
tests/test_regression_snapshot.py compares a fresh sample run with it. UC-077 (D-032 R2,
H11 evidence interval CR1 with t) updated only its H11 entries: hypotheses.H11, the
srq1_h11_summaries table and the H11 rows of the ablations table. UC-080 (D-034) added
H21 and H22, regenerated on main at 9425929 before any D-034 edit (the other entries were
unchanged), so the revised defaults are checked against them too.
UC-103 (D-041) drew eval/questions*.jsonl again from the 13 weeks; the sample run's SRQ2
reads eval/questions.jsonl, so only its SRQ2 entries changed. Before updating them the
old values were confirmed with the October question files of 4d049ed (code unchanged).
Updated: hypotheses.H2a, H2b, H21, the srq2_examples and srq2_transfer_sensitivity tables
and the H2a/H2b ablation rows; everything else is byte-equal.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "fixtures" / "regression" / "sample_before_d033.json"
HYPOTHESES = ("H1a", "H1b", "H1c", "H2a", "H2b", "H3a", "H3b", "H3c", "H11", "H21", "H22")
# Baseline and existing result tables (runtime tables are excluded: not deterministic).
TABLES = (
    "baseline_pincay",
    "ablations",
    "srq2_transfer_sensitivity",
    "srq2_examples",
    "srq1_h11_summaries",
)


def sample_results() -> dict:
    """Run the sample evaluation in a temporary workspace; return the snapshot fields."""
    from urban_computing.evaluation.run import run

    cwd = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="uc-snapshot-") as tmp:
        work = Path(tmp)
        for directory in ("config", "eval", "tests/fixtures/ist_sample"):
            shutil.copytree(ROOT / directory, work / directory)
        os.chdir(work)
        try:
            results = run(Path("config/study.yaml"), sample=True)
            tables = {}
            for name in TABLES:
                path = work / "results" / "tables" / f"{name}.csv"
                if path.exists():
                    with path.open(encoding="utf-8", newline="") as stream:
                        tables[name] = list(csv.DictReader(stream))
        finally:
            os.chdir(cwd)
    return {
        "hypotheses": {key: results["hypotheses"][key] for key in HYPOTHESES},
        "invariants": results["invariants"],
        "tables": tables,
    }


def main() -> None:
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(
        json.dumps(sample_results(), indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {SNAPSHOT} ({SNAPSHOT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
