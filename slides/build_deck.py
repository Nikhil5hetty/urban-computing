#!/usr/bin/env python3
"""Build the HTML seminar deck (UC-102) from the generated paper numbers.

    make paper-numbers                        # results/results.json -> paper/numbers.tex
    python3 slides/build_deck.py              # deck/template.html -> deck/index.html
    python3 slides/build_deck.py --check      # invariant I6 for the deck template

The template names every result as a placeholder ``{{MacroName}}``, where ``MacroName`` is a
macro of ``paper/numbers.tex`` (``\\newcommand{\\MacroName}{value}``). The build replaces each
placeholder with the macro value converted from TeX to plain text (``51\\%`` -> ``51%``,
``$-58$`` -> ``−58``, ``2--3\\%`` -> ``2–3%``) and fails on an unknown macro.
``{{config:DecisionSets}}`` and ``{{config:Quantifiers}}`` are the fuzzy decision words and
quantifiers of ``config/vocabulary.yaml`` as JSON, so drawings follow the config.
``{{fact:Name}}`` is a cited figure that is not a result of this study (SBB's published
punctuality, say) from ``slides/deck/facts.json``, where each figure keeps its source URL.
``{{app:Name}}`` is a number of the app's own data window and demo trip, generated into
``slides/deck/app.json`` by ``slides/app_numbers.py`` from the data the demo runs on.

``--check`` is the deck's version of ``scripts/check_paper_numbers.py``: the visible text of
the template (text nodes and the ``alt`` / ``title`` / ``aria-label`` attributes, outside
``<style>`` and ``<script>``) may hold no decimal number and no percentage; plain integers
(clock times, "3-minute rule") are out of scope, as for the paper. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = ROOT / "paper" / "numbers.tex"
TEMPLATE = ROOT / "slides" / "deck" / "template.html"
OUTPUT = ROOT / "slides" / "deck" / "index.html"
VOCABULARY = ROOT / "config" / "vocabulary.yaml"
FACTS = ROOT / "slides" / "deck" / "facts.json"
PENDING = ROOT / "slides" / "deck" / "pending.json"
APP = ROOT / "slides" / "deck" / "app.json"
PENDING_HTML = '<span class="pending">pending</span>'
PENDING_SVG = '<tspan class="pending">pending</tspan>'

_MACRO = re.compile(r"^\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$")
PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z]+)\s*\}\}")
CONFIG_PLACEHOLDER = re.compile(r"\{\{\s*config:([A-Za-z]+)\s*\}\}")
FACT_PLACEHOLDER = re.compile(r"\{\{\s*fact:([A-Za-z]+)\s*\}\}")
APP_PLACEHOLDER = re.compile(r"\{\{\s*app:([A-Za-z]+)\s*\}\}")
DECIMAL = re.compile(r"(?<![\w.])\d*[.,]\d+(?![\w])|(?<![\w.])\d+[.,]\d+")
PERCENT = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?\s*(?:%|percent\b|per\s*cent\b)", re.I)
_VISIBLE_ATTRS = {"alt", "title", "aria-label"}


def read_macros(path: Path = NUMBERS) -> dict[str, str]:
    """Macro name -> raw TeX value of every one-line ``\\newcommand`` in ``path``."""
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _MACRO.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def tex_to_text(value: str, escape: bool = True) -> str:
    """Convert a generated macro value (TeX) to HTML-escaped plain text.

    Handles what ``scripts/export_paper_numbers.py`` emits: escaped ``\\%``, ``\\&``, ``\\#``,
    ``\\_`` (sentences), inline math ``$...$`` (a minus inside becomes U+2212) and ``--``
    (en dash). Anything else that looks like TeX raises ``ValueError`` so that a new macro
    form is noticed, not shown raw.
    """
    text = re.sub(r"\$([^$]*)\$", lambda m: m.group(1).replace("-", "−"), value)
    text = re.sub(r"\\([%&#_])", r"\1", text).replace("--", "–")
    if re.search(r"[\\{}$~]", text):
        raise ValueError(f"unsupported TeX in macro value: {value!r}")
    return html.escape(text, quote=False) if escape else text


def _yaml_lists(path: Path) -> dict[tuple[str, ...], list[float | None]]:
    """Every ``key: [numbers]`` line of a simple YAML file, keyed by its nesting path, e.g.
    ``("quantifiers", "core", "few") -> [None, None, 0.1, 0.35]``. Lists that are not JSON
    numbers (``[safe, at_risk]``) are skipped. Enough for config/vocabulary.yaml."""
    out: dict[tuple[str, ...], list[float | None]] = {}
    stack: list[tuple[int, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key, _, rest = line.strip().partition(":")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        rest = rest.strip()
        if not rest:
            stack.append((indent, key))
        elif rest.startswith("["):
            try:
                out[(*(k for _, k in stack), key)] = json.loads(rest)
            except json.JSONDecodeError:
                continue
    return out


def _block(lists: dict[tuple[str, ...], list], prefix: tuple[str, ...]) -> dict[str, list]:
    return {k[-1]: v for k, v in lists.items() if k[:-1] == prefix}


def read_config(path: Path = VOCABULARY) -> dict[str, str]:
    """Config values for ``{{config:Name}}``, as JSON of trapezoid corners [a, b, c, d]:
    ``DecisionSets`` = ``decision_sets`` (safe / at_risk / risky over p_miss) and
    ``Quantifiers`` = ``quantifiers.core`` (few / about_half / most over a share)."""
    lists = _yaml_lists(path)
    sets = _block(lists, ("decision_sets",))
    quantifiers = _block(lists, ("quantifiers", "core"))
    if set(sets) != {"safe", "at_risk", "risky"}:
        raise ValueError(f"decision_sets in {path} must define safe, at_risk, risky: {sets}")
    if set(quantifiers) != {"few", "about_half", "most"}:
        raise ValueError(f"quantifiers.core in {path} must define few, about_half, most")
    return {"DecisionSets": json.dumps(sets), "Quantifiers": json.dumps(quantifiers)}


def read_facts(path: Path = FACTS) -> dict[str, str]:
    """Cited figures for ``{{fact:Name}}``: name -> value as shown. Every entry of the JSON
    file (keys not starting with ``_``) must carry ``value``, ``what``, ``source`` (URL) and
    ``read`` (date), so no figure reaches a slide without its source."""
    out: dict[str, str] = {}
    for name, entry in json.loads(path.read_text(encoding="utf-8")).items():
        if name.startswith("_"):
            continue
        missing = {"value", "what", "source", "read"} - set(entry)
        if missing or not str(entry.get("source", "")).startswith("https://"):
            raise ValueError(f"fact {name} in {path} needs value, what, https source, read")
        out[name] = str(entry["value"])
    return out


def read_app(path: Path = APP) -> dict[str, str]:
    """Values for ``{{app:Name}}`` (generated by slides/app_numbers.py); {} if not built."""
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def read_pending(path: Path = PENDING):
    """The results switch: a predicate ``name -> bool`` that is true for macros shown as
    'pending' (slides/deck/pending.json: ``pending``, ``prefixes``, ``except``); always false
    when the switch is off or the file is missing."""
    if not path.is_file():
        return lambda name: False
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("pending"):
        return lambda name: False
    prefixes, unless = tuple(cfg.get("prefixes", [])), tuple(cfg.get("except", []))
    return lambda name: name.startswith(prefixes) and not any(u in name for u in unless)


def _fill(template: str, value, pending) -> str:
    """Replace ``{{Macro}}`` tag by tag: a pending macro becomes empty inside a tag (an
    attribute value, e.g. data-n for a script) and a grey 'pending' tag in text (a tspan
    inside an SVG)."""
    out, svg = [], 0
    for tok in re.split(r"(<[^>]*>)", template):
        in_tag = tok.startswith("<")
        if in_tag:
            low = tok[:5].lower()
            svg += low.startswith("<svg") - low.startswith("</svg")

        def one(m: re.Match, in_tag: bool = in_tag, svg: int = svg) -> str:
            name = m.group(1)
            if not pending(name):
                return value(name)
            return "" if in_tag else (PENDING_SVG if svg > 0 else PENDING_HTML)

        out.append(PLACEHOLDER.sub(one, tok))
    return "".join(out)


def render(
    template: str,
    macros: dict[str, str],
    config: dict[str, str] | None = None,
    facts: dict[str, str] | None = None,
    pending=None,
    app: dict[str, str] | None = None,
) -> str:
    """Replace every ``{{Macro}}``, ``{{config:Name}}`` and ``{{fact:Name}}``; unknown names
    raise ``KeyError``. ``pending(name)`` true: the macro shows as 'pending' (read_pending)."""
    config, facts, app = config or {}, facts or {}, app or {}
    pending = pending or (lambda name: False)
    missing = sorted({n for n in PLACEHOLDER.findall(template) if n not in macros})
    missing += sorted({f"config:{n}" for n in CONFIG_PLACEHOLDER.findall(template)
                       if n not in config})  # fmt: skip
    missing += sorted({f"fact:{n}" for n in FACT_PLACEHOLDER.findall(template) if n not in facts})
    missing += sorted({f"app:{n}" for n in APP_PLACEHOLDER.findall(template) if n not in app})
    if missing:
        raise KeyError(
            f"unknown placeholders (numbers.tex, config, facts, app.json): {', '.join(missing)}"
        )
    out = CONFIG_PLACEHOLDER.sub(lambda m: html.escape(config[m.group(1)], quote=True), template)
    out = FACT_PLACEHOLDER.sub(lambda m: html.escape(facts[m.group(1)], quote=False), out)
    out = APP_PLACEHOLDER.sub(lambda m: html.escape(app[m.group(1)], quote=False), out)
    return _fill(out, lambda name: tex_to_text(macros[name]), pending)


@dataclass(frozen=True)
class Violation:
    line: int
    text: str

    def __str__(self) -> str:
        return f"{TEMPLATE.relative_to(ROOT)}:{self.line}: {self.text}"


class _VisibleText(HTMLParser):
    """Collect (line, text) of the visible text outside <style> and <script>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[tuple[int, str]] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("style", "script"):
            self._skip += 1
        for name, value in attrs:
            if name in _VISIBLE_ATTRS and value:
                self.chunks.append((self.getpos()[0], value))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip and data.strip():
            self.chunks.append((self.getpos()[0], data))


