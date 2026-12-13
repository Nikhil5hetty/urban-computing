#!/usr/bin/env python3
"""Render the deck's animations to GIFs for the PowerPoint/Keynote deck (UC-102).

    python3 slides/build_deck.py                  # deck/index.html first
    uv run python slides/pptx/render_gifs.py      # -> slides/pptx/media/*.gif

Each animation in the HTML deck exposes ``window.deckAnim[name] = {duration, draw, selector}``
where ``draw(t)`` draws the frame at time t (ms). Headless Chrome (DevTools protocol, as in
app/screenshots.py) draws every frame and screenshots the element; Pillow writes a GIF that
plays once and holds its last frame, or loops (Keynote and PowerPoint play GIFs in the slideshow).
Same drawing code as the HTML deck, so both decks show the same frames. Needs Google Chrome;
`websockets` and Pillow come with the project environment.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "slides" / "deck" / "index.html"
OUT = ROOT / "slides" / "pptx" / "media"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# name -> (slide hash in the deck, output file, pixels per deck pixel, loops)
ANIMATIONS = {
    "titleTrain": ("0", "title-train.gif", 2.0, False),
    "journeys": ("1", "journeys.gif", 1.5, True),
    "trip": ("2", "trip.gif", 1.5, False),
    "map": ("4", "related-map.gif", 1.25, False),
    "lanes": ("5", "design-lanes.gif", 1.25, False),
    "personas": ("13.3", "personas.gif", 2.0, False),  # a still (duration 0: one frame)
    "plannerCard": ("13.3", "planner-card.gif", 2.0, False),  # a still
}
HOLD_MS = 600_000  # play once: last frame holds 10 min, under the 655 s GIF cap after merging
LOOP_HOLD_MS = 3000  # loop: last frame holds this long (or deckAnim[name].hold), then restarts


async def _render(
    ws_url: str, name: str, slide: str, out: Path, fps: int, scale: float, loop: bool
) -> int:
    ws = await websockets.connect(ws_url, max_size=256 * 1024 * 1024)
    ids = iter(range(1, 1_000_000))

    async def call(method: str, **params):
        i = next(ids)
        await ws.send(json.dumps({"id": i, "method": method, "params": params}))
        while True:
            msg = json.loads(await ws.recv())
            if msg.get("id") == i:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    async def js(expr: str):
        res = await call("Runtime.evaluate", expression=expr, returnByValue=True)
        if "exceptionDetails" in res:
            raise RuntimeError(f"{expr}: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    await call("Emulation.setDeviceMetricsOverride", width=1920, height=1080,
               deviceScaleFactor=scale, mobile=False)  # fmt: skip
    await call("Page.navigate", url=f"{DECK.as_uri()}?static#{slide}")
    for _ in range(100):
        if await js(
            f"!!(window.deckAnim && window.deckAnim.{name} && document.fonts.status === 'loaded')"
        ):
            break
        await asyncio.sleep(0.1)
    else:
        raise RuntimeError(f"deckAnim.{name} not found in {DECK}")
    duration = await js(f"deckAnim.{name}.duration")
    hold = await js(f"deckAnim.{name}.hold || {LOOP_HOLD_MS}") if loop else HOLD_MS
    rect = f"document.querySelector(deckAnim.{name}.selector).getBoundingClientRect()"
    box = await js(f"(() => {{ const r = {rect}; return [r.x, r.y, r.width, r.height]; }})()")
    clip = dict(zip(("x", "y", "width", "height"), box, strict=True), scale=1)
    # where the element sits on the 1920 x 1080 slide, and its links (href and box), for
    # build_pptx.py, which lays click areas over the GIF there
    links = await js(
        f"[...document.querySelector(deckAnim.{name}.selector).querySelectorAll('a[href]')]"
        ".map((a) => { const r = a.getBoundingClientRect();"
        " return {href: a.getAttribute('href'), x: r.x, y: r.y, w: r.width, h: r.height}; })"
    )
    place = dict(zip("xywh", box, strict=True), links=links)
    out.with_suffix(".json").write_text(json.dumps(place))
    n = round(duration / 1000 * fps)
    frames = []
    for k in range(n + 1):
        await js(f"deckAnim.{name}.draw({duration * k / n if n else 0})")  # n = 0: a still
        shot = await call("Page.captureScreenshot", format="png", clip=clip)
        frames.append(Image.open(io.BytesIO(base64.b64decode(shot["data"]))).convert("RGB"))
    await ws.close()
    # one palette for all frames (from the last, fullest frame) so colours do not flicker
    palette = frames[-1].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    pal = palette.getpalette() or []
    for i in range(0, len(pal) - 2, 3):  # near-white -> slide white, so no grey box shows
        if min(pal[i : i + 3]) >= 245:
            pal[i : i + 3] = [255, 255, 255]
    palette.putpalette(pal)
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    durations = [round(1000 / fps)] * n + [hold]
    extra = {"loop": 0} if loop else {}  # loop=0: forever; no loop key: plays once
    gif[0].save(out, save_all=True, append_images=gif[1:], duration=durations, disposal=1,
                optimize=False, **extra)  # fmt: skip
    return len(gif)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--fps", type=int, default=20)
    ap.add_argument("--chrome", default=CHROME)
    ap.add_argument("--port", type=int, default=9334)
    args = ap.parse_args(argv)
    if not DECK.is_file():
        print(f"{DECK} missing: run python3 slides/build_deck.py first")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        chrome = subprocess.Popen([args.chrome, "--headless=new", "--disable-gpu",
                                   "--allow-file-access-from-files",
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
            for name, (slide, filename, scale, loop) in ANIMATIONS.items():
                req = urllib.request.Request(f"http://localhost:{args.port}/json/new?about:blank",
                                             method="PUT")  # fmt: skip
                target = json.loads(urllib.request.urlopen(req).read())
                out = OUT / filename
                n = asyncio.run(_render(target["webSocketDebuggerUrl"], name, slide, out,
                                        args.fps, scale, loop))  # fmt: skip
                print(
                    f"wrote {out.relative_to(ROOT)} ({n} frames, {out.stat().st_size // 1024} KB)"
                )
        finally:
            chrome.terminate()
            chrome.wait(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
