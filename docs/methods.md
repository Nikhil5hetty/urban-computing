# Methods (filled by UC-020 … UC-023, UC-031, UC-042)

Every formula here cites its source (paper, equation or page). Agents: replace each
`TODO` with the final formula, parameters and a citation; do not invent formulas.

## 1. Vocabulary (UC-020)

Source of truth: `config/vocabulary.yaml`, loaded by
`urban_computing.fuzzy.vocabulary.load_vocabulary` (no code change needed when it changes).
Every word is a trapezoid [a, b, c, d]:

μ(x) = 0 for x ≤ a or x ≥ d; (x − a)/(b − a) for a < x < b; 1 for b ≤ x ≤ c;
(d − x)/(d − c) for c < x < d.

`null` in a/b (or c/d) is an open shoulder at −∞ (+∞). Triangles (b = c) and vertical edges
(a = b, c = d: crisp steps) are allowed; NaN input gives NaN. Loading rejects unordered
or half-open breakpoints and quantifier breakpoints outside [0, 1] (`ValueError`).

**Arrival delay** (actual − planned arrival, minutes). The four words form a Ruspini
partition: memberships sum to exactly 1 for every delay (checked on [−5, 30] min,
`tests/test_vocabulary.py`).

| Word | [a, b, c, d] | Justification |
|---|---|---|
| on_time | [−∞, −∞, 1, 3] | Reaches 0 at 3 min, the SBB punctuality boundary (< 3 min late = punctual, D-007), so fuzzy "on time" and the crisp rule agree that ≥ 3 min is not on time. Full membership up to 1 min is our design choice (μ = 0.5 at 2 min). |
| slightly_late | [1, 3, 3, 5] | Triangle peaking at the 3-min boundary; breakpoints chosen so the words form a partition with on_time and late. Design choice. |
| late | [3, 5, 8, 10] | Fully late from 5 to 8 min. Design choice, no external source. |
| very_late | [8, 10, +∞, +∞] | Fully very late from 10 min. Design choice, no external source. |

**Connection slack** ((actual departure of B − actual arrival of A) − minimum transfer time,
minutes; < 0 means the transfer was not possible). Also a Ruspini partition (sum = 1 on
[−5, 30] min).

| Word | [a, b, c, d] | Justification |
|---|---|---|
| missed | [−∞, −∞, −0.5, 0] | Fully missed at ≤ −0.5 min, not missed at slack ≥ 0. The 0.5-min ramp keeps slack values just below 0 partly "tight". Design choice. |
| tight | [−0.5, 0, 1, 2] | Fully tight for 0–1 min of slack. Design choice. |
| comfortable | [1, 2, +∞, +∞] | Fully comfortable from 2 min of slack. Design choice. |

**Connection slack with grace** (`connection_slack_grace_minutes`, post hoc, D-038, UC-095;
§5.6). The same slack, judged with one minute of grace. Used only by the app's Exact trip
and the slack-grace sensitivity analysis; every study result keeps the words above. Not in
config/lexicon.yaml, so LLM claims (SRQ3) cannot use it. Ruspini partition.

| Word | [a, b, c, d] | Justification |
|---|---|---|
| missed | [−∞, −∞, −3, −1] | Not missed up to 1 min short of the minimum, fully missed from 3 min short. Chosen by Nikhil (11 Dec 2026) after the data had been seen; design choice, shown with a sweep over the start (§5.6). |
| tight | [−3, −1, 1, 2] | Fully tight from 1 min short to 1 min of slack. Design choice (partition). |
| comfortable | [1, 2, +∞, +∞] | As above. |

**Quantifiers** (proportions in [0, 1]). The core words few / about half / most (and
β = 0.6 in `config/study.yaml`) follow Pincay et al. 2021 (D-008); the breakpoints are ours
because that paper shows the curves only graphically (D-008).

UC-002 read pincay2021 Figure 2 (p. 172, top panel "Quantifier Q") from the rendered PDF.
The paper gives no numbers, so the readings below are approximate (± 0.01). Its three
quantifiers form a uniform family with the grid 0.2 / 0.4 / 0.6 / 0.8 and crossovers at
0.3 and 0.7:

| Word | pincay2021 Fig. 2 (read off) | ours (`config/vocabulary.yaml`) |
|---|---|---|
| few | [−∞, −∞, 0.2, 0.4] | [−∞, −∞, 0.1, 0.35] |
| about_half | [0.2, 0.4, 0.6, 0.8] | [0.3, 0.45, 0.55, 0.7] |
| most ("most of") | [0.6, 0.8, +∞, +∞] | [0.5, 0.85, +∞, +∞] |

So our breakpoints do **not** match the baseline paper. Ours are narrower and sit closer to
½.
- **Decision D-028 (accepted):** the study keeps our breakpoints.
- The methodological baseline UC-024 uses the Fig. 2 curves above.
- The paper reports the difference.

For comparison, Hudec's "most of" is [0.5, 0.8, +∞, +∞]: hudec2018 Eq. (4), p. 985, and
hudec2022 Eq. (4), p. 325.

| Set | Word | [a, b, c, d] |
|---|---|---|
| core | few | [−∞, −∞, 0.1, 0.35] |
| core | about_half | [0.3, 0.45, 0.55, 0.7] |
| core | most | [0.5, 0.85, +∞, +∞] (monotone non-decreasing) |
| extended (ablation, UC-054) | almost_none | [−∞, −∞, 0.02, 0.1] |
| extended (ablation, UC-054) | almost_all | [0.85, 0.95, +∞, +∞] |

The quantifiers are deliberately *not* a Ruspini partition. Each summary's truth is computed
for one quantifier at a time (§2), so overlaps and gaps only mean that some proportions fit
two words partly, or no word fully. For the core set, the summed membership ranges from
0.20 (p = 0.30) to 1.14 (p = 0.55).

**Perception-aware lateness (SRQ2).** For a passenger with transfer margin m minutes, a delay
x is "late for my transfer" with

μ_m(x) = 0 for x ≤ m − s; (x − (m − s))/s for m − s < x < m; 1 for x ≥ m,

i.e. the trapezoid [m − s, m, +∞, +∞]. It is monotone in x, and s = 0 gives the crisp rule
x ≥ m. Spread s = 2 min (`perception.late_for_my_transfer.spread_minutes`) is a design
choice: a delay 2 min short of the margin is not yet felt as a risk.
(`Vocabulary.late_for_my_transfer(margin_min, spread_min=None)`).

## 2. Truth of linguistic summaries (UC-021)

Implementation: `urban_computing.fuzzy.truth` (NumPy, vectorised). Rows x_1 … x_n, summarizer
S, optional restriction R (both membership functions from §1), relative quantifier Q.

**Fuzzy proportion** (sigma-count; `fuzzy_proportion`):

- without restriction: p = (1/n) Σ_i μ_S(x_i)
- with restriction: p = Σ_i t(μ_R(x_i), μ_S(x_i)) / Σ_i μ_R(x_i), with t-norm
  t(a, b) = a·b (`product`, default, `config/study.yaml` `mining.tnorm`) or min(a, b)
  (`min`, ablation).

**Truth (validity)**:

- Protoform 1 "Q x are S": v = μ_Q(p), with p as above without R (`truth_simple`), i.e.
  v = μ_Q((1/n) Σ_i μ_S(x_i)).
  - Source: pincay2021, Eq. (2), §2.1, p. 170, which attributes it to Kacprzyk & Zadrożny
    (2009, IJSSCI 1(1)).
  - The same formula appears in hudec2018, Eqs. (5)–(6), p. 986, and in hudec2022,
    Eq. (5), p. 325; both cite Yager (1982).
  - The primary sources Kacprzyk & Zadrożny 2009 and Yager 1982 were not read
    (paywalled; literature.md).
- Protoform 2 "Q R x are S": v = μ_Q(p), with p as above with R (`truth_restricted`), i.e.
  v = μ_Q(Σ_i t(μ_R(x_i), μ_S(x_i)) / Σ_i μ_R(x_i)).
  - Source: hudec2018, Eqs. (7)–(8), §2.3, p. 986, and hudec2022, Eq. (6), p. 325; both
    cite Yager (1982) and Rasmussen & Yager (1997).
  - **The conjunction is applied per record, inside the sum.**
    - hudec2018 Eq. (7) typesets Σ_i (μ_S(x_i) ∧ μ_R(x_i)) / Σ_i μ_R(x_i); checked on the
      rendered page.
    - hudec2022 Eq. (6), by the same first author, typesets Σ μ_P(x_i) ∧ Σ μ_R(x_i) in the
      numerator. We treat that as a typesetting slip: read literally, it ignores which
      records satisfy R.
  - **t-norm.**
    - hudec2018 says the "and operator" is a t-norm (Appendix A); hudec2022 says any t-norm
      can be used and suggests the minimum.
    - Our default `product` and our ablation `min` are both allowed by the sources.
  - **0/0.** Both papers set 0/0 = 0 when no record meets R. We return NaN instead (edge
    cases below), so that "not computable" stays distinguishable from "false".
  - pincay2021 has no restricted protoform in use: it states that restrictions "did not add
    value" (§3.2, p. 172).

**Edge cases (our conventions, not from the sources).**

- Rows with a missing membership (NaN, e.g. the delay of a cancelled train; §1 maps NaN to
  NaN) are dropped row-wise before aggregating, so n counts complete rows only.
- p, and therefore v, is NaN when no complete rows remain or Σ μ_R = 0 (empty
  restriction). NaN is the "not computable" flag; callers test it with `np.isnan`.
- Memberships outside [0, 1] raise `ValueError`.

**Verification.** Invariant I1: analytical cases (all 0, all 1, 80 % fully late, all 0.5,
crisp R) agree to < 1e-9. Invariant I2: memberships agree with Simpful 2.12
`Trapezoidal_MF` to < 1e-6 on 10 000 grid points per word, and truth computed from Simpful
memberships agrees to < 1e-9 (`tests/test_truth_engine.py`). One evaluation over 10⁷ rows
takes about 0.02 s on a laptop.

## 3. Quality measures (UC-022)

Sources, both read in full from the publishers' PDFs (UC-002):
- hudec2018: Hudec, Bednárová & Holzinger, J. Official Statistics 34(4), 2018.
- hudec2022: Hudec, Malovcová, Trumic & Rakovská, Informatica 33(2), 2022.

Page numbers are journal pages. We checked the worked examples below numerically (UC-002
PR). hudec2017, the chapter that introduced the validity-coverage merge, is paywalled. We
cite it only through hudec2018, which states the rule as an equation.

**Implementation (UC-022).** `urban_computing.fuzzy.quality`: `included_ratio` (i_C),
`coverage_from_ratio` (f), `coverage(mu_R, mu_S, params)` (reads `mining.coverage_r1/r2`),
`quality_qc(truth, cov)` (product only), `ordinal_sum` and
`regional_quality(per_region_truth, region_sizes) -> dict` (D-027). Missing memberships (NaN)
are dropped row-wise as in §2, so n counts complete records. Coverage applies only to
summaries with a restriction: a basic summary "Q x are S" covers the whole data set, so
`coverage(None, …)` = 1 and Qc = v (hudec2018 p. 987, after Eq. (9)). `ordinal_sum`
implements the general ordinal sum for a split point a ∈ (0, 1) (A1 = xy/a,
A2 = a + (1 − a)·S(u, v)), which reduces to Eqs. (14)–(16) for the paper's a = 0.5. Every
test vector below is reproduced in `tests/test_quality.py`.

### 3.1 Coverage (summaries with restriction)

Why: a restricted summary can have high validity but rest on a handful of records (outliers).
hudec2022, §3.2, pp. 332–333.

- **Ratio of included records** (hudec2022 Eq. (18), p. 332 = hudec2018 Eq. (A.3), p. 1002):
  i_C = (1/n) Σ_{i=1}^{n} m_i, where m_i = 1 if μ_S(x_i) > 0 and μ_R(x_i) > 0, else 0.
  - n is the number of all records (not only those in R).
  - The paper writes the summarizer as P.
  - m_i is a crisp support count: any membership above 0 counts.