def check(template: str) -> list[Violation]:
    """Decimal numbers and percentages in the template's visible text (empty = I6 pass)."""
    parser = _VisibleText()
    parser.feed(template)
    out: list[Violation] = []
    for line, raw in parser.chunks:
        text = PLACEHOLDER.sub(" ", raw)
        hits = {m.span(): m.group(0) for m in PERCENT.finditer(text)}
        for m in DECIMAL.finditer(text):
            if not any(a <= m.start() < b for a, b in hits):
                hits[m.span()] = m.group(0)
        out.extend(Violation(line, t) for _, t in sorted(hits.items()))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only run the I6 check on the template")
    ap.add_argument("--numbers", type=Path, default=NUMBERS)
    ap.add_argument("--out", type=Path, default=OUTPUT)
    args = ap.parse_args(argv)

    template = TEMPLATE.read_text(encoding="utf-8")
    violations = check(template)
    for v in violations:
        print(v, file=sys.stderr)
    if violations:
        print(f"I6 FAIL: {len(violations)} hand-typed number(s) in the deck", file=sys.stderr)
        return 1
    if args.check:
        print("I6 pass: no hand-typed numbers in the deck template")
        return 0
    if not args.numbers.is_file():
        print(f"{args.numbers} missing: run `make paper-numbers` first", file=sys.stderr)
        return 1
    pending = read_pending()
    rendered = render(template, read_macros(args.numbers), read_config(), read_facts(), pending,
                      read_app())  # fmt: skip
    args.out.write_text(rendered, encoding="utf-8")
    print(f"wrote {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
