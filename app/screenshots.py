"""Take the prototype's screenshots with headless Chrome (DevTools).

    # the paper's figures, from the app's real data window (`make app-data`)
    uv run streamlit run app/main.py --server.headless true --server.port 8599 \\
        --theme.base light --client.toolbarMode minimal &
    uv run python app/screenshots.py --url http://localhost:8599 \\
        --to "<destination station>" --date 2027-01-13      # the names: docs/INSTALL.md

    # the full-page views for docs/USER_MANUAL.md, from the synthetic sample data
    uv run streamlit run app/main.py --server.headless true --server.port 8599 \\
        --theme.base light --client.toolbarMode minimal -- --sample &
    uv run python app/screenshots.py --url http://localhost:8599 --set manual

Set `paper` writes app_explore.png (a line whose sentence differs from the network's) and
app_demo_trip.png (the demo connection), each cropped to the part the figure shows; set
`manual` writes app_trip.png (the sample's example search) and app_about.png. `--date` sets
the travel date of the trips (today or later; default: the next Wednesday at least a week
ahead). A shot is taken once its text is on the page and Streamlit has stopped running;
otherwise the script fails.
No extra dependency: uses `websockets` (installed with streamlit's server).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.sample import EXAMPLE  # noqa: E402
from app.trip_view import SAMPLE_FOOTER  # noqa: E402

TIMEOUT_S = 600  # the first load of the real data takes minutes on a busy machine
PADDING = 2  # CSS pixels around a crop
PHONE_PX = 480  # one column: the text stays readable at the width of a paper column


@dataclass(frozen=True)
class Shot:
    """One screenshot: the query parameters, the text that must be on the page, the viewport
    and the CSS selectors whose common bounding box is kept (none = the viewport). `click`
    is the label of a button pressed first (its text must appear before)."""

    name: str
    params: dict[str, str]
    marker: str
    width: int = 1400
    height: int = 900
    crop: tuple[str, ...] = field(default=())
    click: str | None = None


def demo_date(today: date) -> date:
    """The next Wednesday at least a week after `today` (a normal weekday)."""
    day = today + timedelta(days=7)
    return day + timedelta(days=(2 - day.weekday()) % 7)


def shots(which: str, travel: date, destination: str) -> list[Shot]:
    """The screenshots of a set, `paper` or `manual`; `destination` of the demo trip."""
    if which == "manual":
        example = {"view": "trip", "from": EXAMPLE["from"], "to": EXAMPLE["to"],
                   "date": travel.isoformat(), "time": f"{EXAMPLE['time']:%H:%M}"}  # fmt: skip
        return [
            Shot(
                "app_trip.png",
                example,
                SAMPLE_FOOTER,
                width=1100,
                crop=(".st-key-app_nav", ".st-key-tripcard_3"),
            ),
            Shot("app_about.png", {"view": "about"}, "Data and limits"),
        ]
    trip = {"view": "trip", "from": "Burgdorf", "to": destination,
            "date": travel.isoformat(), "time": "06:45"}  # fmt: skip
    return [
        # strict vs fuzzy punctuality (SRQ1): the network step and the line's step
        Shot(
            "app_explore.png",
            {"view": "explore", "line": "CJ/Zug/R36"},
            "Your choice in detail",
            width=PHONE_PX,
            crop=(".xp-trail",),
        ),  # fmt: skip
        # strict vs fuzzy connection (SRQ2): IR35 -> IR26 at Olten, phone-wide layout
        Shot(
            "app_demo_trip.png",
            trip,
            "How we know",
            width=560,
            crop=(".tp-head", "[aria-label='Your journey']"),
            click="Check 06:53 → 07:55",
        ),  # fmt: skip
    ]


class Page:
    """A DevTools connection to one browser tab."""

    def __init__(self, ws) -> None:
        self.ws = ws
        self.last_id = 0

    async def call(self, method: str, **params) -> dict:
        self.last_id += 1
        await self.ws.send(json.dumps({"id": self.last_id, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == self.last_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    async def js(self, expression: str):
        res = await self.call("Runtime.evaluate", expression=expression, returnByValue=True)
        return res.get("result", {}).get("value")

    async def wait(self, condition: str, what: str) -> None:
        """Wait until `condition` holds and Streamlit is idle."""
        idle = '!document.querySelector(\'[data-testid="stStatusWidget"], [data-stale="true"]\')'
        deadline = time.time() + TIMEOUT_S
        while time.time() < deadline:
            if await self.js(f"Boolean(({condition}) && {idle})"):
                return
            await asyncio.sleep(0.5)
        raise TimeoutError(f"not on the page after {TIMEOUT_S} s: {what}")


def _button(label: str) -> str:
    return (
        "[...document.querySelectorAll('button')]"
        f".find(b => b.innerText.trim() === {json.dumps(label)})"
    )


async def _shoot(ws_url: str, url: str, shot: Shot, out: Path) -> None:
    async with websockets.connect(ws_url, max_size=64 * 1024 * 1024) as ws:
        page = Page(ws)
        await page.call("Emulation.setDeviceMetricsOverride", width=shot.width,
                        height=shot.height, deviceScaleFactor=2, mobile=False)  # fmt: skip
        await page.call("Page.navigate", url=url)
        if shot.click:
            await page.wait(_button(shot.click), shot.click)
            await page.js(f"{_button(shot.click)}.click()")
        await page.wait(f"document.body.innerText.includes({json.dumps(shot.marker)})", shot.marker)
        clip = {}
        if shot.crop:
            # Streamlit scrolls inside the page: a viewport as high as the content shows it all
            top = "document.querySelector('[data-testid=\"stMain\"]').scrollHeight"
            await page.call("Emulation.setDeviceMetricsOverride", width=shot.width,
                            height=int(await page.js(top)), deviceScaleFactor=2,
                            mobile=False)  # fmt: skip
        await asyncio.sleep(2)  # let fonts, bars and the new viewport settle
        if shot.crop:
            boxes = await page.js(
                f"{json.dumps(shot.crop)}.map(s => document.querySelector(s)"
                ".getBoundingClientRect()).map(r => [r.left, r.top, r.right, r.bottom])"
            )
            left, top_ = (min(b[i] for b in boxes) - PADDING for i in (0, 1))
            right, bottom = (max(b[i] for b in boxes) + PADDING for i in (2, 3))
            clip = {"clip": {"x": left, "y": top_, "width": right - left,
                             "height": bottom - top_, "scale": 1}}  # fmt: skip
        image = await page.call("Page.captureScreenshot", format="png", **clip)
        out.write_bytes(base64.b64decode(image["data"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8599")
    ap.add_argument(
        "--chrome", default="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    )
    ap.add_argument("--set", choices=("paper", "manual"), default="paper")
    ap.add_argument("--to", default="", help="destination of the demo trip (set `paper`)")
    ap.add_argument("--date", type=date.fromisoformat, default=demo_date(date.today()))
    ap.add_argument("--out", type=Path, default=ROOT / "paper" / "figures")
    ap.add_argument("--port", type=int, default=9333)
    args = ap.parse_args()
    if args.set == "paper" and not args.to:
        ap.error("the set `paper` needs --to, the destination of the demo trip")
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        chrome = subprocess.Popen([args.chrome, "--headless=new", "--disable-gpu",
                                   f"--remote-debugging-port={args.port}",
                                   f"--user-data-dir={profile}", "about:blank"],
                                  stderr=subprocess.DEVNULL)  # fmt: skip
        try:
            for _ in range(100):
                try:
                    urllib.request.urlopen(f"http://localhost:{args.port}/json/version")
                    break
                except OSError:
                    time.sleep(0.2)
            for shot in shots(args.set, args.date, args.to):
                req = urllib.request.Request(f"http://localhost:{args.port}/json/new?about:blank",
                                             method="PUT")  # fmt: skip
                target = json.loads(urllib.request.urlopen(req).read())
                url = f"{args.url}/?{urllib.parse.urlencode(shot.params)}"
                asyncio.run(_shoot(target["webSocketDebuggerUrl"], url, shot, args.out / shot.name))
                print(f"wrote {args.out / shot.name}")
        finally:
            chrome.terminate()
            chrome.wait(timeout=10)


if __name__ == "__main__":
    main()
