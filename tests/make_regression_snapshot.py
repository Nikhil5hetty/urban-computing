"""Write the sample-run snapshot: the committed reference for `make reproduce-sample`.

    uv run python -m tests.make_regression_snapshot

Runs the sample evaluation in a temporary copy of the config, eval and fixture files and
keeps the four hypotheses (every Result field and details), the invariants and the result
tables. tests/test_regression_snapshot.py compares a fresh sample run with it. Regenerate it
only for an intended change of the method, and say so in the commit message.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "fixtures" / "regression" / "sample_results.json"
HYPOTHESES = ("H11", "H12", "H21", "H22")
# Result tables (runtime tables are excluded: not deterministic).
TABLES = (
    "baseline_pincay",
    "srq1_masking_cases",
    "srq1_evidence_summaries",
    "srq2_patterns",
    "srq2_sensitivity",
    "srq2_sweep",
    "srq2_cutpoints",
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