- **Degree of sufficient coverage** (hudec2022 Eq. (19), p. 332, identical to hudec2018
  Eq. (A.4), p. 1002; both attribute it to Wu, Mendel & Joo 2010, wu2010):

  C = f(i_C) =
  - 0 if i_C ≤ r1;
  - 2 (i_C − r1)² / (r2 − r1)² if r1 < i_C < (r1 + r2)/2;
  - 1 − 2 (r2 − i_C)² / (r2 − r1)² if (r1 + r2)/2 ≤ i_C < r2;
  - 1 if i_C ≥ r2.
- **Parameters r1, r2.**
  - hudec2018 (p. 1002) gives **r1 = 0.02 and r2 = 0.15** as "the suggested values".
  - hudec2022 (p. 332) adds that suitable values depend on the length of the summary (the
    number of attributes in R and S). It uses the same values in its worked example (2000
    records; 15 % of the data in the R and S parts counts as fully sufficient coverage).
  - Config: `mining.coverage_r1: 0.02`, `mining.coverage_r2: 0.15` (D-027); UC-054 checks r2 ∈ {0.10, 0.15, 0.20}.
- **Worked example** (p. 332, Table 2; UC-022 test vectors). n = 2000, r1 = 0.02, r2 = 0.15:

  | Summary | records with m_i = 1 | i_C | C |
  |---|---|---|---|
  | S1 | 175 | 0.0875 | 0.5377 |
  | S2 | 320 | 0.16 | 1 |
  | S3 | 13 | 0.0065 | 0 |

  The paper says S3 should be excluded even when its validity equals 1.

### 3.2 Quality Qc = validity combined with coverage

- **Rule** (hudec2018 Eq. (9), §2.3, p. 987, attributed there to hudec2017):

  Qc = t(v, C) if C ≥ 0.5; Qc = 0 otherwise.

  - v is the validity of the restricted summary (hudec2018 Eq. (8)) and C the degree of
    sufficient coverage (§3.1).
  - t is a **nonidempotent** t-norm, "for example, a product t-norm".
  - hudec2022 (p. 333) repeats the aggregation by a t-norm, citing hudec2017, without the
    threshold.
- **Config already matches the source.** `mining.coverage_threshold: 0.5` (UC-022
  `c_min = 0.5`) and `mining.tnorm: product` match hudec2018 Eq. (9); no config change is
  needed.
- **Caveat for the min ablation.** min is idempotent, so the `min` ablation of
  `mining.tnorm` is **not** a valid choice for Qc under hudec2018. UC-022 should compute Qc
  with the product t-norm even when the truth ablation uses min (D-027;
  `mining.qc_tnorm: product`).
- **Properties for tests.** With the product, Qc ≤ v; Qc = 0 whenever C < 0.5, in
  particular when i_C ≤ r1 (C = 0).
- **Worked examples in hudec2018** (§3.5, p. 997):
  - a summary with v = 0.814 has Qc = 0.8082. With the product this implies C ≈ 0.993; C
    itself is not printed, so this is not an exact test vector.
  - a summary with v = 1 but C = 0 has Qc = 0: "not representative".
- **Mining with Qc.** hudec2018 Eq. (12), §3.1, p. 991, proposes replacing the validity threshold
  of the mining task with Qc(Q, S, R) ≥ u_k, with u_k in (0, 1] (relevant for UC-023 /
  H1c).
- **Discrepancy.** The JOS paper hudec2018 is cited by pincay2021 as "Hudec et al. 2020a,
  JOS 36(4)". The DOI 10.2478/jos-2018-0048 resolves to JOS **34(4), 2018**, pp. 981–1010.
  We cite the DOI version.

### 3.3 Regional quality (summaries per region on a map)

hudec2022, §3.1 (Eqs. (7)–(16), pp. 327–331). The same summary is evaluated in every
region (district) i. The measure relates the region's truth v_i to the region's size.

- **Region proportion** (Eq. (8), p. 327): p_i = N_i / max{N_1, …, N_k}.
  - N_i is the number of records (in the paper: patients) in region i.
  - The maximum is taken over all regions.
- **Rejected simple weighting** (Eq. (7), p. 327): v̄_i = p_i · v_i. The paper shows that it
  suppresses small regions too much and does not adopt it.
- **Adopted measure: ordinal sum** (Eqs. (12)–(15) on p. 330, Eq. (16) on p. 331), with x = v_i, y = p_i,
  split point a = 0.5, and A(x, y) = A1(a ∧ x, a ∧ y) + A2(a ∨ x, a ∨ y) − a (Eq. (13)):
  - A1(x, y) = 2xy on [0, 0.5]², a rescaled product, which behaves conjunctively (Eq. (14));
  - A2(x, y) = −1 + 2x + 2y − 2xy on [0.5, 1]², a rescaled probabilistic sum, which behaves
    disjunctively (Eq. (15));
  - in the mixed regions, the formula reduces to the arithmetic mean form
    AM(x, y) = x + y − 1/2 (Eq. (16)).
- **Rule for v_i = 0.** If v_i = 0, the result is 0 regardless of p_i.
  - It is stated for the uninorm on p. 329 and again for the ordinal sum on p. 331: quality
    measures are only activated when the truth value is greater than 0.
  - Eq. (16) alone would give 0.084 for D3 below, so the rule must be applied explicitly.
- **Restricted summaries.** The maps in the paper (Figs. 9, 11) show the restricted summary
  per district. This implies Eq. (6) per region; the text does not state it explicitly.
- **Worked example** (Table 1 on p. 327 gives cardinalities and truth values; the results
  are on p. 331; three districts with N = 21, 770, 450):

  | District | v_i | p_i | A(v_i, p_i) printed | A recomputed (UC-002) |
  |---|---|---|---|---|
  | D1 | 0.7143 | 0.0273 | 0.2413 | 0.2416 (rounded inputs) |
  | D2 | 0.7013 | 1 | 1 | 1 |
  | D3 | 0 | 0.5844 | 0 | 0 (v_i = 0 rule) |

  The paper also gives A(1, 0.001) = 0.501 (p. 331).
  - Caveat: D2's printed v = 0.7013 equals its proportion 540/770, not μ_most of it; Eq. (4)
    gives about 0.671.
  - D1's v = 0.7143 happens to coincide with its proportion 15/21.
  - Use the (v, p) pairs as given; do not use them to test μ_most.
- **Uninorm alternative.** The paper also discusses a uninorm U_1 (Eq. (9), p. 328;
  Eq. (10), p. 329). It gives 0.0649 for D1 and is unstable near (0, 1), so it was not
  adopted; listed here only for completeness.
- **Interface note.** The measure yields one value per region. D-027 (accepted) changes the
  stub to `regional_quality(per_region_truth, region_sizes) -> dict[str, float]`. UC-022
  makes that change together with `tests/test_interfaces.py`.

## 4. Summary miner (UC-023)

Implementation: `urban_computing.fuzzy.miner` (pure NumPy), `evaluation/segments.py`,
`scripts/mine_summaries.py` (`make mine` → `data/processed/summaries.parquet` and
`summaries_report.json`).

- **Enumeration.** Per segment and for every summarizer word S of the attribute
  (`arrival_delay_minutes` = `delay_min`) and every quantifier Q of the chosen set (core by
  default), the miner produces:
  - the simple summary "Q x are S": truth §2, coverage C = 1 and Qc = v (§3.2,
    hudec2018 p. 987);
  - one restricted summary "Q R x are S" per restriction R: truth §2 with `mining.tnorm`,
    coverage §3.1 over all records of the segment, and Qc §3.2, always with
    `mining.qc_tnorm` (product, D-027).

  All records are returned, valid or not; a summary is valid if truth ≥ β
  (`mining.beta` = 0.6).
- **Restrictions.**
  - Crisp masks, one per value of `operator` (operator_abbr), `product`, `line`, `canton`
    and `time_band`. These are partitions: each arrival has at most one value, and a blank
    canton has none.
  - Plus the overlapping weekday groups weekday (Mon–Fri), monday, friday and weekend,
    derived from `weekday`.
  - For crisp masks the product and min t-norms give the same truth.
- **Segments.** The whole network, and the network per study half (`half` = first /
  second) for the stability check (H1b).
- **Missing values.** Rows with NaN delay (cancelled or unmeasured arrivals) are dropped
  row-wise (§2).
  - `n` = complete rows in the segment (in R: rows with μ_R > 0).
  - `n_dropped` = the dropped rows there.
  - The report lists the dropped rows per segment.
- **Small segments.** Records with n < 30 are kept and flagged `small_n`. A restriction with
  no complete row has NaN truth and no coverage or quality.
- **Qc report.** For each quantifier, the report counts the valid summaries (truth ≥ β) and
  how many of them Qc drops (C < 0.5). Restricted `few` summaries can get low coverage by
  design: few records lie in R ∩ S.
- **Sentences.** Template-based and deterministic: "<Q> of the <operator> <product> <line>
  <arrivals> <at hub> <in canton …> <time band> <weekday group> are <S>." Example:
  "About half of the IC arrivals in the morning peak are slightly late."
- **Fast path.** For partition families, `mine_categorical` computes every value's sums
  with `np.bincount` in O(rows), giving the same records as `mine` with dense masks
  (tested). On 4 million synthetic rows (600 lines, 60 operators, 26 cantons, three
  segments, 25 308 records) the whole run takes about 20 s on a laptop.

## 4.1 Citizen-relative quality (H1.1, D-032)

Post-hoc revision of SRQ1 (UC-075). H1a–H1c above and their definitions are unchanged.
Implementation: `urban_computing.evaluation.srq1_h11` (experiment `H11`, tables
`srq1_h11_summaries`, `srq1_h11_interval_diagnostic`, `srq1_h11_runtime`) and
`urban_computing.fuzzy.evidence`. Rule as revised on 9 Dec 2026, before any real-data run
(D-032 revision R1): a valid summary **holds if it stays valid over the confidence interval
of its fuzzy proportion**; Hudec coverage within the line is reported, not required. The
interval itself was revised on 9 Dec 2026 **after** the Batch E real-data run (D-032
revision R2, post hoc, UC-077): CR1 with Student t replaces the hull of CR1 and Wilson;
both results are reported.

**Why H1a cannot fail (the structural bound).** H1a mines over the whole network, so for a
restricted summary i_C ≤ |R| / n_network (§3.1: only records in R can be counted). The
coverage function f (hudec2018 Eq. (A.4), p. 1002) equals 0.5 exactly at the midpoint
i_C = (r1 + r2)/2 = (0.02 + 0.15)/2 = 0.085. So every restriction holding less than 8.5 %
of all network arrivals has C < 0.5, whatever its data; every single line is far below
that. Hudec's coverage asks whether a summary is relevant to the whole data set; SRQ1 asks
whether it is about the passenger's own trip.

**Population.** Attribute `arrival_delay_minutes` (`delay_min`), `core` quantifiers,
β = `mining.beta`. Measured arrivals of each study half separately (the whole-period
segment is not used). Rows with NaN delay are dropped row-wise (§2).

**Segments.** One segment per line and half. The line key is (`operator_abbr`, `product`,
`line`), because a bare label such as "S1" is reused by different networks; the number of
such labels is reported (`n_line_labels_multi_operator`). Rows with a blank key component
are left out and counted (`n_rows_without_line_key`). Secondary analyses use `operator` and
`canton` as the segment family (`details.secondary`).

**Summaries per segment.**
- Simple: "Q of the <line> arrivals are S".
- Restricted: R ∈ the 6 time bands and the 4 weekday groups (crisp masks,
  `evaluation/segments.py`), no combinations.
- Truth: §2, v = μ_Q(p) with p the fuzzy proportion over the segment's complete rows (in R).
  A summary is valid if v ≥ β.

**Evidence (the gate).** `fuzzy.evidence.evidence_interval(mu_S, clusters, Q, level, method)`.
The rows of a summary are the complete rows of segment ∩ R (all segment rows for a simple
summary), with μ_i = μ_S(x_i), p̂ = (1/n) Σ μ_i (equal to the fuzzy proportion for crisp R).
Rows are clustered by train run (`mining.evidence_cluster`, default `operating_day`,
`journey_id`): one run arrives at many stops of its line, and these rows are not
independent. G = number of clusters, S_g = Σ_{i∈g} μ_i over the n_g rows of cluster g.

