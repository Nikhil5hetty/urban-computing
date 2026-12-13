#!/usr/bin/env python3
"""Write data/app/study.yaml: the Exact trip's data window (UC-099, D-040).

    python scripts/app_config.py --end latest        # newest published day (network)
    python scripts/app_config.py --end 2026-12-11

Prints the window as START:END (for scripts/download_data.py --period).
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from urban_computing.data import app_window


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--end", default="latest", help="last day of the window, or 'latest'")
    ap.add_argument("--study", type=Path, default=Path("config/study.yaml"))
    ap.add_argument("--overrides", type=Path, default=app_window.OVERRIDES)
    ap.add_argument("--out", type=Path, default=app_window.APP_CONFIG)
    ap.add_argument("--print-period", action="store_true",
                    help="print START:END of the existing --out file and exit")  # fmt: skip
    args = ap.parse_args()
    if args.print_period:
        import yaml

        period = yaml.safe_load(args.out.read_text(encoding="utf-8"))["data"]["period"]
        print(f"{period['start']}:{period['end']}")
        return 0
    end = (
        app_window.latest_published_day() if args.end == "latest" else date.fromisoformat(args.end)
    )
    app_window.write(args.study, args.overrides, end, args.out)
    import yaml

    period = yaml.safe_load(args.out.read_text(encoding="utf-8"))["data"]["period"]
    print(f"{period['start']}:{period['end']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
