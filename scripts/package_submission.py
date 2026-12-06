#!/usr/bin/env python3
"""Build submission/ with the deliverables of the study (UC-074).

    uv run python scripts/package_submission.py            # -> submission/

Contents:
- paper.pdf        paper/main.pdf (build it first, see paper/README.md)
- slides.pdf       slides/main.pdf, if built (see slides/README.md)
- REPORT.md        results/REPORT.md of the real-data run (`make eval`)
- INSTALL.md, USER_MANUAL.md   from docs/
- source.zip       `git archive HEAD`: tracked files only, so no data, results or LLM
                   outputs (all gitignored); checked to contain nothing under data/ except
                   the placeholder files
- MANIFEST.txt     commit, and SHA-256 and size of every file above

Results from the synthetic fixture (`make eval-sample`) are refused unless
--allow-sample is given. An existing output directory is replaced.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "urban-computing/"
# Tracked files under data/ that are placeholders, not data.
DATA_ALLOWED = {".gitkeep", "MANIFEST.example.json"}


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _check_results(root: Path, allow_sample: bool) -> Path:
    report = root / "results" / "REPORT.md"
    if not report.is_file():
        raise FileNotFoundError(f"{report} missing: run `make eval` first")
    results = root / "results" / "results.json"
    if results.is_file():
        sample = bool(json.loads(results.read_text(encoding="utf-8")).get("meta", {}).get("sample"))
    else:  # fall back to the report header written by evaluation/run.py
        first = report.read_text(encoding="utf-8").splitlines()[:1]
        sample = bool(first) and "(sample)" in first[0]
    if sample and not allow_sample:
        raise ValueError("results/ come from the synthetic fixture; run `make eval` on real data")
    return report


def _source_zip(root: Path, target: Path) -> None:
    _git(root, "archive", "--format=zip", f"--prefix={PREFIX}", "-o", str(target), "HEAD")
    with zipfile.ZipFile(target) as bundle:
        leaked = [
            name
            for name in bundle.namelist()
            if name.startswith(f"{PREFIX}data/")
            and not name.endswith("/")
            and Path(name).name not in DATA_ALLOWED
        ]
    if leaked:
        target.unlink()
        raise ValueError(f"source.zip would contain data files: {leaked[:5]}")


def package(root: Path, out: Path, *, allow_sample: bool = False) -> list[Path]:
    """Write the submission package for the checkout at root into out.

    Inputs: a git checkout with paper/main.pdf and results/REPORT.md built.
    Output: the list of files written to out (out is replaced if it exists).
    """
    root, out = Path(root), Path(out)
    paper = root / "paper" / "main.pdf"
    if not paper.is_file():
        raise FileNotFoundError(f"{paper} missing: build the paper first (paper/README.md)")
    report = _check_results(root, allow_sample)
    manuals = [root / "docs" / "INSTALL.md", root / "docs" / "USER_MANUAL.md"]
    for manual in manuals:
        if not manual.is_file():
            raise FileNotFoundError(manual)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    copies = {paper: out / "paper.pdf", report: out / "REPORT.md"}
    slides = root / "slides" / "main.pdf"
    if slides.is_file():
        copies[slides] = out / "slides.pdf"
    for manual in manuals:
        copies[manual] = out / manual.name
    for src, dst in copies.items():
        shutil.copyfile(src, dst)
    _source_zip(root, out / "source.zip")

    files = sorted(out.iterdir())
    lines = [f"commit {_git(root, 'rev-parse', 'HEAD')}"]
    lines += [f"{_sha256(p)}  {p.stat().st_size:>10}  {p.name}" for p in files]
    (out / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sorted(out.iterdir())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "submission")
    ap.add_argument("--allow-sample", action="store_true", help="accept sample results")
    args = ap.parse_args(argv)
    try:
        files = package(ROOT, args.out, allow_sample=args.allow_sample)
    except (FileNotFoundError, ValueError) as exc:
        print(f"package_submission: {exc}", file=sys.stderr)
        return 1
    for path in files:
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
