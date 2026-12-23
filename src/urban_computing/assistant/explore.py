"""Your view (UC-107, D-043): the passenger builds the restriction R of "Q of the R x are S".

Official punctuality figures are network-wide (all trains, regions, months). Here the
passenger narrows R step by step: line, then station, time band and days. For every step of
the narrowing trail (network → line → station → time → days) the view model gives

- the official-style crisp share: measured arrivals less than `crisp_baseline.
  punctual_threshold_minutes` late (the 3-minute rule, D-007);
- the fuzzy sentences for the arrival-delay words, each shown only if it is valid
  (v = μ_Q(p̂) ≥ β) and passes the H1.2 evidence check (D-032 R2): its truth stays ≥ β over
  the confidence interval of p̂, with train runs as clusters. Same function and settings as
  H1.2 and the app's answer view (`assistant.engine.summary_evidence`):
  `fuzzy.evidence.evidence_interval` with `mining.evidence_interval`, `evidence_ci_level`
  and `evidence_cluster`. A word that does not hold is reported with its measured share only.

App only: no study parameter, hypothesis or paper number depends on this module.
Inputs are the ARRIVALS table (data/schemas.py) of the app's data window; rows without a
measured delay (cancelled or unmeasured) are left out, as in H1.2.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from urban_computing.evaluation.segments import WEEKDAY_GROUPS
from urban_computing.fuzzy.evidence import (
    DEFAULT_INTERVAL,
    evidence_interval,
    interval_from_sums,
    passes_evidence,
)
from urban_computing.fuzzy.miner import (
    QUANTIFIER_TEXT,
    TIME_BAND_TEXT,
    WEEKDAY_TEXT,
    render_sentence,
)
from urban_computing.fuzzy.vocabulary import Vocabulary

ATTRIBUTE = "arrival_delay_minutes"
HEADLINE_WORD = "on_time"  # the word of the narrowing trail (the official view's question)
DEFAULT_CLUSTER = ("operating_day", "journey_id")  # train runs, as H1.2 (D-032)
LINE_COLUMNS = ("operator_abbr", "product", "line")  # the H1.2 line key (D-032)
MIN_N = 30  # fewer measured arrivals: flagged as a small sample (as evaluation/segments.py)
DAYS = ("all", *WEEKDAY_GROUPS)
WORD_TEXT = {"on_time": "on time", "slightly_late": "slightly late", "late": "late",
             "very_late": "very late"}  # fmt: skip


@dataclass(frozen=True)
class Restriction:
    """The passenger's R: line key "operator/product/line" (None = the whole network),
    station name, time band key (config `time_bands`) and day group (`DAYS`)."""

    line: str | None = None
    stop: str | None = None
    time_band: str | None = None
    days: str = "all"

    def __post_init__(self) -> None:
        if self.days not in DAYS:
            raise ValueError(f"days must be one of {DAYS}, got {self.days!r}")


def line_key(operator: str, product: str, line: str) -> str:
    """The H1.2 line key, e.g. "CJ/Zug/R36" (a bare label such as "S1" is reused by
    different networks, so the operator is part of the key)."""
    return f"{operator}/{product}/{line}"


def line_label(key: str) -> str:
    """Display text of a line key: "R36 (CJ)"."""
    operator, _, rest = key.partition("/")
    line = rest.partition("/")[2]
    return f"{line} ({operator})"


class Index:
    """Row arrays of the arrivals for fast restriction masks (build once per data window).

    Keeps only rows with a measured delay. `line_keys` / `stops` are the sorted distinct
    values; `cluster` numbers the train runs (`cluster_columns`, default operating day ×
    journey) as in H1.2."""

    def __init__(self, arrivals: pd.DataFrame, cluster_columns=DEFAULT_CLUSTER) -> None:
        rows = arrivals[arrivals["delay_min"].notna()]
        self.delay = rows["delay_min"].to_numpy(dtype=np.float64)
        lines = rows.groupby(list(LINE_COLUMNS), sort=True, observed=True, dropna=False)
        self.line_code = lines.ngroup().to_numpy()
        self.line_keys = [line_key(*(str(v) for v in k)) for k in lines.groups]
        self.stop_code, stops = pd.factorize(rows["stop_name"].astype(str), sort=True)
        self.stops = [str(s) for s in stops]
        first_id = rows.groupby(rows["stop_name"].astype(str), sort=True)["stop_id"].first()
        self.stop_ids = [str(first_id.get(s, "")) for s in self.stops]
        self.band = rows["time_band"].astype(str).to_numpy()
        planned = pd.to_datetime(rows["planned_arrival"], utc=True)
        epoch = pd.Timestamp("1970-01-01", tz="UTC")
        self.planned = ((planned - epoch) // pd.Timedelta(minutes=1)).to_numpy()  # minutes
        self.operator_code, operators = pd.factorize(rows["operator_abbr"].astype(str), sort=True)
        self.operators = [str(o) for o in operators]
        self.weekday = rows["weekday"].to_numpy()
        cols = list(cluster_columns)
        self.cluster = rows.groupby(cols, sort=True, dropna=False).ngroup().to_numpy()
        self.n = len(rows)

    def mask(self, r: Restriction) -> np.ndarray:
        """Boolean mask of the rows in R (all True for the whole network)."""
        m = np.ones(self.n, dtype=bool)
        if r.line is not None:
            code = self.line_keys.index(r.line) if r.line in self.line_keys else -1
            m &= self.line_code == code
        if r.stop is not None:
            code = self.stops.index(r.stop) if r.stop in self.stops else -1
            m &= self.stop_code == code
        if r.time_band is not None:
            m &= self.band == r.time_band
        if r.days != "all":
            m &= np.isin(self.weekday, WEEKDAY_GROUPS[r.days])
        return m


def build_index(arrivals: pd.DataFrame, config: dict) -> Index:
    """`Index` with the evidence clusters of the config (`mining.evidence_cluster`, default
    train runs), so the check uses the same clusters as H1.2."""
    cols = (config.get("mining") or {}).get("evidence_cluster") or DEFAULT_CLUSTER
    return Index(arrivals, tuple(cols))


def line_options(index: Index, stop: str | None = None) -> list[tuple[str, int]]:
    """(line key, measured arrivals) of the lines that stop at `stop` (all lines if None),
    sorted by key."""
    m = index.mask(Restriction(stop=stop))
    counts = np.bincount(index.line_code[m], minlength=len(index.line_keys))
    return [(k, int(counts[i])) for i, k in enumerate(index.line_keys) if counts[i] > 0]


def stop_options(index: Index, line: str | None) -> list[tuple[str, int]]:
    """(station, measured arrivals) of the stations the line stops at, sorted by name;
    all stations for the whole network."""
    m = index.mask(Restriction(line=line))
    counts = np.bincount(index.stop_code[m], minlength=len(index.stops))
    return [(s, int(counts[i])) for i, s in enumerate(index.stops) if counts[i] > 0]


def levels(r: Restriction) -> list[tuple[str, Restriction]]:
    """The narrowing trail: (step, R) from the whole network to the passenger's full R, one
    step per part the passenger set (line, station, time band, days, in that order)."""
    out = [("network", Restriction())]
    cur = Restriction()
    for part, value in (("line", r.line), ("stop", r.stop), ("time_band", r.time_band)):
        if value is not None:
            cur = replace(cur, **{part: value})
            out.append((part, cur))
    if r.days != "all":
        out.append(("days", replace(cur, days=r.days)))
    return out


def step_text(step: str, r: Restriction) -> str:
    """Label of a trail step, e.g. "+ line R36 (CJ)", "+ at Olten"."""
    if step == "network":
        return "All trains (network)"
    if step == "line":
        return f"+ line {line_label(r.line)}" if r.line else "+ line"
    if step == "stop":
        return f"+ at {r.stop}"
    if step == "time_band":
        return "+ " + TIME_BAND_TEXT.get(r.time_band or "", str(r.time_band))
    return "+ " + WEEKDAY_TEXT.get(r.days, r.days)


def _labels(r: Restriction) -> tuple[str | None, str]:
    """(restriction label, segment) for `fuzzy.miner.render_sentence`."""
    parts = []
    if r.line is not None:
        operator, _, rest = r.line.partition("/")
        parts += [f"operator={operator}", f"line={rest.partition('/')[2]}"]
    if r.time_band is not None:
        parts.append(f"time_band={r.time_band}")
    if r.days != "all":
        parts.append(f"weekday_group={r.days}")
    segment = f"hub={r.stop}" if r.stop is not None else "network"
    return ("&".join(parts) or None), segment


def crisp_share(delays: np.ndarray, threshold: float) -> float:
    """Share of measured arrivals less than `threshold` minutes late (NaN if none)."""
    d = delays[~np.isnan(delays)]
    return float(np.mean(d < threshold)) if len(d) else float("nan")


def word_summary(
    delays: np.ndarray, clusters: np.ndarray, word: str, r: Restriction, vocab: Vocabulary,
    config: dict,
) -> dict:  # fmt: skip
    """The best core quantifier for "Q of the R arrivals are <word>" and its checks.

    p̂ = mean μ_S over the rows; the quantifier with the highest truth v = μ_Q(p̂); `valid` if
    v ≥ β; evidence only for valid sentences (`evidence_interval`, the H1.2 settings);
    `holds` = valid and evidence passes. `sentence` is set only if it holds."""
    mining = config["mining"]
    beta = float(mining["beta"])
    mu = vocab.summarizers[ATTRIBUTE][word](delays)
    n = len(delays)
    out = {"word": word, "word_text": WORD_TEXT.get(word, word.replace("_", " ")), "n": n,
           "n_runs": int(len(np.unique(clusters))), "p_hat": float(np.mean(mu)) if n else
           float("nan"), "quantifier": None, "truth": float("nan"), "valid": False,
           "lo": float("nan"), "hi": float("nan"), "v_low": float("nan"), "holds": False,
           "sentence": None}  # fmt: skip
    if not n:
        return out
    core = vocab.quantifiers["core"]
    q, v = max(((q, float(fn(np.asarray(out["p_hat"])))) for q, fn in core.items()),
               key=lambda t: t[1])  # fmt: skip
    out.update(quantifier=q, truth=v, valid=v >= beta)
    if out["valid"]:
        ev = evidence_interval(mu, clusters, core[q],
                               float(mining.get("evidence_ci_level", 0.95)),
                               str(mining.get("evidence_interval", DEFAULT_INTERVAL)))  # fmt: skip
        out.update(lo=ev["lo"], hi=ev["hi"], v_low=ev["v_low"],
                   holds=passes_evidence(ev["n_clusters"], ev["v_low"], beta))  # fmt: skip
    if out["holds"]:
        restriction, segment = _labels(r)
        out["sentence"] = render_sentence(q, f"{ATTRIBUTE}:{word}", restriction, segment)
    return out


def level_summary(
    index: Index, r: Restriction, vocab: Vocabulary, config: dict, words=(HEADLINE_WORD,)
) -> dict:
    """Crisp share and fuzzy word summaries of the rows in R."""
    m = index.mask(r)
    delays, clusters = index.delay[m], index.cluster[m]
    threshold = float(config["crisp_baseline"]["punctual_threshold_minutes"])
    summaries = [word_summary(delays, clusters, w, r, vocab, config) for w in words]
    out = {"n": int(m.sum()), "n_runs": int(len(np.unique(clusters))),
           "crisp_punctual": crisp_share(delays, threshold), "threshold": threshold,
           "words": summaries}  # fmt: skip
    out["small"] = out["n"] < MIN_N or out["n_runs"] < 2
    return out


def contrast(network: dict, local: dict) -> bool:
    """True if both levels have a holding sentence for the same word with different
    quantifiers: the network-wide sentence hides the passenger's R (the H1b situation)."""
    return bool(network["holds"] and local["holds"]
                and network["quantifier"] != local["quantifier"])  # fmt: skip


