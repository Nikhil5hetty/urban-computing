# How the study took its final shape

This project was built as design-science work: we built the assistant, evaluated it on real
data, learned where a measure did not answer the question, and refined it. This page says
what the final study is and how it got there, so that a reader of the paper or the code
does not need the history. The full history (earlier hypotheses, code, tickets and run
logs) is kept in the git tag `archive/before-cleanup`; `docs/decisions.md` is the dated
decision log.

## The final study

- **Main RQ.** Can fuzzy linguistic summaries be the explainable core of a citizen-facing
  assistant that answers questions about the reliability of Swiss public-transport trips?
- **SRQ1, "Is the answer about my trip?"**
  - **H1.1 masking** (`H11`, `evaluation/srq1.py`): a valid network-wide sentence and a valid
    sentence about one operator, canton or line use a different quantifier for the same
    delay word, in both halves of the period.
  - **H1.2 evidence check** (`H12`, `evaluation/srq1_evidence.py`): a valid sentence about a
    passenger's own line holds if it stays valid over the 95 % confidence interval of its
    fuzzy proportion (clusters = train runs).
- **SRQ2, "At risk for whom?"**
  - **H2.1 crisp vs fuzzy change rule** (`H21`, `evaluation/srq2.py`): the official rule
    "missed if the change time is below the official minimum" and the same rule with a soft
    edge of 1 min give a different decision word for a share of change patterns.
  - **H2.2 tight changes** (`H22`): the two differ more often when the planned spare above
    the official minimum is small.
- **Invariants I1–I6** guard correctness; I4 replays every SRQ2 change pattern through the
  app's own answer code and checks it states the study's numbers.
- **Study period:** 13 weeks, 12 Sep – 11 Dec 2026, three hubs (Zürich HB, Bern, Olten).

## Design cycles

| Cycle | What we did | What we learned | What changed |
|---|---|---|---|
| 1. First plan (Nov 2026) | Three sub-questions, including an LLM audit (SRQ3); Hudec coverage against the whole network as the SRQ1 test; a fixed 2-minute transfer time for SRQ2; October 2026 only. | Network coverage fails for every single line whatever its data, so it cannot test "is it about my trip". A fixed 2 minutes contradicts the official minimum transfer times (5–7 min at the three hubs). | SRQ1 judged on the passenger's own line with an evidence interval (H1.2); masking kept as H1.1. SRQ2 moved to the official minimum transfer times. |
| 2. Evidence interval | The first interval (hull of CR1 and Wilson with clusters as trials) decided every outcome through the Wilson bound; with days as clusters no "few" sentence could pass whatever the data. | An interval that cannot pass for a whole quantifier does not measure evidence. | CR1 with Student t; the Wilson hull is still computed and reported as a more cautious check. |
| 3. Change rule (Dec 2026) | The crisp view judged the feeder's arrival (3 min late or more), the fuzzy view judged the change against an assumed passenger margin. | A flip mixed "a different question" with "crisp vs fuzzy"; both views must judge the same observed change to be comparable. | H2.1 / H2.2 compare the crisp official rule with the same rule plus a 1-min soft edge, per change pattern; the app uses the same rule. |
| 4. Scope (Dec 2026) | Thirteen weeks instead of October; the talk presented SRQ1 and SRQ2. | The LLM audit was a separate question and did not fit the report. | SRQ3 and the LLM code were dropped; two RQs and four hypotheses remain. |

## What this means for a reader

- The hypotheses in `eval/hypotheses.yaml` were sharpened in the design cycles above, not all
  before the first run, so they are reported as exploratory findings (estimate, interval, n)
  without supported / not supported thresholds (D-048). The paper says so (Method,
  "Hypotheses").
- The October results of cycle 1 are not part of the study; they are in the archive tag.
- Every number in the paper comes from one run of `make reproduce` (docs/REPRODUCE.md).