- CR1 cluster-robust standard error (the standard sandwich estimator with the G/(G − 1)
  small-sample correction): SE = sqrt( G/(G − 1) · Σ_g (S_g − n_g p̂)² ) / n.
- **Rule (`mining.evidence_interval: cr1_t`, D-032 R2):** p̂ ± t_{G−1, 1−α/2} · SE, with
  the Student t quantile for G − 1 degrees of freedom and α = 1 − level, clipped to [0, 1].
  CR1 needs G ≥ 2.
- **Zero-variation guard (our convention, D-032 R2).** If SE = 0, every cluster has the same
  mean (in practice p̂ = 0 or p̂ = 1) and the CR1 interval has zero width. The interval is
  then the Clopper–Pearson exact interval with the **n rows** as trials: for p̂ = 0,
  [0, 1 − (α/2)^(1/n)]; for p̂ = 1, [(α/2)^(1/n), 1] (in general the beta quantiles
  B⁻¹(α/2; x, n − x + 1) and B⁻¹(1 − α/2; x + 1, n − x) with x = Σ μ_i). A tiny sample
  without variation cannot pass (n = 5: upper bound 0.52, "few" fails), a large one can
  (n = 1000: 0.0037), and no whole cluster is treated as a single trial. The guard is
  counted in the interval diagnostic.
- v_low = min(μ_Q(lo), μ_Q(hi)). Every trapezoid is quasi-concave (its upper level sets are
  intervals), so its minimum over an interval lies at an endpoint and v_low is exact
  (tested against a dense grid, `tests/test_evidence.py`).
- Evidence passes if G ≥ 2 and v_low ≥ β. Level: `mining.evidence_ci_level` = 0.95.

CR1, Student t with G − 1 degrees of freedom and Clopper–Pearson are standard methods; the
guard, the use of train runs as clusters, and the choice of t are our choices. Clustering
by operating day instead is the conservative check for same-day correlation (disruption
days) and is run as an ablation.

**Why Wilson with G trials was replaced (D-032 R2, post hoc).** The rule registered in
UC-075 (Batch E) used the hull of the CR1 interval with z and the Wilson score interval
with G trials, (p̂ + z²/(2G) ± z·sqrt(p̂(1 − p̂)/G + z²/(4G²))) / (1 + z²/G). Wilson
treats each cluster as one coin toss: it ignores how much the clusters actually differ
and that a cluster's share is a mean of many fractional memberships. In the Batch E
diagnosis on real data the hull gave exactly the same holding counts as Wilson alone,
both for train-run and for day clusters, so the Wilson bound decided every outcome. With
day clusters (G ≤ 14 per half) the Wilson upper bound is at least z²/(G + z²) ≥ 0.215
even at p̂ = 0, above the 0.20 that "few" allows at β = 0.6, so no "few" summary could
pass whatever the data (share 0.013). CR1 uses the observed between-cluster variation,
which is what the evidence check is meant to measure. The registered result is still
computed in the same run and reported next to the new one (`details.registered_wilson_hull`
with point, bootstrap CI and verdict; ablation row `evidence_interval` = `wilson_hull`).

**Interval diagnostic (descriptive, no verdict).** Table `srq1_h11_interval_diagnostic`:
for clusters ∈ {train runs, days} and intervals (a) `wilson_hull`, (b) `cr1_z` (CR1 with
z, same guard), (c) `cr1_t` (the rule) and (d) `wilson` (G trials alone), the share of
valid summaries that hold, overall and by quantifier; the distribution of G (min, median,
max); for (a) the side that binds a failing summary (the end of the hull with the lower
μ_Q set by Wilson, by CR1, by both, or G < 2); for (c) the number of summaries using the
zero-variation guard.

**Holds and metric.** A summary holds if it is valid (v ≥ β) and evidence passes;
`fail_reason` is `evidence` or empty. H1.1 `share_valid_local_that_hold` = (valid summaries
that hold) / (valid summaries) over the line segments, both halves pooled, simple and
restricted together. 95 % percentile cluster bootstrap over line keys (a resampled line
brings both of its halves; B = `evaluation.bootstrap_resamples`, seed `study.seed`).
Decision rule (eval/hypotheses.yaml): supported if point ≥ 0.5 and ci_low ≥ 0.4, not
supported if point < 0.25, otherwise inconclusive. The thresholds are judgement calls:
"a majority", "a lower bound clearly above chance-level reporting", and "at most one in
four".

**Hudec coverage within the line: reported, not a gate.** For every valid summary the
table and `details` report coverage within the segment,
i_C = |{i in segment : μ_R(x_i) > 0 and μ_S(x_i) > 0}| / n_segment (n_segment = complete
rows of the segment), C = f(i_C) with the unchanged r1 = 0.02 and r2 = 0.15 (hudec2018
p. 1002, D-027; C = 1 for simple summaries, p. 987), and `coverage_ok` = C ≥
`mining.coverage_threshold`. Reported: `n_valid_coverage_ok`, `n_hold_coverage_ok`, the
share of holding summaries that are also `coverage_ok`, the same by quantifier, `r_share`
= |R| / n_segment, and `structural` (|R| / n_segment < (r1 + r2)/2: C < 0.5 whatever the
data). Coverage is not a gate for two reasons. First, Hudec's coverage filters summaries
about fringe groups that nobody asked about; here the passenger chooses R by asking the
question. Second, i_C counts only rows in R ∩ supp(S), so a valid restricted "few"
summary (S rare in R) fails it by construction, while the simple "few" summary of the same
line has C = 1. With about 94 % of arrivals on time, "few … late" summaries are most of
the valid ones; on the fixture 19 of 22 valid restricted "few" summaries failed the gate,
and on synthetic data of real size 94 % (69,934 of 74,385) did (D-032 revision). Whether the data support the sentence
is what the evidence check measures directly.

**Vocabulary gap (reported, no verdict).** For each (line segment, half, R, delay word)
with at least one complete row (`n_cells`), the cell is a gap if no core quantifier reaches
β (`n_gap_total`, `n_gap_by_word`): the proportion lies between the quantifiers' plateaus.

**Ablations (H11 only).** `beta` 0.5 / 0.7, `coverage_r2` 0.10 / 0.20 (affects only the
reported coverage), `delay_breakpoints` ±1 min, `evidence_ci_level` 0.90 / 0.99,
`delay_words_3` (slightly_late and late merged into one word `late` [1, 3, 8, 10]; with
on_time and very_late the three words still sum to 1 for every delay),
`evidence_cluster` = [operating_day] (all with `cr1_t`), and `evidence_interval` =
`wilson_hull` (the registered Batch E rule).

**Computation.** Per restriction, the sums per (segment, word) and per (segment, cluster)
are computed with `np.bincount` in O(rows), as in `mine_categorical`; one pass gives the
outcome under every interval. Tests check every value against `truth_restricted`,
`quality.coverage` and `evidence_interval` (each interval) on the segment's own arrays. The runtime is written to `srq1_h11_runtime.csv`, not to
results.json, so results.json stays byte-identical across runs.

## 5. Assistant decision rule (UC-031)

Implementation: `urban_computing.assistant.engine.answer` / `verify_answer` (decision D-029).
The decision word and the explanation come from the same truth computation, so the
explanation is faithful by construction (invariant I4).

1. **Segment.** The question's connections at the hub, from the connections table, whose
   hub stops were matched by stop id (UC-014). The segment is restricted to:
   - the arriving line (else product), and the departing line or product if given;
   - the time band and weekday group.

   **Fallback.** With fewer than 20 matching connections, the engine uses the arriving
   line's arrivals at the hub instead and sets `Provenance.fallback`. Hub stops are matched
   by stop id, as in the crisp baseline; cancelled arrivals are not counted.
2. **Encoder (perception-aware).** The passenger plans a transfer of `margin_min` = m
   minutes. An observed connection tells how delays shift a transfer: actual gap − planned
   gap = departure delay − arrival delay. The passenger's personal slack is

   s = m + (actual gap − planned gap) − min transfer time,

   with the min transfer time `connections.min_transfer_minutes_default` (2 min, D-009).
   - A cancelled departure (`b_cancelled`) gives s = −∞: missed (the D-023 convention).
   - An unknown gap (NaN, e.g. the DST window, D-025) is dropped.
   - μ = μ_missed(s) (§1).
   - In the fallback, μ = late_for_my_transfer(arrival delay; m) (§1, D-010).
3. **Engine.** p_miss = the fuzzy proportion of μ (§2).
4. **Decoder.** The decision words are fuzzy sets over p_miss (`config/vocabulary.yaml`
   `decision_sets`): safe [−∞, −∞, 0.05, 0.10], at_risk [0.05, 0.10, 0.20, 0.30], risky
   [0.20, 0.30, +∞, +∞].
   - decision = argmax membership; ties (equal within 1e-12) go to the more cautious word.
   - The crossovers at 0.075 and 0.25 are therefore at_risk and risky, the same thresholds
     as the crisp baseline below (D-026).
   - Rationale: a passenger misses about 1 in 20 or fewer → safe; 1 in 10 to 1 in 5 → at
     risk; more than 1 in 4 to 1 in 3 → risky. These are design choices (no external source).
   - The words are monotone, so later arrivals never give a safer word (tested).