def station_summaries(
    index: Index, r: Restriction, vocab: Vocabulary, config: dict
) -> pd.DataFrame:
    """The *on time* summary at every station, for the passenger's R without its station
    (the map view): one row per station with measured arrivals, columns stop, stop_id, n,
    n_runs, crisp_punctual, p_hat, quantifier, truth, holds, small.

    Batched like H1.2 (`fuzzy.evidence.interval_from_sums` over per-station cluster sums):
    the same p̂, best core quantifier, β, interval, level and clusters as `word_summary`, so
    each station's outcome equals `word_summary` on that station's rows (tested)."""
    mining = config["mining"]
    beta = float(mining["beta"])
    base = replace(r, stop=None)
    m = index.mask(base)
    st, d, cl = index.stop_code[m], index.delay[m], index.cluster[m]
    k = len(index.stops)
    mu = vocab.summarizers[ATTRIBUTE][HEADLINE_WORD](d)
    threshold = float(config["crisp_baseline"]["punctual_threshold_minutes"])
    n = np.bincount(st, minlength=k).astype(np.float64)
    total = np.bincount(st, weights=mu, minlength=k)
    punctual = np.bincount(st, weights=(d < threshold).astype(np.float64), minlength=k)
    width = int(cl.max()) + 1 if len(cl) else 1
    pairs, inverse = np.unique(st.astype(np.int64) * width + cl, return_inverse=True)
    n_g = np.bincount(inverse).astype(np.float64)
    s_g = np.bincount(inverse, weights=mu)
    owner = (pairs // width).astype(np.int64)
    g = np.bincount(owner, minlength=k).astype(np.float64)
    sums = (n, total, g, np.bincount(owner, weights=s_g * s_g, minlength=k),
            np.bincount(owner, weights=n_g * s_g, minlength=k),
            np.bincount(owner, weights=n_g * n_g, minlength=k))  # fmt: skip
    level = float(mining.get("evidence_ci_level", 0.95))
    method = str(mining.get("evidence_interval", DEFAULT_INTERVAL))
    with np.errstate(divide="ignore", invalid="ignore"):
        parts = interval_from_sums(*sums, level=level, method=method)
        p_hat = np.where(n > 0, total / n, np.nan)
        crisp = np.where(n > 0, punctual / n, np.nan)
    core = vocab.quantifiers["core"]
    names = list(core)
    truths = np.vstack([np.asarray(core[q](np.nan_to_num(p_hat)), dtype=np.float64) for q in names])
    best = np.argmax(truths, axis=0)  # ties: the first in vocabulary order, as word_summary
    truth = truths[best, np.arange(k)]
    v_low = np.full(k, np.nan)
    for i, q in enumerate(names):
        sel = best == i
        v_low[sel] = np.minimum(core[q](parts["lo"][sel]), core[q](parts["hi"][sel]))
    holds = (truth >= beta) & (g >= 2) & np.isfinite(v_low) & (v_low >= beta)
    out = pd.DataFrame({"stop": index.stops, "stop_id": index.stop_ids, "n": n.astype(int),
                        "n_runs": g.astype(int), "crisp_punctual": crisp, "p_hat": p_hat,
                        "quantifier": [names[b] for b in best], "truth": truth,
                        "holds": holds})  # fmt: skip
    out["small"] = (out["n"] < MIN_N) | (out["n_runs"] < 2)
    return out[out["n"] > 0].reset_index(drop=True)


def view_model(index: Index, r: Restriction, vocab: Vocabulary, config: dict) -> dict:
    """Everything the view shows for R: the narrowing trail (one row per step, with the
    crisp share and the *on time* summary, `hides` where the word differs from the network)
    and the detail of the full R (all arrival-delay words)."""
    trail = []
    network = None
    for step, lr in levels(r):
        s = level_summary(index, lr, vocab, config)
        head = s["words"][0]
        if network is None:
            network = head
        trail.append({"step": step, "label": step_text(step, lr), **s, "headline": head,
                      "hides": step != "network" and contrast(network, head)})  # fmt: skip
    words = tuple(vocab.summarizers[ATTRIBUTE])
    detail = level_summary(index, r, vocab, config, words=words)
    return {"restriction": r, "trail": trail, "detail": detail,
            "hidden": any(row["hides"] for row in trail)}  # fmt: skip


def shares(vm: dict) -> dict:
    """Crisp vs fuzzy split of the arrivals in R (the pie charts), from `view_model`'s detail:
    crisp = {"punctual": share under the threshold, "late": the rest}; fuzzy = {word: mean
    membership} over the arrival-delay words. The delay words form a Ruspini partition
    (methods §1), so the fuzzy shares add up to 1 and can be drawn as one whole."""
    detail = vm["detail"]
    punctual = detail["crisp_punctual"]
    fuzzy = {w["word"]: w["p_hat"] for w in detail["words"]}
    return {"crisp": {"punctual": punctual, "late": 1.0 - punctual}, "fuzzy": fuzzy,
            "threshold": detail["threshold"], "n": detail["n"]}  # fmt: skip


def delay_histogram(
    index: Index, r: Restriction, vocab: Vocabulary, lo: float = -2.0, hi: float = 15.0,
    width: float = 0.5,
) -> dict:  # fmt: skip
    """Arrival delays of R in bins of `width` minutes from `lo` to `hi` (values outside are
    put into the first / last bin), with the word of highest membership at each bin centre
    (the cluster graph). Returns edges, centres, counts (sum = n) and words."""
    d = index.delay[index.mask(r)]
    edges = np.arange(lo, hi + width / 2, width)
    counts, _ = np.histogram(np.clip(d, lo, hi - 1e-9), bins=edges)
    centres = (edges[:-1] + edges[1:]) / 2
    sets = vocab.summarizers[ATTRIBUTE]
    names = list(sets)
    mus = np.vstack([np.asarray(sets[w](centres), dtype=np.float64) for w in names])
    words = [names[i] for i in np.argmax(mus, axis=0)]
    return {"edges": edges, "centres": centres, "counts": counts.astype(int), "words": words,
            "n": int(len(d))}  # fmt: skip


# ------------------------------------------------------------------ between two stations


@dataclass(frozen=True)
class Between:
    """A trip between two stations on one train run: origin A, destination B, and optional
    operator, time band (of the arrival at A, the time the passenger boards) and day group."""

    origin: str
    destination: str
    operator: str | None = None
    time_band: str | None = None
    days: str = "all"

    def __post_init__(self) -> None:
        if self.days not in DAYS:
            raise ValueError(f"days must be one of {DAYS}, got {self.days!r}")


def destinations(index: Index, origin: str) -> list[tuple[str, int]]:
    """(station, train runs) reached directly from `origin`: stations a run stops at after
    its (first) arrival at the origin, sorted by name. Runs need a measured arrival at the
    origin, so a train that starts there is not counted (the arrivals table has no
    departures)."""
    if origin not in index.stops:
        return []
    at = index.stop_code == index.stops.index(origin)
    first = pd.Series(index.planned[at]).groupby(index.cluster[at]).min()
    sel = np.isin(index.cluster, first.index.to_numpy())
    later = index.planned[sel] > first.reindex(index.cluster[sel]).to_numpy()
    codes = index.stop_code[sel][later]
    runs = pd.Series(index.cluster[sel][later]).groupby(codes).nunique()
    return sorted((index.stops[int(c)], int(n)) for c, n in runs.items())


def od_pairs(index: Index, q: Between) -> pd.DataFrame:
    """One row per train run that arrives at A and later at B (both measured), filtered by
    operator, time band at A and day group: run, line key, operator, delay at A and B
    (minutes), planned arrival minutes t_a / t_b, change = delay at B − delay at A (positive:
    lost time on the way)."""
    cols = ["run", "line", "operator", "t_a", "t_b", "d_a", "d_b", "change"]
    if q.origin not in index.stops or q.destination not in index.stops:
        return pd.DataFrame(columns=cols)
    ma = index.stop_code == index.stops.index(q.origin)
    mb = index.stop_code == index.stops.index(q.destination)
    a = pd.DataFrame({"run": index.cluster[ma], "t_a": index.planned[ma], "d_a": index.delay[ma],
                      "band": index.band[ma]})  # fmt: skip
    b = pd.DataFrame({"run": index.cluster[mb], "t_b": index.planned[mb], "d_b": index.delay[mb],
                      "line_code": index.line_code[mb], "op_code": index.operator_code[mb],
                      "weekday": index.weekday[mb]})  # fmt: skip
    p = a.merge(b, on="run")
    p = p[p["t_b"] > p["t_a"]].sort_values(["run", "t_a"]).drop_duplicates("run", keep="last")
    if q.time_band is not None:
        p = p[p["band"] == q.time_band]
    if q.days != "all":
        p = p[p["weekday"].isin(WEEKDAY_GROUPS[q.days])]
    p = p.assign(line=[index.line_keys[int(c)] for c in p["line_code"]],
                 operator=[index.operators[int(c)] for c in p["op_code"]])  # fmt: skip
    if q.operator is not None:
        p = p[p["operator"] == q.operator]
    p = p.assign(change=p["d_b"] - p["d_a"])
    return p[cols].reset_index(drop=True)


def od_sentence(w: dict, q: Between) -> str | None:
    """'Most of the trains from A arrive at B on time.' (only for a holding summary)."""
    if not w["holds"]:
        return None
    qt = QUANTIFIER_TEXT.get(w["quantifier"], str(w["quantifier"]))
    return f"{qt} of the trains from {q.origin} arrive at {q.destination} {w['word_text']}."


def _od_summary(p: pd.DataFrame, q: Between, vocab: Vocabulary, config: dict,
                words=(HEADLINE_WORD,)) -> dict:  # fmt: skip
    d = p["d_b"].to_numpy(dtype=np.float64)
    runs = p["run"].to_numpy()
    threshold = float(config["crisp_baseline"]["punctual_threshold_minutes"])
    summaries = []
    for word in words:
        w = word_summary(d, runs, word, Restriction(stop=q.destination), vocab, config)
        w["sentence"] = od_sentence(w, q)
        summaries.append(w)
    change = p["change"].to_numpy(dtype=np.float64)
    return {"n": int(len(p)), "crisp_punctual": crisp_share(d, threshold), "threshold": threshold,
            "words": summaries, "median_change": float(np.median(change)) if len(change)
            else float("nan"), "small": len(p) < MIN_N}  # fmt: skip


def od_view_model(index: Index, q: Between, vocab: Vocabulary, config: dict) -> dict:
    """Everything the "between two stations" mode shows: all direct runs A → B (crisp share
    and all four words at B, the median delay change on the way) and one row per line
    (runs, crisp share and the *on time* summary at B, median change), most runs first."""
    p = od_pairs(index, q)
    words = tuple(vocab.summarizers[ATTRIBUTE])
    overall = _od_summary(p, q, vocab, config, words=words)
    lines = []
    for key, g in p.groupby("line", sort=False):
        s = _od_summary(g, q, vocab, config)
        lines.append({"line": key, "label": line_label(key), **s, "headline": s["words"][0]})
    lines.sort(key=lambda row: (-row["n"], row["line"]))
    detail = {"n": overall["n"], "crisp_punctual": overall["crisp_punctual"],
              "threshold": overall["threshold"], "words": overall["words"]}  # fmt: skip
    return {"query": q, "pairs": p, "overall": overall, "lines": lines, "detail": detail,
            "operators": sorted(p["operator"].unique()) if len(p) else []}  # fmt: skip


def od_histogram(p: pd.DataFrame, vocab: Vocabulary, lo: float = -2.0, hi: float = 15.0,
                 width: float = 0.5) -> dict:  # fmt: skip
    """`delay_histogram` for the delays at B of the runs A → B."""
    d = p["d_b"].to_numpy(dtype=np.float64)
    edges = np.arange(lo, hi + width / 2, width)
    counts, _ = np.histogram(np.clip(d, lo, hi - 1e-9), bins=edges)
    centres = (edges[:-1] + edges[1:]) / 2
    sets = vocab.summarizers[ATTRIBUTE]
    names = list(sets)
    mus = np.vstack([np.asarray(sets[w](centres), dtype=np.float64) for w in names])
    return {"edges": edges, "centres": centres, "counts": counts.astype(int),
            "words": [names[i] for i in np.argmax(mus, axis=0)], "n": int(len(d))}  # fmt: skip


def od_route(index: Index, p: pd.DataFrame) -> list[tuple[str, int]]:
    """(station, runs) of the stops the runs A → B make on the way (A and B included), for
    the map."""
    if p.empty:
        return []
    t_a = pd.Series(p["t_a"].to_numpy(), index=p["run"].to_numpy())
    t_b = pd.Series(p["t_b"].to_numpy(), index=p["run"].to_numpy())
    sel = np.isin(index.cluster, p["run"].to_numpy())
    runs, t = index.cluster[sel], index.planned[sel]
    inside = (t >= t_a.reindex(runs).to_numpy()) & (t <= t_b.reindex(runs).to_numpy())
    counts = pd.Series(runs[inside]).groupby(index.stop_code[sel][inside]).nunique()
    return sorted((index.stops[int(c)], int(n)) for c, n in counts.items())


def _stops_in_order(index: Index, rows: np.ndarray) -> list[str]:
    """Station names of the index rows `rows` (one run), in planned-time order."""
    order = rows[np.argsort(index.planned[rows], kind="stable")]
    names = [index.stops[int(c)] for c in index.stop_code[order]]
    return [s for i, s in enumerate(names) if i == 0 or s != names[i - 1]]


def od_paths(index: Index, p: pd.DataFrame) -> list[dict]:
    """The route lines of A → B for the map: per line of `p` (as `od_pairs`), the stops in
    planned-time order of its run with the most measured stops between A and B (A and B
    included). Output: [{line, stops: [names], runs}], most runs first."""
    if p.empty:
        return []
    t_a = pd.Series(p["t_a"].to_numpy(), index=p["run"].to_numpy())
    t_b = pd.Series(p["t_b"].to_numpy(), index=p["run"].to_numpy())
    sel = np.flatnonzero(np.isin(index.cluster, p["run"].to_numpy()))
    runs, t = index.cluster[sel], index.planned[sel]
    inside = (t >= t_a.reindex(runs).to_numpy()) & (t <= t_b.reindex(runs).to_numpy())
    sel, runs = sel[inside], runs[inside]
    count = pd.Series(1, index=runs).groupby(level=0).sum()
    out = []
    for line, group in p.groupby("line", sort=True):
        best = count.reindex(group["run"].to_numpy()).fillna(0)
        run = int(best.sort_index(kind="stable").idxmax())
        out.append({"line": str(line), "stops": _stops_in_order(index, sel[runs == run]),
                    "runs": int(len(group))})  # fmt: skip
    return sorted(out, key=lambda x: (-x["runs"], x["line"]))


def line_path(index: Index, line: str) -> list[str]:
    """The stops of the line's run with the most measured stops, in planned-time order (the
    route drawn on the map when a line is chosen); [] for an unknown line."""
    if line not in index.line_keys:
        return []
    rows = np.flatnonzero(index.line_code == index.line_keys.index(line))
    if rows.size == 0:
        return []
    count = pd.Series(1, index=index.cluster[rows]).groupby(level=0).sum()
    run = int(count.sort_index(kind="stable").idxmax())
    return _stops_in_order(index, rows[index.cluster[rows] == run])
