#!/usr/bin/env python3
"""Print the study period of config/study.yaml as START:END (D-041), for `make data-download`."""

from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[1] / "config" / "study.yaml"


def period(config: Path = CONFIG) -> str:
    """'2026-09-12:2026-12-11' from `data.period` of the study config."""
    p = yaml.safe_load(config.read_text(encoding="utf-8"))["data"]["period"]
    return f"{p['start']}:{p['end']}"


if __name__ == "__main__":
    print(period())