5. **Explanation.** Every stated sentence has truth ≥ β (`mining.beta`).
   - First, **always** a sentence on the passenger's own connections (or arrivals in the
     fallback):
     - the core quantifier with the highest truth μ_Q(p_miss), if that truth is ≥ β:
       "With 4 minutes to change, few of your connections at Olten are missed." It carries
       n complete rows and coverage 1;
     - otherwise the **measured share**: "With 4 minutes to change, about 30% of your 40
       connections at Olten were missed or nearly missed (12 clearly missed)."
       - The percentage is round(100 · p_miss), the fuzzy share the decision uses, so the
         sentence can never contradict the decision word.
       - "or nearly" names the partial memberships: slack in (−0.5, 0), or in the fallback a
         delay in (margin − spread, margin).
       - The bracket gives the crisp count: slack < 0 (D-023), or in the fallback delay ≥
         margin.
       - Its truth is 1, because it is a statement that `verify_answer` rebuilds exactly
         (PM reviews of #56).
     - Rationale: the core quantifiers leave **gaps** in [0, 1] where no word reaches β = 0.6:
       p_miss ∈ [0.21, 0.38] and [0.62, 0.70] (μ_few(0.25) = 0.40, μ_about_half(0.35) =
       0.33, μ_most(0.65) = 0.43). Without the measured share, many "at risk" and "risky"
       answers would have no sentence about the passenger's connections. I4 reports how
       many answers fall in these gaps (`vocabulary_gap_answers`), a CWW finding for the
       discussion (PM review of #56).
   - Then up to three valid summaries (truth ≥ β, Qc > 0, not small_n) with the highest Qc,
     mined (§4) with **the hub's arrivals as the segment**, so a line's coverage is its share
     at that hub. The restrictions are the question's line, its time band, its weekday group
     and their combination (PM review of #55). This is the `qc` rule
     (`assistant.explanation_rule: qc`, the default); the `evidence` rule below replaces
     this step in the app.
   - The crisp official view (UC-032) is attached as `crisp_decision` and `crisp_sentences`.

**Invariant I4** (`evaluation/invariants.py`). `verify_answer` recomputes p_miss, the decision
word and every explanation's truth from the data, to < 1e-9. It also requires the own sentence,
and rebuilds a measured-share sentence exactly (only allowed in a vocabulary gap).

*I4's question set and rules (D-034, UC-080).* I4 checks the prototype as it is: the app's
settings (official transfer rule on the connections annotated by `transfer.with_official`,
`assistant.explanation_rule: evidence`, shared through `engine.with_app_rules` with the app's
`app_config`) on `eval/questions_official.jsonl` (§5.2) plus the example questions of
`eval/examples.jsonl` (in sample mode the fixture's official cells instead of the real file).
It passes iff every answer verifies and, in real mode, every example question can be answered
(the fixture has no Bern IR35 data, so in sample mode an unanswerable example is only
counted: `n_examples_answered`, `examples_unanswered`). Before D-034 the provider answered
eval/questions.jsonl on the fixed 2-minute rule with Qc sentences, which the app no longer
shows.

### 5.1 Explanation sentences that follow H1.1 (`evidence` rule, UC-078, D-032 R2)

`assistant.explanation_rule` chooses how the extra sentences (after the own-connections
sentence, which is the decision's own sentence and does not change) are selected:

- `qc` (default; D-029): the Qc ranking above.
- `evidence` (the app's answer view sets it, like `transfer_rule: official`): the same
  candidates (the summaries mined with the hub's arrivals as the segment, restrictions =
  the question's line, time band, weekday group and their combination). A candidate is kept
  only if it is valid (truth ≥ β) **and passes the H1.1 evidence check** (§4.1) with the same
  function and settings as H11: `fuzzy.evidence.evidence_interval` over the arrivals in its
  restriction with a measured delay, interval `mining.evidence_interval` (`cr1_t`, with the
  Clopper–Pearson zero-variation guard), level `mining.evidence_ci_level`, clusters
  `mining.evidence_cluster` (train runs); passes iff G ≥ 2 and v_low ≥ β. Kept candidates are
  ranked by v_low (highest first), then larger n, then the sentence; at most three are shown.
  Coverage is not a filter; it stays in the Explanation data, and the app's caption for an
  evidence sentence shows its truth and "based on n observations, holds over 95 % range
  3–9 %" (no coverage), under the note "Sentences are shown only if the data backs them
  (H1.1 evidence check)". Each bound is shown in percent: an exact 0 as "0", other bounds
  below 1 % with one decimal, otherwise as an integer ("0–14 %", "0.7–0.9 %", "3–9 %",
  "0.4–2 %"; `render.percent_range`, UC-083); the paper's example macros use the same
  function. Every such Explanation carries its
  `evidence` (interval, level, lo, hi, v_low, G, zero_variation), and the Answer its
  `explanation_rule`.
- At a hub a train run arrives once per day, so the train-run clustering of this check is
  close to row-level (G ≈ n), unlike H1.1's line segments, where one train run contributes
  many arrivals (one per stop) and G is much smaller than n.

`verify_answer` (I4) verifies an `evidence` answer completely: the extra sentences equal the
recomputed selection in order, and each one's truth, interval bounds and v_low recompute to
< 1e-9, with the same G, guard use and pass status. **Pinned to `qc`**: the pre-registered
parts (`engine.pin_preregistered`, D-034): the Batch C prompt builder
(`runner._prompt_renderer(..., rules="preregistered")`; the Batch C fuzzy_grounded prompts
contained the Qc-selected sentences), SRQ3's H3a-H3c (`srq3.py`), H2a, H2b and their ablation
rows; H21 and H22 pin `qc` as experiments (`srq2_official._official_inputs`). Since D-034
`evidence` is the default: the app, I4, the revised prompts (Batch G) and H31-H33 use it.

### Crisp official-view baseline (UC-032)

The answer an official punctuality statistic gives for the same question
(`urban_computing.assistant.crisp.crisp_answer`, decision D-026). It ignores the passenger's
margin by design: only crispness and the margin differ from the fuzzy decision (UC-031).

- Rows: REAL arrivals of the question's arriving line (else product) at the hub, in its time
  band and weekday group. Cancelled arrivals and arrivals without a measured delay are not
  counted.
- Hub stops are matched by **identifier**, exactly as for connections (UC-014, data.md §6):
  `stop_id` normalised with the shared stop key (9-digit BPUIC → first 7 digits, child SLOID
  → stop SLOID) against `connections.hub_stop_ids[hub]`, the atlas-resolved ids that the
  caller passes to both the crisp and the fuzzy view, so SRQ2 compares the same arrivals.
  Display names (`stop_name`) are used only as an explicit fallback when no id mapping is
  configured, and the answer then says so.
- p_late = share of those arrivals with delay ≥ 3 min (SBB punctuality rule, D-007;
  `crisp_baseline.punctual_threshold_minutes`).
- Decision (`crisp_baseline.decision_thresholds`): safe if p_late < 0.075, at_risk if
  0.075 ≤ p_late < 0.25, risky if p_late ≥ 0.25. These are the crossover points (μ = 0.5)
  of the fuzzy decision words suggested for UC-031 (safe falls 0.05 → 0.10, at_risk rises
  0.05 → 0.10 and falls 0.20 → 0.30, risky rises 0.20 → 0.30); if UC-031 changes those
  words, these thresholds follow.
- Sentences: "Most … are punctual" if the punctual share is more than half, else "At most half
  of … are punctual" (crisp "most" = more than half, D-012), plus "k of n arrivals were 3 or
  more minutes late".

### 5.2 Official transfer times (H2.1, H2.2, D-033)

Post hoc (UC-076). H2a and H2b above keep the fixed 2-minute minimum (D-009); H2.1 and H2.2
answer the same question with the minimum transfer times of the official timetable.

**Source.** HRDF timetable 2026, release 29 Sep 2026 (data.md §7). Column layouts: HaCon,
*HAFAS Rohdatenformat* 5.40.41 (24 Jan 2019), the version the files declare in ECKDATEN; the
SKI realisation guide V 2.0.7 refers to it. `UMSTEIGB` §8.1 p. 209, `UMSTEIGV` §8.2 p. 211,
`UMSTEIGL` §8.3 p. 212–213, `UMSTEIGZ` §8.5 p. 217–218, precedence §8 p. 208, `METABHF`
§6.10, `BITFELD` §5.2, `FPLAN` §7.1. The parsers (`data/transfer_times.py`) check every
separator column the norm defines as blank.

**Required minimum T_pair** of an arriving–departing pair at hub h (`assistant/transfer.py:
required_transfer`), in the norm's order of precedence:

1. trip-pair rule `UMSTEIGZ`, if both journeys are matched to HRDF trips and the rule's days
   contain the departure day (days refer to the departure of the second trip, norm §8.5);
2. line rule at the stop `UMSTEIGL`: line labels split into category and line (`IC5` →
   `IC`, `5`); `*` matches anything; operators are checked when both journeys are matched;
   the rule with the fewest `*` wins, equally specific rules → the larger value; rules for
   one direction or with `#` line ids cannot be matched (no direction or line id in our data);
3. operator rule at the stop `UMSTEIGV`, if both journeys are matched;
4. the stop default `UMSTEIGB` (Zürich HB 7, Bern 6, Olten 5 min; IC–IC and other are equal).

`UMSTEIGZ` 999 is read as "not offered" (undefined in the documents; inferred from §8.5, D-033).

**Journey match.** A hub journey is matched to an HRDF trip iff exactly one trip has the
journey's Swiss Journey ID (FPLAN `*I JY` → INFOTEXT, SKI guide §7.1.3), runs on the operating
day (bit = day offset + 2 padding bits) and stops at the hub within ±1 min of the planned
time. Rules that need a match apply wherever it exists; unmatched pairs fall back to the next
level. The share of matched hub arrivals (≥ 95 % "applied", else "partly applied") and the
coverage per rule type are reported, not used as a gate.

**Offered and usable pairs.** Offered: T_pair ≠ 999 and T_pair ≤ planned gap ≤ 15 min
(`offered_mask`). Usable for a question with margin m: offered and T_pair ≤ m; pairs needing
more than m are excluded and counted; pairs with T_pair < T_cell stay in.

**Cell minimum T_cell** (`cell_minimum`): the `UMSTEIGL` or `UMSTEIGV` rule of the question's
two lines if the question names both and a rule applies, else `UMSTEIGB`. `UMSTEIGZ` never sets
T_cell. A line's operator for this lookup is the unique operator of its matched journeys.

**Decision rule** (`connections.transfer_rule: official`; decoder, crisp view and explanations
as in §5):

- Main path (≥ 20 usable pairs): s = m + (actual gap − planned gap) − T_pair per row; cancelled
  departure s = −∞; unknown gaps dropped; p_miss = fuzzy proportion of μ_missed(s).
- Fallback (< 20 usable pairs): slack = (m − T_cell) − arrival delay of the arriving line's
  arrivals (punctual departure assumed); p_miss = fuzzy proportion of μ_missed(slack).
- m < T_cell is answered, flagged (`below_official_minimum`) and explained with "The
  timetable's minimum transfer time for this change at <hub> [for <line> to <line>] is <T> min;
  this connection is not offered."

**Cells and hypotheses.** Margins m = T_cell + b, b ∈ {0, 1, 2, 3, 5}
(`connections.official_buffers_minutes`), from `eval/questions_official.jsonl` (same sampler and
seed as `eval/questions.jsonl`, segments of offered pairs). H2.1: share of cells where the crisp
view (§5, unchanged) and the fuzzy verdict differ, Wilson 95 % CI, rules of H2a. H2.2: flip rate
of b ≤ 1 minus b ≥ 3, Fisher exact two-sided, rules of H2b. `srq2_official_sensitivity` reports
the same cells under the fixed 2-minute rule (optimistic bound; the official minimum is a
cautious planning standard).

**Limitation.** The sampler draws arriving-line or product segments only, so every generated
cell has T_cell = `UMSTEIGB`; line and operator rules act per pair through T_pair.
`srq2_official_pairs` reports, per hub, the share of offered pairs whose T_pair comes from a line
or operator rule.

**Kept on the fixed rule** (pinned with `engine.pin_preregistered`, D-034): H2a, H2b, H3a-H3c
and the Batch C prompts (built with 2 min), the old question set `eval/questions.jsonl` and
their ablation rows. Since D-034 the official rule is the default: the app, I4, the revised
language-model prompts and H31-H33 (§6.1) use it.

### 5.3 Exact trip (app only, D-035, UC-087)

Not part of the paper, the hypotheses or results/ (D-035 (2)). `assistant/itinerary.py` answers
one concrete trip with at most one change at a study hub from the processed tables of the data
period (D-041; the app's own window, D-040);
all times are wall-clock minutes after midnight of the operating day.

**Stops.** `find_stop` resolves a typed name against `arrivals.stop_name`: exact, then case-
and accent-insensitive, then a unique prefix, then a unique match at the start of a word
("Bumpliz Nord" → "Bern Bümpliz Nord"); no match or several matches raise an error.

**Combinations.** Per operating day: an origin call of run A, a later call of A at the hub
(leg 1), a connection row A → B at the hub (2-15 min planned window, D-009) and a later
destination call of B (leg 2). Leg 1's departure is A's planned *arrival* at the origin
(processed arrivals have no departure rows, so a trip cannot start at a train's first stop);
leg 2's planned departure is A's planned hub arrival + `planned_gap_min`. A direct trip is an
origin call and a later destination call of the same run. Combinations with the same lines,
train numbers (from the journey id, `ch:1:sjyid:100015:16223-002` → 16223) and planned times
form one itinerary (`Itinerary.key`); n_days = days of the weekday group with that
combination; required_min = the most frequent T_pair (D-033); not-offered pairs (gap < T_pair)
are kept and flagged. The departure window applies to the origin time (inclusive).

**Day status** (every day of the weekday group in the data period, checked in this order):
1. `timetable_changed`: the itinerary's trains (line + train number) ran that day with other
   planned times at its stops (e.g. IR16 2163 reaching Zürich HB at 09:09/09:10 on 12-16 Oct).
2. `not_planned`: with the HRDF hub trips, a train's journey has no HRDF trip at the hub that
   day (journeys never present in the HRDF hub trips fall back to the next rule); without
   them, the train has no row that day.
3. A cancelled feeder → `missed_no_plan_b`, cancelled = True (no routing to another feeder).
4. Otherwise the change is judged against required = `my_change_min` or the day's T_pair:
   slack = actual gap − required; `made` if slack ≥ 0. A missed change or a cancelled leg 2
   (cancelled = True) searches plan B; `missed_plan_b` or `missed_no_plan_b`.
5. `no_data` if an actual time the rule needs (actual gap, arrival at the destination) is
   missing.

Only made / missed_plan_b / missed_no_plan_b are counted. The arrival delay is the actual
arrival of the train caught at the destination − the itinerary's planned arrival, measured at
the destination (delay recoveries on the way are real, e.g. IR16 2163 on 12 Oct: +16 min at
Baden, +1.3 min at Zürich HB).

**Plan B on a day.** First the same feeder's other connection rows to the destination with
actual gap ≥ required (`connections`); else any run leaving the hub with actual departure ≥
feeder actual arrival + required (`arrivals_fallback`). For the fallback the departure comes
from any connection row at the hub (any feeder's planned arrival + planned gap, + dep delay),
so runs starting at the hub count; a run known only from its hub arrival row uses that
arrival as the departure (TODO(verify)). Among the candidates the earliest actual arrival at
the destination is caught.

**Plan-B line and tracks.** `plan_b` takes per itinerary day the not-cancelled run leaving
the hub after leg 2's planned departure with the earliest planned arrival at the destination
(same two sources, planned times), and reports the most frequent one (wait = its planned
departure − leg 2's, extra = its planned arrival − the itinerary's). `planned_tracks` reads
HUB_TRACKS (UC-086) by hub, day and train number (HRDF numbers are zero-padded), preferring
the row whose HRDF time equals the leg's planned time at the hub; the most frequent track per
leg over the counted days, `varies` if it differs. Always the *planned* track (D-035 (8)).

### 5.4 Exact trip (app only, D-035): verdict and sentences (UC-088)

App only (UC-088, `assistant/trip_answer.py`); not part of the paper, the hypotheses, the
invariants or results/. Input: the days of one itinerary replayed by UC-087
(`DayReplay`: status, slack at the change, arrival delay at the destination). Same
vocabulary, decision sets, core quantifiers and evidence check as §5 and §5.1; no new
parameter.

**Counted days.** Only days with status made / missed_plan_b / missed_no_plan_b enter; not
planned, timetable changed and no-data days are skipped and shown (`skipped_note`). No
counted day → `NoDataError`.

**Inputs** (n = counted days; shares by the fuzzy proportion of §2):

- p_miss = mean over the n days of μ_missed(slack_min) of the words named by
  `exact_trip.slack_words` (D-038: `connection_slack_grace_minutes:missed`; without the key
  the pre-registered `connection_slack_minutes:missed`);
  a cancelled leg, or a missed day without slack, is 1; a made day without slack is 0.
  None for a direct trip (no change).
- p_late = mean over the n_late counted days with an arrival delay of
  max(μ_late, μ_very_late)(arrival_delay_min) (`arrival_delay_minutes`): fully late from
  5 min, partly from 3 min. Days without an arrival delay (no later train found) are left
  out and named in the count sentence; none at all → `NoDataError`.

**Verdict** (D-035 (7), arrival-based, decided by the PM on 11 Dec 2026): decision =
`engine.decide(p_late)` on the decision sets of §5 (ties → the more cautious word). p_miss
never sets the verdict but is always explained, so a change that is often missed but cheap to
miss (the next train still arrives on time) can be safe. Judged against the passenger's own
change time if given (`judged_against = own`), else the official T_pair (§5.2). This is the
rule `exact_trip.verdict: arrival`; the app uses `change` (D-036, §5.5), which decides on
p_miss and puts the change sentences first.

**"Why" sentences**, in this order (arrival first, it carries the verdict):

1. Arrival, quantified: the core quantifier Q with the highest μ_Q(p_late), shown only if
   μ_Q(p_late) ≥ β and it passes the H1.1 evidence check (§5.1; `fuzzy/evidence.py`, rows =
   the n_late days, clusters = operating days, `mining.evidence_ci_level`,
   `mining.evidence_interval`): "On {few / about half of the / most} {weekdays} you reach
   {destination} 5 or more minutes late."
2. Arrival count (always; crisp, no truth badge): "You reached {destination} 5 or more
   minutes late on {k5} of {n_late} {weekdays}[ (3 to 5 minutes late on {k3} more)][; {m}
   {weekdays} with no measured arrival are left out]." or, when no day is late at all,
   "You reached {destination} at most 3 minutes late on all {n_late} {weekdays}."
   k5 = days with delay ≥ 5, k3 = days with 3 < delay < 5.
   Wording of sentences 3 and 4 (UC-094): the data measures the time a passenger had to
   change (the feeder's actual arrival to the connecting train's actual departure), not
   whether they caught the train, so the change sentences say "less than {need}" instead
   of "missed". {need} = "the official {T} minutes" (T_pair, the same on every counted day),
   "the official minimum change time" (T_pair differed between days), or "your {m} minutes"
   (`my_change_min`); `trip_answer.time_needed`.
3. Change, quantified: as 1 on p_miss: "On {Q} {weekdays} you have less than {the official
   change time | your change time} at {hub}."
4. Change count (always): "On all {n} {weekdays} you had at least {need} at {hub}." or "On
   {k} of {n} {weekdays} you had less than {need} at {hub}[, and on {c} more a train was
   cancelled]." followed by what a miss would cost, the largest arrival delay C on a missed
   day (whole minutes): " If you then miss the {connecting line}, the next train gets you
   there only about C min later" (one day) / "at most about C min later" (several) when
   every such day arrived less than 5 min late; "C min later" / "up to C min later"
   otherwise; "still gets you to {destination} on time" for C ≤ 0; "; no later train was
   found on {m} of those days" or " No later train was found that day / on those days." for
   missed_no_plan_b days. k = days with status missed_* without a cancelled leg, c = days
   with a cancelled leg ("A train was cancelled on {c} of {n} {weekdays}; on the other …
   you had at least {need} at {hub}." when k = 0). A direct trip has no sentences 3 and 4,
   only "The {line} was cancelled on {c} of {n} {weekdays}." if a counted day was
   cancelled. Day table statuses: "enough time to change", "too little time, next train",
   "too little time, no later train found" (UC-094).

With few counted days the evidence check usually hides sentences 1 and 3 (e.g. p = 0 on 4
days: the Clopper–Pearson guard gives hi ≈ 0.60), so the count sentences are always shown.
`verify_trip_answer` recomputes p_miss, p_late, the decision and rebuilds every sentence,
truth, n and evidence interval from the days (empty list = faithful).

**View** (`trip_view_model`): the plan-B line "If you miss the {line 2}, the {plan-B line}
leaves {wait} min later, arrives {HH:MM}, +{extra} min."; tracks always as "Planned track:
arrive on {a}, depart from {d}[ on most days][; plan B {line} from {t}] (planned; the actual
platform may differ)." because Ist-Daten has no platform ids for trains; a not-offered
change names the official minimum ("the official minimum transfer time is 6 min, the plan
leaves 5 min") and what the answer is judged against; skipped days as "{k} day(s) skipped:
the timetable did not run the {lines} that day / on those days (planned)" (timetable
change, no data likewise). Every number shown is a field of the TripAnswer.

### 5.5 Exact trip as a journey planner (D-036)

App only (UC-090, `assistant/planner.py`); not part of the paper, the hypotheses, the
invariants or results/. It composes §5.3 and §5.4 (`find_itineraries`, `replay`, `plan_b`,
`planned_tracks`, `trip_answer`) and adds no new vocabulary or threshold. Settings:
`config/study.yaml exact_trip` (`verdict: change`, `min_days: 10`, `max_results: 6`).

**Search.** The passenger gives From, To, travel date and "depart at". The day type of the
travel date (Mon-Fri weekday, Sat/Sun weekend) picks the history: the runs of that day type
in the data window (D-040, D-041); before the 2027 timetable (UC-101) the list is not yet
the timetable of the travel date (D-036 (5)) and says so.
From the 2027 timetable the list is the planned trains of the travel date (UC-101). Each
is matched to the history: same train numbers and planned hub times, else (D-042, UC-104) same
train numbers and change station with planned times at most 15 min apart, the closest. A moved
connection keeps each history day's delays (feeder arrival, connecting departure, destination
arrival), so a day's real change time is its history value + (new planned change - old planned
change); the answer, late-feeder evidence and what-if are computed on the new times, without
plan B and planned tracks of the old timetable. Assumption: a train's delays do not depend on a
move of a few minutes. Unmatched connections get no verdict with the reason (direct train;
first train starts at the origin, where ARRIVALS have no times; new in the timetable).
Candidates are the itineraries of `find_itineraries` departing the origin at or after
"depart at" (to 23:59), direct and with one change at every study hub that is neither origin
nor destination. Only offered itineraries (planned change ≥ T_pair, D-033) are kept; a
not-offered pair is never listed. Sorted by planned departure, then planned arrival, then
key; the first `max_results`. Before the calls the tables are narrowed to the arrivals at
origin, destination and the hubs and to the connection rows at the hubs whose departing run
reaches the destination; every row §5.3 uses for such a trip is kept.

**Change pattern.** Itineraries with the same feeder (line, train number, planned hub
arrival) and the same connecting train (line, train number, planned hub departure) are one
connection (D-036 (3)): days on which only the destination arrival differed (construction
timetable, e.g. IR16 2163 reaching Zürich HB at 09:09/09:10 on 12-16 Oct) count for the
change. A direct trip's pattern is (line, train number, planned origin departure). The
variant shown is the one with most days (ties: earlier departure / arrival). The days of the
pattern are the per-day replays of all variants merged: per operating day the counted replay
(made / missed_*) of whichever variant ran, else the shown variant's status. On a day of
another variant the arrival delay is measured against that variant's planned arrival (the
timetable of that day). change_days = counted days, change_made = made days, change_missed =
missed_* days.

**Cancelled days are not counted** (D-037). A day with a counted status on which a leg was
cancelled (Ist-Daten `FAELLT_AUS_TF`; `DayReplay.cancelled`) is removed from the days before
`trip_answer` and from change_days, p_miss, the "Why" sentences, the feeder evidence, the
what-if and the arrival box. Reason: a journey planner shows a cancelled train, so the
passenger would not have planned that connection; the question "will I make this change?"
is about the transfer, not about whether the train runs. The days are kept in
`ConnectionCheck.cancelled_days` and shown separately: caption "…; {line} cancelled on {k}
more {weekdays} (not counted)", headline "The {line} was cancelled on {k} more {weekdays}
({dates}); cancelled days are not counted.", and a day-table row "{line} cancelled (not
counted)". {line} is the connecting train when the feeder ran on every such day (replay
status missed_plan_b), else "a train". Limit: Ist-Daten does not say whether a cancellation
was announced in advance (construction, known to the journey planner) or happened at short
notice (the passenger is affected); both are left out.

**Verdict on the change** (`exact_trip.verdict: change`): `trip_answer` on the merged days;
decision = `engine.decide(p_miss)` with p_miss of §5.4 (fuzzy share of μ_missed(slack),
cancelled = 1, but cancelled days are removed before, D-037). A direct trip has no change
and gets no verdict ("direct train, no change to check", D-037); its answer is kept for
"Why" ("The {line} ran on all {n} {weekdays}.") and the arrival box.
`exact_trip.verdict: arrival` keeps decide(p_late) of §5.4. Under the change rule "Why"
lists the change sentences (§5.4 sentences 3, 4) before the arrival sentences (1, 2), which
stay as information. `verify_trip_answer` recomputes the decision
with the configured rule.

**No verdict.** Fewer than `min_days` counted change days → verdict None, no answer, and
the reason "only {n} {Saturdays | Sundays | weekend days | weekdays} of history (minimum
10)" (Saturdays / Sundays when all counted days are that day, weekend days when mixed; "no
… of history" for n = 0). The evidence below is still shown.

**Real change time and late-feeder evidence** (next to the verdict, never in it), over
the counted change days. spare = planned change − official minimum T (required_min).
Feeder delay = ARRIVALS `delay_min` of the feeder at the hub; departure delay =
CONNECTIONS `dep_delay_min` of the feeder → connecting row.

- "How much time did you really have at {hub}?" (UC-094; replaces the feeder-delay buckets
  of UC-090, which read "on time 0 / late 20" whenever spare = 0). Days by real change time
  = slack + T, bucketed on the slack so the top row equals the made days: slack ≥ 0 ("{T}
  min or more (official minimum)"), −1 ≤ slack < 0 ("{T−1} to {T} min"), −2 ≤ slack < −1,
  −3 ≤ slack < −2, then the rest ("under {T−3} min"); steps stop at 0 min ("the {line} had
  already left" for a negative real change time). The note gives the range and median of
  the feeder delays and the range of the departure delays (one decimal), names the made
  days when they are 1 to 3 and some day was short ("You had the full 6 minutes only on 7,
  9 and 26 Oct, when the IC1 was at most 0.5 min late."), else `late_days_made`: made days
  with x > spare (one decimal), with both delays ("On 12 Oct your S52 was 6.5 min late, but
  you still had the official 6 minutes: the IR16 left Bern 19 min late.").
- What-if, "How late can your {feeder} be?": hypothetical feeder delays f ∈ {0, spare,
  spare+1, spare+2, spare+4, spare+6} (whole minutes half up, ≥ 0, deduplicated); on each
  counted day with a known departure delay d, made iff planned change + d − f ≥ the day's
  required minimum (T_pair) ("You'd still have {T} min"). Next to it how often the feeder
  really was that late, over the days with a known feeder delay: x ≥ f, and for the f = 0
  row ("on time") x < 1 min (UC-094, so the hypothetical column is not read as a count of
  late trains). All rows are shown.
- Plan B (`plan_b`) and the destination arrival are shown as information: the arrival box
  counts the made days of the shown timetable (caught train = leg 2 with the shown planned
  arrival) with delay ≤ 3 min (where `late` starts, config/vocabulary.yaml) and lists the
  others ("almost 5 min late" = 4.6-4.9, rounded half up).

**Views.** `list_view_model` (cards: times, duration, lines regional / long, change text with
official minimum and planned tracks, verdict and caption "at least the official {T} min
on {n} of {n} {weekdays}" / "under the official {T} min on {k} of {n} {weekdays}" (UC-094),
plus the cancelled days, / the no-verdict reason)
and `detail_view_model` (headline "On {k} of {n} {weekdays} in {month} you had less than
the official {T} minutes to change at {hub}." with the note "Judged by the official minimum
change time. The data shows how much time you had, not whether you made it." (UC-094),
plan-B line, timeline with planned tracks, change box (with "Any delay of the {feeder} cuts
into these {T} minutes." when spare = 0), real change time, what-if, arrival, "Why" and
days of §5.4; UC-093: `verdict_math`, the share the
verdict was decided on and its membership in each decision set, with the rule "highest
membership, ties to the more cautious word" of §5). Every number shown is a field of the
ConnectionCheck or its answer, or a count / rounding of those fields (faithfulness test,
tests/test_planner.py). Real data (Bern Bümpliz Nord → Zürich HB, Fri 11 Dec 2026, from
07:15): S52→IR16 safe, at least the official 6 min on 20 of 20 weekdays (15 days 08:54 +
5 construction days); S52→IR35 safe, 20 of 20; S5→IC81 safe, 11 of 11 (IC81 cancelled on
13 Oct, not counted; under D-036 alone it was at risk, 1 of 12);
S52→IC1 (5 min < 6) not listed; what-if for S52→IR16: 20/20 up to 5 min late, 12/20 at 6,
4/20 at 8, 2/20 at 10 (the S52 was under 1 min late on 8 of 20 days, at least 4 min late on
1). Zürich HB → Bern Bümpliz Nord, Wed 23 Dec 2026 from 17:15, IC1 17:22 → S52 18:34 at
Bern (planned change 6 = official minimum, no spare): risky, p_miss = 0.84, under the
official 6 min on 17 of 20 weekdays; real change time ≥ 6 / 5–6 / 4–5 / 3–4 / < 3 min on 3 /
4 / 7 / 4 / 2 days; the IC1 arrived 0.0 to 4.5 min late (median 1.9), the S52 left 0.2 to
1.4 min late; what-if 20 / 2 / 0 / 0 of 20 at 0 / 1 / 2 / 4 min late, against 5 days under
1 min and 15 / 10 / 2 days at least 1 / 2 / 4 min late.

**Grace (D-038, UC-095).** With `exact_trip.slack_words: connection_slack_grace_minutes`
the verdict counts a day as missed only beyond 1 min short of the official minimum (fully
from 3 min short). The counts shown stay crisp ("under the official 6 min on 17 of 20
weekdays"); the count sentence adds the days beyond the grace ("…, 13 of them by more than
1 minute"), the quantified sentence reads "On {Q} {weekdays} you are more than 1 minute
short of the official change time at {hub}.", the verdict note names the grace, and the
change-time card's tones follow the word (5–6 min good, 3–5 min partly, under 3 min bad).
Real data: IC1 17:22 → S52 18:34 at Bern risky, p_miss 0.84 → 0.31 (still risky); IC1 18:22
→ S52 19:34 risky → at risk; S52 → IR16 / IR35 / S5 → IC81 at Bern safe as before.

**Planned change time as the yardstick (D-039, UC-097).** With `exact_trip.yardstick:
planned` the verdict's slack is actual change time − planned change time (the replay keeps
the official minimum for the day status, plan B and arrival). p_miss = mean μ_missed of the
grace words on that slack. Sentences: quantified, on 1 − p_miss, "On {Q} {weekdays} you get
the planned {P} minutes to change at {hub}." (β and evidence check); count (always) "You had
at least {P − 1} of the planned {P} minutes at {hub} on {k} of {n} {weekdays}[, and 3 or
more minutes less on {m}]." plus the plan-B cost (Why). Headline and card caption are only
fuzzy (Nikhil, 12 Dec 2026): safe "On {Q} {weekdays} you get the planned {P} minutes to
change at {hub}." (core quantifier of the highest truth on 1 − p_miss); at risk the same "…,
but sometimes you lose several minutes of it."; risky "At {hub} you often lose several of
the planned {P} minutes to change." "sometimes" / "often" are the at-risk / risky decision
sets read as words (§5), so sentence and verdict come from the same fuzzy set; the core
quantifiers are not used for the risk part because their gap around 0.25–0.4 gives no word
with truth ≥ β there. When the kept part does not pass β and the evidence check, the note
"Based on only {n} {weekdays} of history, so this is a rough guide." is shown. Captions
"planned {P} min on {Q} {weekdays}[, sometimes several min less]" / "planned {P} min, often
several min less". "How is this verdict computed?" opens with the cluster graph (UC-098,
`app/cluster_view.py`, data `verdict_math.cluster`): every counted day as a dot at its real
change time, stacked in 0.25-min bins, on the zones kept (≤ 1 min less than planned) / partly
lost / lost (≥ 3 min less); above it the "missed" curve with the same days at their
membership; caption "p_miss = mean membership in 'missed' = … → {verdict}". Plan B "Missed the {line}? Next train to
{dest}: {hh:mm} ({line}, planned track …), arrives {hh:mm}, {n} min earlier | (+n min)."; the
change-time card, what-if (steps from the grace: on time, 1, 2, 3, 5, 7 min late; "still
{P − 1}+ min") and day table are relative to P. Real data (all patterns with ≥ 10 days,
cancelled days left out): Safe / At risk / Risky 59 / 34 / 7 % (official minimum with grace:
90 / 8.5 / 1.8 %). S52 14:19 → IR35 14:38 at Bern (P = 12, official 6 = Bern's station
default): 11.4–16.1 min real, safe, "On most weekdays you get the planned 12 minutes to change
at Bern."; plan B IC81 15:02, arrives 15:58, 8 min earlier. Zürich HB → Bern Bümpliz Nord
from 17:15: IC1 17:22 and IC81 18:56 risky, IR35 17:48, IC8 17:56 and IC1 18:22 at risk.

**Change rule, the app's setting (D-045, UC-109).** `exact_trip.yardstick: change` replaces
D-039 in the app (D-039 and the official yardstick stay selectable). Per counted day,
μ = `Vocabulary.change_missed`(c, T, P) (§5.8): c = the day's real change time
(`actual_change_min`), T = the day's official minimum (`required_min`, else the itinerary's),
P = the connection's planned change time. A counted day without a change time is missed (1)
if its status is missed, else 0, as before; cancelled days stay out (D-037); p_miss = the
weighted share (D-040); decision = decide(p_miss); `min_days` unchanged. Sentences (Why):
quantified, on 1 − p_miss, "On {Q} {weekdays} you have enough time to change at {hub}
(planned {P} min, official minimum {T} min)." (marker `change_missed:enough_time`, β and
evidence check); count (always, `change_missed:missed`) "At {hub} you had the planned {P}
minutes (at most 1 min less) on {k_P} of {n} {weekdays}[, at least the official {T} minutes on
{k_T}][, and 3 or more minutes less than the official minimum on {k_F}]." plus the plan-B
cost; k_P = days with c ≥ P − 1 (μ = 0), k_T = days with c ≥ T (the crisp made days), k_F =
days with c ≤ T − 3 (μ = 1). Headline and caption (only fuzzy): safe "On {Q} {weekdays} you
have enough time to change at {hub}."; at risk "…, but sometimes too little."; risky "At
{hub} you often have too little time to change." (the decision set read as a word, as for
D-039). The strict side of "Strict vs fuzzy connection" (`planner.strict_view`,
`ConnectionCheck.strict_*`, view key `strict`): a counted day is missed iff c < T (no change
time: by its status), share k / n unweighted (an official count), word = `crisp_decision`
with the crisp baseline's thresholds (0.075 / 0.25); shown as a "Strict" chip under the
"Fuzzy" one on each card and in the detail header, named "official minimum", not SBB's
method (TODO(verify), §5.8). Change-time card (`planner._change_buckets_d045`): "{P − 1} min
or more (planned {P})" good, "{T} to {P − 1} min (official minimum or more)" (only if P − 1 >
T), then 1-min rows below min(T, P − 1), then "under …" / "the {line} had already left"; tone
good if μ = 0 at the bucket's lower end, bad if μ = 1 at its upper end, else warn. The what-if
stays on the official minimum. Cluster graph (`planner._cluster_change`): points at c with μ
from the change word, zones enough time (c ≥ P − 1) / partly missed / missed (c ≤ T − 3),
the curve over c reaching the fully-missed range. Day table statuses for made days: "kept the
planned time" / "less than planned, official minimum kept" / "under the official minimum".
The words page draws the change word for P/T = 6/6, 10/6 and 12/6 (`words_view.change_panel`).
A moved train (D-042) is judged again on its new P (the old P and T no longer apply), so its
p_miss may change; its strict count uses the moved change times. Real data (app window 12 Sep
– 11 Dec 2026, every offered pattern at the hubs with ≥ 10 days, cancelled days left out,
pattern level as `slack_grace`; 65,507 patterns, 35,998 weekday): Safe / At risk / Risky
D-039 66.3 / 27.4 / 6.3 %, D-045 85.2 / 12.4 / 2.4 % (recency-weighted), strict 76.6 / 13.2 /
10.2 %; the fuzzy word differs from the strict one on 18.1 % of patterns (10,153 more
lenient, 1,684 more cautious; 62.8 % at spare ≤ 1 min, 4.7 % at spare ≥ 3 min). Bern Bümpliz
Nord → Zürich HB from 14:00: S52 → IR16 / IR35 safe (63 days, p_miss 0.001, strict 0 of 63);
Zürich HB → Bern Bümpliz Nord from 17:15: IC1 17:22 and 18:22 (P = T = 6) risky (strict 53 /
48 of 65 / 61), IC8 17:56 and IC81 18:56 at risk, IR35 17:48 safe.

**Recency weights (D-040, UC-100).** Day d gets w_d = 2^(−age_d / h), h =
`exact_trip.half_life_days` (28), age in days before the reference day (`exact_trip.window.end`,
else `data.period.end`). p_miss = Σ w μ_missed / Σ w and p_late likewise (`trip_answer.
weighted_share`; equal weights = the fuzzy proportion of §2). Evidence check
(`trip_answer.weighted_evidence`): each day is a cluster of size w_d (n = Σw, S_d = w_d μ_d),
and the number of clusters is Kish's effective number of days n_eff = (Σw)² / Σw², so
`interval_from_sums` (§4.1, cr1_t) gives SE = √(n_eff / (n_eff − 1) · Σ w_d² (μ_d − p)²) / Σw
and the t interval on n_eff − 1 df; with all w = 1 this is exactly the unweighted check.
"Recently better / worse": the verdict on only the last `exact_trip.recent_days` (28) days,
unweighted, if it differs from the weighted verdict and ≥ 5 counted days lie inside and
before that span. Count sentences stay plain counts. On the October data (reference 28 Oct)
the weights range 0.5–1 and no verdict changes (Zürich HB → Bern Bümpliz Nord from 17:15:
p_miss 0.31 → 0.33, 0.15 → 0.14, 0.11 → 0.13, 0.18 → 0.19, 0.06 → 0.04, 0.43 → 0.41).

### 5.6 Where does "missed" begin? Slack grace, post hoc (D-038, UC-095)

Module `evaluation/slack_grace.py`, tables only, no hypothesis (the rule was chosen after the
data had been seen). Inputs: CONNECTIONS annotated with the official minimum transfer time
(`transfer.with_official`, §5.2), offered pairs only. Slack s = actual gap − T_pair
(minutes); a cancelled departing train gives s = −∞ (missed under both words, the encoder's
convention; the D-037 variant leaves those days out).

- `slack_grace_shortfall`: days, cancelled, short (finite s < 0) and the share of short days
  less than 0.5 / 1 / 2 / 3 min short; per hub and in total.
- `slack_grace_verdicts`: change patterns = (hub, arriving line + train number, departing
  line + train number, planned gap, weekday / weekend) with at least `exact_trip.min_days`
  (10) days; p_miss = mean μ_missed(s); verdict = `engine.decide` with the decision sets
  (§5); per word (pre-registered / grace), cancelled days missed / left out, hub.
- `slack_grace_flips`: patterns by (pre-registered verdict, grace verdict).
- `slack_grace_sweep`: "missed" = 0 at g min short and 1 at g + 2 min short (2 = the grace
  word's ramp width), g ∈ {0, 0.5, …, 3}; g = 1 is the grace word.
- `slack_grace_histogram`: change days by s in 0.5-min bins on [−10, 10) plus open ends.

`make slack-grace` writes these CSVs without touching results.json; `make eval` writes them
too. Paper: macros `\SlackGrace…`, `tables/slack_grace.tex` and
`figures/slack_grace.pdf` (`scripts/plot_slack_grace.py`) via `make paper-numbers`.

Real data (October 2026, local run 11 Dec 2026): 896,795 change days, 7.3 % short of the
official minimum (65,055), of which 30 / 51 / 73 / 82 % by less than 0.5 / 1 / 2 / 3 min;
5.8 % with a cancelled departing train. 34,588 patterns: pre-registered safe / at risk /
risky 70 / 17 / 13 %, with grace 82 / 12 / 5.8 %; cancelled days left out 76 / 14 / 9.4 % →
90 / 8.5 / 1.8 %. Flips: 1,700 risky → at risk, 960 risky → safe, 3,388 at risk → safe, 0
stricter. Sweep: risky 8.9 % at g = 0, 5.8 % at g = 1, 4.8 % at g = 3.

Who sets the boundary. The data contain the trains' times, not whether a passenger caught the
train, so they cannot locate "missed"; fitting the word to the slack distribution (quantiles,
clustering) would turn it into "worse than usual". As for every other word (§1), the
boundary is a stated design choice, and the sweep shows how much the verdicts depend on it.
SBB defines a connection as a planning guarantee of the minimum transfer time, not as a
measurement rule; SBB reports a share of passengers who reached their connections (98.7 %
in 2023 per SRF), passenger-weighted with an unpublished method. TODO(verify): primary
source for both before citing them; whether official minimum transfer times contain a
reserve is not documented in our sources.

### 5.7 Strict vs fuzzy punctuality: the passenger builds R (app only, D-043, D-044, UC-107)

Implementation: `urban_computing.assistant.explore` (pure) and `app/explore_view.py`.
Rows: the app window's arrivals with a measured delay (cancelled and unmeasured left out, as
in §4.1). The passenger sets R = any of line (key operator/product/line, §4.1), station, time
band and day group, alone or combined (16 patterns); all are crisp masks. The line list is
limited to the lines calling at the chosen station and vice versa.

- **Narrowing trail.** One step per part set, in the order network → line → station →
  time band → days. Per step: n, the number of train runs, the crisp share
  |{x < `crisp_baseline.punctual_threshold_minutes`}| / n (the official 3-minute rule), and
  the *on time* summary below.
- **Summary of a word S over the rows of R.** p̂ = (1/n) Σ μ_S(x_i); Q = the core quantifier
  with the highest μ_Q(p̂) (ties: vocabulary order, as `engine._best_quantifier`); valid if
  v = μ_Q(p̂) ≥ β. Evidence (§4.1): `evidence_interval(μ_S, clusters, Q, level, method)` with
  the config's `evidence_ci_level`, `evidence_interval` and `evidence_cluster`; the sentence
  holds if G ≥ 2 and v_low ≥ β, and only then is it shown (template of `render_sentence`,
  the station as the segment). Otherwise the view states the measured share and why there
  is no sentence (no word reaches β, or the range of p̂ is too wide).
- **Hidden by the network.** A step is flagged if its *on time* sentence and the network's
  both hold with different quantifiers (the situation H1b counts).
- **Detail.** For the full R, the summary of each arrival-delay word.
- **Map.** For R without its station, the *on time* summary at every station
  (`station_summaries`): per-station sums Σμ, n and the per-(station, run) sums of
  `cluster_sums`, passed as arrays to `interval_from_sums`; best quantifier, β, interval and
  v_low as above, so each station equals the summary computed on its own rows (tested).
  Colour: the word that holds (most / about half / few on time), grey if none holds, faint for
  small samples; coordinates from the service-point list (WGS84).
- **Official rule vs our words.** Two donuts for R: the crisp split (share under the threshold
  vs the rest) and the fuzzy shares p̂ of the four arrival-delay words, which add up to 1
  because the words form a Ruspini partition (§1). A histogram of the delays (half-minute
  bins, earlier / later values in the first / last bin), each bar in the colour of the word
  with the highest membership at its centre, under the four membership curves and the
  threshold line.
- **Station labels** carry their accent-free words ("Bern Bümpliz Nord · … · bumpliz"), so the
  dropdown's search finds a station typed without accents.
- **Between two stations** (the default mode). From A, to B, optional operator, time band (of
  the arrival at A) and day group. Rows: the train runs (operating day × journey) with a
  measured arrival at A and a later one at B (`od_pairs`; a run that starts at A has no
  arrival there and is not counted; cancelled runs are not counted). Per line and for all
  lines: the crisp share at B, the summaries at B (as above, runs as clusters) and the median
  delay change on the way, delay at B − delay at A (positive: time lost). The To list holds
  the stations reached after A on the same run (`destinations`); the map shows A, B and the
  stops in between (`od_route`).
- **Route lines** (D-044). Between two stations, each line is drawn as a path through its
  stops: the line's run with the most measured stops between A and B, in planned-time order
  (`od_paths`). A chosen line in the other mode is drawn through the stops of its run with the
  most measured stops (`line_path`). The paths join stations with straight segments (no
  track geometry); they are a drawing aid and carry no number.
- Samples with fewer than 30 measured arrivals or a single run are flagged, not hidden.

No new formula: the words, β, interval, clusters and check are those of H1.1; the view adds
no study result.

### 5.8 One rule for a change: H2.1 / H2.2 on the change rule (post hoc, D-045, UC-109)

Why. H2.1 (§5.2) compares the crisp 3-minute arrival rule (feeder only) with a fuzzy verdict
on an assumed margin m = T_cell + b, and the Exact trip (§5.5) judged a change against its
planned time. The views differed in object, reference and judgement at once. D-045 gives
the study and the app one quantity and one rule, so crisp and fuzzy differ only in how they
judge.

Quantities, per change day at a hub (all observed, no assumed margin):
c = actual change time = `actual_gap_min` (actual departure of the connecting train − actual
arrival of the feeder = planned gap + departure delay − arrival delay); T = official minimum
of the pair (T_pair, §5.2); P = planned change time; b = P − T (the timetable's spare).

Crisp official view: missed iff c < T (`fuzzy/change.py: crisp_missed`); p_crisp = share of
missed days; word by the crisp thresholds 0.075 / 0.25 (§5, D-026).

Fuzzy view (`fuzzy/change.py: ChangeMissed`, `config/vocabulary.yaml change_missed`,
w = 1 min; D-045 as revised on 14 Dec 2026):

    μ_missed(c; T) = 1                     c ≤ T − w
                     (T + w − c) / (2w)    T − w < c < T + w
                     0                     c ≥ T + w

The same rule as the crisp view with a soft edge: the crisp rule is exactly the cut μ > 0.5,
μ(T) = 0.5, and the edge is symmetric around T, so the fuzzy view is neither more lenient
nor more cautious than the crisp one by construction (flips can go either way; the data
decide). Reading: if passengers' real need is spread evenly over [T − w, T + w], μ(c) is the
share of passengers who could not make a change of c minutes, and p_miss the expected share
of days missed. μ is non-increasing and continuous in c. The planned time P plays no part
in "missed"; b = P − T only groups H22c and appears in the app's text. Example, Olten
(T = 5): c ≤ 4 → 1, 4.5 → 0.75, 5 → 0.5, 5.5 → 0.25, c ≥ 6 → 0. w = 1 is a design choice
(T is stated in whole minutes; passengers tolerate "about a minute", transportfocus2015); we
found no published study that grades "missed" for a change (SBB, Stratil-Sauer & Breyer
2025, Bundschuh et al. 2018 use a crisp cut; TODO(verify): add the two papers to
docs/literature.md). p_miss = mean μ; word = `engine.decide`.

Official train view (descriptive decomposition, not a hypothesis): on the same counted days
the feeder's arrival is late iff ≥ 3 min (D-007); p_train = late share; word =
`crisp_decision`. Comparing train → crisp change → fuzzy change separates the change of
object (the train or the change) from the fuzziness (`details.train_vs_crisp`,
`details.train_vs_fuzzy`).

Days on which the departing train was cancelled are left out of both views (D-037) and
counted; `srq2_change_sensitivity` reports them as missed (μ = 1, crisp missed) instead.

Study (`evaluation/srq2_change.py`). Unit: change pattern = (hub, arriving line + train
number, departing line + train number, P, weekday / weekend) on offered pairs (§5.2) with at
least `exact_trip.min_days` = 10 counted days; all patterns, no sampling. Equal day weights
(the app's recency weights, D-040, are a presentation choice). H21c = share of patterns with
crisp word ≠ fuzzy word, Wilson 95 % CI, rules of H2.1; H22c = flip rate at b ≤ 1 minus
b ≥ 3 (b with the pattern's most frequent T, ties larger), Fisher exact two-sided, rules of
H2.2. Tables: `srq2_change_patterns`, `srq2_change_sensitivity`, `srq2_change_sweep`
(w ∈ {0.5, 1, 2}) and `srq2_change_cutpoints` (the same cut points on both views: 0.05 /
0.20, the registered 0.075 / 0.25, 0.10 / 0.33). Sample mode counts patterns with one day
(the fixture has one day per pattern).

App (§5.5): `exact_trip.yardstick: change` uses the same μ per counted day, with the
official minimum of that day and the connection's planned change time; the strict side of
"Strict vs fuzzy connection" is the crisp official-minimum rule.

Results of the revised rule (13 weeks, batch K data; UBELIX job 25055080, 14 Dec 2026, 1 min
50 s, `srq2_change` from this branch, results.json not touched): 65,507 patterns, 2,750,526
counted days, 128,559 pair-days with a cancelled departing train left out. Crisp safe / at
risk / risky 76.6 / 13.2 / 10.2 %, fuzzy 75.3 / 13.3 / 11.4 %. **H21c** flip rate 0.042
(95 % CI 0.040–0.043; 2,722 flips: 2,198 fuzzy more cautious, 524 more lenient) →
**inconclusive** by H2.1's rule (≥ 0.10 needed for supported, < 0.02 for not supported).
**H22c** 0.131 − 0.008 = +0.123 (Fisher p < 0.001) → **supported** by H2.2's rule; at b ≤ 1,
1,637 of 1,787 flips are more cautious. Flip rate by spare b = 0 … 6+: Zürich HB 12.0 / 14.4 /
7.9 / 3.2 / 1.1 / 0.5 / 0.2 %, Bern 13.9 / 11.6 / 6.1 / 3.4 / 0.9 / 1.0 / 0.2 %, Olten 13.1 /
13.5 / 5.2 / 2.2 / 1.2 / 0.4 / 0.3 %. Width sweep w = 0.5 / 1 / 2: H21c 0.021 / 0.042 / 0.117,
H22c +0.056 / +0.123 / +0.339. Cut points 0.05 / 0.20, 0.075 / 0.25, 0.10 / 0.33: H21c 0.055 /
0.042 / 0.038, H22c +0.132 / +0.123 / +0.127. Cancelled days counted as missed: 68,503
patterns, H21c 0.038. Decomposition on the same patterns (descriptive): the official train
view (feeder ≥ 3 min late) and the crisp change rule differ on 31.9 % of patterns, the train
view and the fuzzy change rule on 33.4 % (95 % CI 33.1–33.8 %; 9,896 fuzzy more cautious,
11,991 more lenient); by spare b ≤ 1 / b = 2 / b ≥ 3: 68.4 % (9,227 of 9,318 more cautious) /
15.8 % / 25.7 % (11,326 of 11,331 more lenient). Reading: judging the change instead of the
feeder train changes about a third of verdicts (tight changes riskier than the train figure
says, changes with spare safer); the soft edge itself changes 4 %.

*First version, superseded on 14 Dec 2026 (kept for the record; F = 3, g = 1, knee = 0.5, a
band entirely below T plus a penalty for lost planned spare).* Preview on the pre-registered
October data (local run, 14 Dec 2026, 24 s): 33,921 patterns;
crisp safe / at risk / risky 74 / 14 / 12 %, fuzzy 82 / 16 / 2.5 %; H21c flip rate 0.184
(95 % CI 0.179–0.188, 6,225 flips: 5,430 fuzzy more lenient, 795 more cautious); H22c
0.641 − 0.045 = +0.596 (Fisher p < 0.001): at b ≤ 1 every flip is more lenient (shortfalls
of seconds that the crisp rule counts as misses), at b ≥ 3 755 of 1,035 are more cautious
(planned spare lost above the official minimum). Every sweep setting keeps H21c in
0.15–0.23 and H22c in +0.24 – +0.70.

13 weeks (12 Sep – 11 Dec 2026, batch K data; UBELIX job 25032849, 14 Dec 2026, 230 s,
`srq2_change` from this branch, results.json not touched): 65,507 patterns (35,998 weekday,
29,509 weekend), 2,750,526 counted days, 128,559 pair-days with a cancelled departing train
left out. Crisp safe / at risk / risky 77 / 13 / 10 %, fuzzy 86 / 12 / 2.2 %. H21c flip rate
0.170 (95 % CI 0.167–0.173; 11,145 flips: 10,128 fuzzy more lenient, 1,017 more cautious):
supported by H2.1's rule. H22c 0.636 − 0.032 = +0.605 (Fisher p < 0.001): supported by H2.2's
rule; at b ≤ 1 all 8,667 flips are more lenient, at b ≥ 3 996 of 1,393 are more cautious.
Flip rate by spare b = 0 … 6+: Zürich HB 85 / 49 / 15 / 5.5 / 4.6 / 4.0 / 2.4 %, Bern
75 / 37 / 11 / 5.7 / 2.5 / 4.6 / 1.9 %, Olten 80 / 37 / 12 / 4.3 / 2.6 / 2.8 / 1.7 %.
Cancelled days counted as missed: 68,503 patterns, flip rate 0.158 (0.577 vs 0.034). Sweep
(27 settings): H21c 0.14–0.20, H22c +0.29 – +0.69. The paper numbers need batch L2–L4.

TODO(verify): how SBB measures connection punctuality (§5.6); the crisp side is named the
"crisp official-minimum rule", not SBB's method.

## 6. Claim checkers (UC-042)

Implementation: `urban_computing.llm.checkers.check(claim, values, vocab, config)` (pure,
no I/O). Each parsed claim "Q [R] x are S" (UC-041, D-022) is scored twice on the same rows:
the segment's values for the summarizer's attribute, restricted crisply by R (time band /
weekday group equal to the claim's key), with missing values (NaN) dropped. The rules are
decision D-023.

**Missing vs cancelled.** NaN means "unknown" (e.g. no measured time) and the row is dropped
by both checkers. A cancelled connection (departing train cancelled, `b_cancelled`) is not
unknown: the passenger lost the connection. Callers therefore encode its slack as −∞, which
both checkers count as `missed` (crisp: −∞ < 0; fuzzy: μ_missed(−∞) = 1, μ_tight =
μ_comfortable = 0) and which stays in n. Example (test): slack [3, 3, 3, −1, −∞, −∞] gives
p(missed) = 0.5 over n = 6; with NaN instead of −∞ it would be 0.25 over n = 4.

**Crisp checker (Stat-to-Text style, D-012).** Each row gets exactly one crisp summarizer
word, then the crisp proportion p = (rows with the word) / (rows) is compared with a crisp
quantifier threshold, set-based as in Eida et al. 2026 (eida2026), but deterministic (no
LLM-written checker; D-012).

Quantifier thresholds (`crisp_baseline` in `config/study.yaml` where present):

| Quantifier | Crisp truth | Source / rationale |
|---|---|---|
| `most` | p > 0.5 | "most" = more than half, Stat-to-Text truth condition (D-012; eida2026 §2.2: most(R, S) iff \|R ∩ S\| > ½\|R\|; `crisp_baseline.most_threshold`). |
| `few` | p < 0.25 | Our choice: Stat-to-Text has no "few". A quarter keeps `few` clearly below `about_half`. |
| `about_half` | \|p − 0.5\| ≤ 0.1 | Our choice (ticket UC-042): within 10 percentage points of one half. |
| `almost_none`, `almost_all` | none (n/a) | Extended words (ablation only, D-022) have no crisp definition; only the fuzzy truth is reported. |

Crisp summarizer words, interval [lo, hi) in minutes. The boundary between neighbouring
words is the crossover of the fuzzy words, (c + d)/2 of the upper word's falling ramp (μ = 0.5
for both words, §1), except where a definition fixes it:

| Attribute | Word | Crisp interval | Boundary rationale |
|---|---|---|---|
| arrival delay | `on_time` | x < 3 | SBB punctuality: < 3 min late is punctual (D-007; `crisp_baseline.punctual_threshold_minutes`). |
| arrival delay | `slightly_late` | 3 ≤ x < 4 | Upper bound 4 = midpoint of the slightly_late → late ramp [3, 5]. |
| arrival delay | `late` | 4 ≤ x < 9 | Upper bound 9 = midpoint of the late → very_late ramp [8, 10]. |
| arrival delay | `very_late` | x ≥ 9 | — |
| connection slack | `missed` | x < 0 | Definition of slack: below 0 the transfer is not possible (§1). |
| connection slack | `tight` | 0 ≤ x < 1.5 | Upper bound 1.5 = midpoint of the tight → comfortable ramp [1, 2]. |
| connection slack | `comfortable` | x ≥ 1.5 | — |

The SBB rule makes `slightly_late` crisply narrow (3–4 min) although its fuzzy word spans
1–5 min; this is the intended contrast between the official and the graded view.

**SRQ3 crisp checker ≠ SRQ2 crisp baseline (by design).** The SRQ2 crisp *baseline* (UC-032,
D-007) is the official view: an arrival is punctual (< 3 min) or not punctual (≥ 3 min), so
"late" there means any delay ≥ 3 min. The SRQ3 crisp *checker* must score claims that use
our four delay words, so it needs one crisp reading *per word*: the 0.5-cut partition above,
where crisp `late` is [4, 9) and a 3-min delay is crisply `slightly_late`. The checker thus
models a Stat-to-Text-style verifier that takes the claim's words literally, while the SRQ2
baseline models the operator's punctuality statistic. Consequence (UC-004 borderline
fixture, Zürich HB IC1: 13 × 3 min, 12 × 0 min): "most trains are late" is crisply *false*
for the checker (0 of 25 rows in [4, 9)), although 52 % are late in the official sense;
"most trains are slightly late" is crisply true (0.52 > 0.5) but fuzzily false
(μ_most(0.52) = 0.057). An ablation with crisp `late` = official ≥ 3 min is UC-054.

**Fuzzy checker.** p_fuzzy is the fuzzy proportion of §2 (crisp R, μ_S from §1) and the truth
is v = μ_Q(p_fuzzy); the claim is fuzzily true if v ≥ 0.5 (`fuzzy_true`).

**Disagreement** (H3c): `crisp_true_fuzzy_false` if crisp is true and v < 0.5,
`crisp_false_fuzzy_true` if crisp is false and v ≥ 0.5, `none` if they agree, `n/a` if either
side is undefined (claim status not ok, word not in the vocabulary, attribute or restriction
column missing, no rows left, extended quantifier). Example (test): 52 % of arrivals fully
late → crisp "most are late" true (0.52 > 0.5), fuzzy truth μ_most(0.52) = 0.06 < 0.5.

### 6.1 SRQ3 on the revised rules: H3.1-H3.3 (D-034, UC-080)

Post hoc. H3a-H3c (Batch C, §6 and `srq3.py`) are unchanged, on their pinned rules. H31, H32
and H33 (paper "H3.1"-"H3.3", `evaluation/srq3_revised.py`) apply the same metrics, tests,
decision rules and greedy-determinism handling (D-031) to the revised language-model run
(Batch G, `llm.rules: revised`).

- **Questions** `eval/questions_llm_revised.jsonl` (`make questions-llm`, no data needed): all
  450 questions of `eval/questions_official.jsonl` in file order plus the two example questions
  of `eval/examples.jsonl`, unchanged (452; D-034 correction of 10 Dec 2026, UC-081: parity with
  Batch C, which answered all of eval/questions.jsonl). The manifest counts the questions per
  hub × buffer above the official minimum (30 each, from `eval/questions_official_manifest.json`).
- **Prompts** (`llm/prompts.py`, `runner._prompt_renderer(..., rules="revised")`): the official
  minimum T_cell of the change and the passenger's buffer m − T_cell ("not offered" if m <
  T_cell). `stats_only`: the same arrival statistics as Batch C; `n_connections` and
  `share_missed` over the usable offered pairs (T_pair ≤ m, §5.2) with slack against each
  pair's T_pair. `fuzzy_grounded`: the answer of the app's settings, every evidence-selected
  sentence with its truth, n and "holds over 95 % range lo–hi %" (§5.1), both bounds rounded
  to integer percent as in Batch G (the display format of UC-083 is not used in prompts).
- **Questions without a prompt.** A question whose revised prompt cannot be built
  (`NoDataError`) gets a record with `parse_status: no_prompt`; SRQ3 revised leaves it out of
  both conditions, so H32's paired comparison stays on the same questions, and reports the
  count per condition (`n_no_prompt`) and the excluded questions in each Result.
- **Checkers** recompute every claim with the settings that built the prompts:
  `srq3.checker_values` gives the connection slack of the usable offered pairs against T_pair
  under the official rule (the fixed minimum otherwise, as Batch C). The app's chatbot view
  uses the same function and shows only the Batch G answers.
- **Ablations**: the rows of H3a-H3c (delay breakpoints ±1, extended quantifiers, `crisp_late`
  for H33, each LLM temperature), appended after the existing rows of each setting.

## 7. Comparing the SRQ1 top-20 rankings (UC-050, D-030 proposed)

Rank the whole-period restricted summaries with finite v and Qc separately by each score.
Use segment, restriction, summarizer and quantifier in lexicographic order to decide
membership when scores tie at the cutoff. Take the union of the first 20 summaries under
each ranking. Within each list, give tied scores the average of their one-based positions.
Assign rank 21 to every summary present only in the other list. Compute Kendall τ-b of
the two rank vectors and a seeded permutation p-value by shuffling one vector across
the union. Report the overlap count, the 20th score in each list, and the number of
usable summaries with that score. If fewer than 20 summaries are available, report a
missing cutoff and a tie count of zero. Repeat for restrictions whose row share is at
least r1. The statistic is undefined if either rank vector is constant or if the union
contains fewer than two summaries.

The union and the assumption that listed items rank ahead of unlisted ones follow
[Fagin, Kumar & Sivakumar (2003), §3 global notation and §3.1 cases 2–4, pp. 139–140](https://www.biz.uiowa.edu/faculty/nstreet/Fagin03.pdf#page=6).
Their paper defines Kendall distances with penalties for pairs missing from a list.
The study computes τ-b on its own rank vectors using average ranks and a shared rank for
unlisted items. The cutoff counts show where multiple top-20 selections are possible.
