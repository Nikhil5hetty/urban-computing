"""UC-078 (D-032 R2): the app's extra explanation sentences follow H1.1 (`evidence` rule);
the default `qc` rule is unchanged."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from tests.factories import preregistered_period
from tests.make_qc_answer_golden import GOLDEN, answers, questions, tables
from tests.test_regression_snapshot import differences
from urban_computing.assistant import engine
from urban_computing.assistant.engine import (
    OWN_ARRIVALS,
    OWN_CONNECTIONS,
    answer,
    hub_arrivals,
    pin_preregistered,
    verify_answer,
)
from urban_computing.assistant.render import EVIDENCE_NOTE, answer_view_model, evidence_text
from urban_computing.fuzzy.evidence import evidence_interval
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
# The qc golden and the rule tests run on the fixed 2-min rule with Qc as the base (D-034),
# on the October period the golden texts were recorded on (D-041).
CONFIG = pin_preregistered(preregistered_period(
    yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
))  # fmt: skip
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
BETA = CONFIG["mining"]["beta"]


def _config(rule: str = "evidence", **mining) -> dict:
    cfg = copy.deepcopy(CONFIG)
    cfg.setdefault("assistant", {})["explanation_rule"] = rule
    cfg["mining"].update(mining)
    return cfg


def _extras(ans):
    return [e for e in ans.explanations if e.restriction not in (OWN_CONNECTIONS, OWN_ARRIVALS)]


# ---------------------------------------------------------------------------- qc unchanged


def test_qc_answers_equal_the_golden_before_uc078():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(answers()))
    assert [a["text"] for a in fresh] == [a["text"] for a in golden]
    assert differences(golden, fresh) == []
    arrivals, connections = tables()
    ans = answer(questions()[0], connections, arrivals, VOCAB, CONFIG)
    assert ans.explanation_rule == "qc" and all(e.evidence is None for e in ans.explanations)


def test_unknown_rule_is_rejected_and_pin_qc():
    arrivals, connections = tables()
    with pytest.raises(ValueError, match="explanation_rule"):
        answer(questions()[0], connections, arrivals, VOCAB, _config("nearest"))
    assert engine.explanation_rule(engine.pin_qc(_config())) == "qc"


# ---------------------------------------------------------------------------- evidence rule


def _candidates(q, arrivals, config):
    hub_rows = hub_arrivals(q, arrivals, config)
    return hub_rows, engine._mined(q, hub_rows, VOCAB, config)


def _independent_evidence(rec, hub_rows, config):
    """Evidence of one record from first principles (rows, memberships, train-run ids)."""
    mining = config["mining"]
    delays = hub_rows["delay_min"].astype("float64").to_numpy()
    sel = ~np.isnan(delays)
    for part in (rec.restriction or "").split("&"):
        if part:
            family, _, value = part.partition("=")
            column = "operator_abbr" if family == "operator" else family
            if family == "weekday_group":
                from urban_computing.assistant.crisp import _WEEKDAY_GROUPS

                sel &= hub_rows["weekday"].isin(_WEEKDAY_GROUPS[value]).to_numpy()
            else:
                sel &= (hub_rows[column] == value).to_numpy()
    word = rec.summarizer.split(":")[1]
    mu = VOCAB.summarizers["arrival_delay_minutes"][word](delays[sel])
    ids = hub_rows.loc[sel, list(mining["evidence_cluster"])].astype(str).agg("|".join, axis=1)
    return evidence_interval(mu, ids.to_numpy(), VOCAB.quantifiers["core"][rec.quantifier],
                             mining["evidence_ci_level"], mining["evidence_interval"])  # fmt: skip


@pytest.mark.parametrize("cluster", [["operating_day", "journey_id"], ["operating_day"]])
def test_evidence_keeps_only_passing_summaries_ranked_by_v_low(cluster):
    config = _config(evidence_cluster=cluster)
    arrivals, connections = tables()
    seen_failing = False
    for q in questions():
        ans = answer(q, connections, arrivals, VOCAB, config)
        assert ans.explanation_rule == "evidence"
        extras = _extras(ans)
        hub_rows, recs = _candidates(q, arrivals, config)
        passing = []
        for rec in recs:
            if math.isnan(rec.truth) or rec.truth < BETA:
                continue
            ev = _independent_evidence(rec, hub_rows, config)
            ok = ev["n_clusters"] >= 2 and ev["v_low"] >= BETA
            seen_failing |= not ok
            if ok:
                passing.append((-ev["v_low"], -rec.n, rec.sentence, ev))
        passing.sort(key=lambda t: t[:3])
        assert [e.sentence for e in extras] == [t[2] for t in passing[: engine.MAX_SUMMARIES]]
        for e, (_, _, _, ev) in zip(extras, passing, strict=False):
            assert e.evidence.v_low == pytest.approx(ev["v_low"], abs=1e-12)
            assert (e.evidence.lo, e.evidence.hi) == pytest.approx((ev["lo"], ev["hi"]), abs=1e-12)
            assert e.evidence.n_clusters == ev["n_clusters"] and e.truth >= BETA
            assert e.evidence.interval == "cr1_t" and e.evidence.level == 0.95
        v = [e.evidence.v_low for e in extras]
        assert v == sorted(v, reverse=True)
        assert ans.explanations[0].restriction == OWN_CONNECTIONS  # own sentence first
    if cluster == ["operating_day"]:
        assert seen_failing  # two days -> G = 2: wide t interval, valid summaries dropped


def test_first_sentence_and_decision_do_not_depend_on_the_rule():
    arrivals, connections = tables()
    for q in questions():
        a = answer(q, connections, arrivals, VOCAB, CONFIG)
        b = answer(q, connections, arrivals, VOCAB, _config())
        assert (a.decision, a.p_miss, a.explanations[0]) == (b.decision, b.p_miss,
                                                            b.explanations[0])  # fmt: skip


# ---------------------------------------------------------------------------- verify (I4)


def test_verify_passes_for_evidence_answers_and_catches_tampering():
    config = _config()
    arrivals, connections = tables()
    ans = answer(questions()[0], connections, arrivals, VOCAB, config)
    extras = _extras(ans)
    assert extras and verify_answer(ans, connections, arrivals, VOCAB, config)
    # verification follows the answer's rule, also under a qc config (I4 is pinned to qc)
    assert verify_answer(ans, connections, arrivals, VOCAB, CONFIG)
    index = ans.explanations.index(extras[0])
    for field, value in (("lo", extras[0].evidence.lo + 1e-6),
                         ("hi", extras[0].evidence.hi - 1e-6),
                         ("v_low", extras[0].evidence.v_low + 1e-6),
                         ("n_clusters", extras[0].evidence.n_clusters + 1)):  # fmt: skip
        bad = ans.model_copy(deep=True)
        setattr(bad.explanations[index].evidence, field, value)
        assert not verify_answer(bad, connections, arrivals, VOCAB, config), field
    swapped = ans.model_copy(deep=True)
    swapped.explanations[1:] = list(reversed(swapped.explanations[1:]))
    assert len(extras) < 2 or not verify_answer(swapped, connections, arrivals, VOCAB, config)
    qc_with_evidence = ans.model_copy(update={"explanation_rule": "qc"})
    assert not verify_answer(qc_with_evidence, connections, arrivals, VOCAB, config)


# ---------------------------------------------------------------------------- view model


def test_view_model_shows_the_evidence_range_and_the_note():
    arrivals, connections = tables()
    q = questions()[0]
    vm = answer_view_model(answer(q, connections, arrivals, VOCAB, _config()))
    assert vm["evidence_note"] == EVIDENCE_NOTE
    assert vm["explanations"][0]["evidence_text"] is None  # own sentence
    assert vm["explanations"][0]["evidence_caption"] is None
    texts = [e["evidence_text"] for e in vm["explanations"][1:]]
    assert texts and all(t.startswith("holds over 95 % range ") and t.endswith(" %") for t in texts)
    for e in vm["explanations"][1:]:
        # caption without coverage; coverage stays in the data
        assert e["evidence_caption"] == f"based on {e['n']} observations, {e['evidence_text']}"
        assert "coverage" not in e["evidence_caption"] and e["coverage"] is not None
    qc = answer_view_model(answer(q, connections, arrivals, VOCAB, CONFIG))
    assert qc["evidence_note"] is None
    assert all(e["evidence_text"] is None and e["evidence_caption"] is None
               for e in qc["explanations"])  # fmt: skip
    assert any(e["coverage"] is not None for e in qc["explanations"][1:])


def test_evidence_text_format():
    from urban_computing.assistant.contract import Evidence

    ev = Evidence(interval="cr1_t", level=0.95, lo=0.031, hi=0.0904, v_low=0.9, n_clusters=40)
    assert evidence_text(ev) == "holds over 95 % range 3–9 %"
    assert evidence_text(None) is None
