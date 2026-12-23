# Real-data runs (Nikhil, on the VM / UBELIX)

Agents finish `realdata: true` tickets on the synthetic fixture. The real runs happen here,
in batches, so no agent waits for downloads, big joins or GPUs. Run a batch whenever the
tickets in it are merged; tick the box and paste the one-line summary (or the PR/issue link
where you pasted the full output).

Each step is a `make` target that the named ticket must create (the target fails with a
clear message until the ticket is merged). `make realdata-status` prints which steps are
runnable.

## Batch A — data (after UC-010…UC-014 merge)

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | A1 download | `make data-download` | UC-010 | `data/MANIFEST.json`, 28 CSV + service points | UBELIX 4 Dec: Oct archive + 28 daily CSVs + service points (after #71) |
| [x] | A2 verify | `make data-verify` | UC-010 | `I3 pass` | I3 pass (`Verified data/MANIFEST.json`) |
| [x] | A3 ingest | `make data-ingest` | UC-011 | `data/interim/ist/*.parquet`, rows_in == rows_out | 67,310,514 rows from 28 CSVs; 7:28 on 16 CPUs (job 24513742) |
| [x] | A4 quality | `make data-quality` | UC-012 | `docs/data-quality.md` (commit it), `I5 pass/fail` | I5 PASS 3,565,177 / 3,810,367 punctual; docs/data-quality.md committed |
| [x] | A5 arrivals | `make data-arrivals` | UC-013 | `data/processed/arrivals.parquet` | done, 28:59 |
| [x] | A6 connections | `make data-connections` | UC-014 | `data/processed/connections.parquet` | done, 0:35; 1,235,794 measured connections (questions manifest) |
| [x] | A7 tests | `make test-realdata` | all | all realdata tests green | 1 passed (realdata marker), 545 deselected |

## Batch B — summaries and assistant (after UC-023, UC-024, UC-031…UC-033 merge)

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | B1 mine | `make mine` | UC-023 | `data/processed/summaries.parquet` | done, 1:16 |
| [x] | B2 questions | `make questions` | UC-033 | `eval/questions.jsonl` (commit it) | 540 questions (368 borderline) committed with manifest |

## Batch C — LLM on UBELIX (after UC-040 merge; UC-043 optional)

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | C1 submit | `sbatch slurm/run_llm.sbatch` | UC-040 | jobs for 2 conditions × 2 temps × 3 seeds | 12/12 tasks exit 0 on RTX 4090 (`job_gpu_preemptable`, arrays 24531958 + 24532429); 6,480 rows, 44 `invalid_json` (T=0.7); GPU smoke test passed; details in docs/llm.md |
| [x] | C2 collect | `make llm-collect` | UC-040 | `data/interim/llm/**.jsonl` synced to the VM | not needed: batch D runs on UBELIX, where the outputs already are |
| [ ] | C3 query tool | `sbatch slurm/run_llm.sbatch query_tool` | UC-043 | optional | skipped (stretch): `query_tool` is not in `llm.conditions` (config/study.yaml), and the script takes no condition argument |

## Batch D — evaluation (after UC-050…UC-054 merge)

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | D1 eval | `make eval` | UC-053 | `results/results.json`, `results/REPORT.md` | UBELIX 5 Dec, job 24566560, 39:00: I1–I5 pass; H1a–H3b supported, H3c inconclusive; `n_greedy_outputs_differing_across_seeds` 0 (D-031) |
| [x] | D2 ablations | `make ablations` | UC-054 | `results/tables/ablations.csv` | covered by D1 (`make eval` writes `ablations.csv`). Do not run `make ablations` after D1: it empties `ablations.csv` and overwrites `results.json` (#78) |
| [x] | D3 paper numbers | `make paper-numbers` | UC-070 | `paper/numbers.tex` | I6 pass; `numbers.tex` and `tables/data_filters.tex` written from the D1 results |
| [x] | D4 screenshots | `uv run streamlit run app/main.py --server.headless true --server.port 8599 --theme.base light --client.toolbarMode minimal &` then `uv run python app/screenshots.py --url http://localhost:8599 --chrome "/path/to/chrome"` (real data, no `-- --sample`) | UC-072 AC6 | `paper/figures/app_*.png` without the synthetic-data banner, incl. the chatbot view | 6 Dec, on this Mac with the UBELIX processed data and batch C outputs; question q0003 (Bern, IR35, evening peak, 4 min); no synthetic banner |

## Batch E — SRQ1 revision (D-032; after UC-075 merges)

Adds the post-hoc hypothesis H1.1 (`H11`). Run on the same machine and data as batch D
(`data/processed/` from batch A must exist; no download, no GPU). Keep a copy of the
batch D results first, so you can check that H1a–H3c did not change:
`cp -r results results_batchD` and `cp paper/numbers.tex results_batchD/numbers.tex`
(never put a copy inside `paper/`: I6 rejects numbers there outside `numbers.tex`).

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | E1 eval | `make eval` (full run, so `results.json` keeps every hypothesis) | UC-075 | `results/results.json` with `H11`, `results/tables/srq1_h11_summaries.csv`, `srq1_h11_runtime.csv`, H11 rows in `ablations.csv` | UBELIX 9 Dec, job 24755616, 59:39 at `8a072a2`; H1a–H3c and I1–I5 unchanged vs batch D, 44 old ablation rows unchanged (+10 H11); H11 0.742 (16,817 / 22,662), CI [0.717, 0.767], supported |
| [x] | E2 paper numbers | `make paper-numbers` | UC-075 | `paper/numbers.tex` with the `\Honeone…` macros | UBELIX 9 Dec, job 24755616, 0:02; 131 macros, I6 pass; H1a–H3c unchanged; H11 0.742, CI [0.717, 0.767], supported. First attempt (job 24749457) failed I6 because the batch D backup of `numbers.tex` had been put in `paper/`; keep that backup in `results_batchD/` |

Do not run `make ablations` after E1: it empties `ablations.csv` and overwrites
`results.json` (#78). E1 must leave every entry H1a–H3c of `results.json` unchanged
(compare with `results_batchD/results.json`).

## Batch F — SRQ2 official transfer times (D-033; after UC-076 merges, and after batch E is merged)

Adds the post-hoc hypotheses H2.1 (`H21`) and H2.2 (`H22`). Same machine and data as batch E
(`data/interim/ist` from A3 and `data/processed/` from A5/A6 must exist; no GPU). Back up the
batch E results first: `cp -r results results_batchE` and
`cp paper/numbers.tex results_batchE/numbers.tex` (**never put a backup inside `paper/`**:
I6 rejects numbers there outside `numbers.tex`).

F1 streams the 3.7 GB FPLAN once (minutes of CPU): run F1–F4 in one Slurm job like
`slurm/realdata_E.sbatch` (steps `make data-transfer-times`, `make questions-official`,
`make eval`, `make paper-numbers`), not on the login node. If the cluster cannot reach
opentransportdata.swiss, F1 stops and prints the URL: download the zip on another machine,
copy it to UBELIX and run
`make data-transfer-times HRDF_ZIP=/path/to/OeV_Sammlung_CH_HRDF_5_40_41_2026_20260929_215538.zip`
(its SHA-256 must equal the pinned one).

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | F0 backup | `cp -r results results_batchE && cp paper/numbers.tex results_batchE/numbers.tex` | — | batch E results kept outside `paper/` | UBELIX 9/10 Dec, before the pull to `0fe84fa`: `results_batchE/` = batch E results (`8a072a2`) + `numbers.tex`, outside `paper/` |
| [x] | F1 transfer times | `make data-transfer-times` | UC-076 | `data/raw/hrdf/OeV_…_215538.zip` (read-only, in MANIFEST), `data/processed/transfer_times.json`, `hrdf_hub_trips.parquet`, `hub_journeys.parquet`, `hub_journeys_log.json`; the last line prints the SJYID match of hub arrivals and "applied" / "partly applied" | UBELIX job 24766920, 1:43, 0.7 GB: HRDF zip downloaded and pinned (I3 pass); SJYID match of hub arrivals 85,552 / 91,596 = 93.4 % → "partly applied" (Zürich HB 91.1 %, Bern 96.7 %, Olten 94.1 %); FPLAN 2,429,850 trips, 31,049 stop at a hub, 0 Takt skipped |
| [x] | F2 questions | `make questions-official` | UC-076 | `eval/questions_official.jsonl` + `eval/questions_official_manifest.json` (commit both); margins = T_cell + b | same job, 0:27: 450 questions (3 hubs × 6 bands × 5 groups × 5 buffers), 272 borderline, 2,319 eligible segments; margins Zürich HB 7–12, Bern 6–11, Olten 5–10; committed with its manifest |
| [x] | F3 eval | `make eval` (full run) | UC-076 | `results.json` with `H21`, `H22`; tables `srq2_official_cells`, `srq2_official_sensitivity`, `srq2_official_pairs` | same job, 1:18:59, 4.0 GB, at `0fe84fa`: I1–I5 pass; H21 0.513 (231 / 450), CI [0.467, 0.559], supported; H22 +0.339 (b ≤ 1: 0.706, b ≥ 3: 0.367), p = 1.5e-10, supported; H11 (cr1_t) 0.880 (19,952 / 22,662), CI [0.864, 0.895], supported; registered Wilson hull 0.742, supported |
| [x] | F4 paper numbers | `make paper-numbers` | UC-076 | `paper/numbers.tex` with the `\Htwoone…`, `\Htwotwo…` macros; I6 pass | same job, 0:01: 176 macros, I6 pass |
| [x] | F5 unchanged check | script below | UC-076 / UC-078 | **H11 and its ablation rows change** (D-032 R2: CR1 with t, UC-077); no changed hypothesis among H1a–H3c (incl. H2a, H2b); invariants and every non-H11 ablation row equal batch E | H1a–H3c (incl. H2a 0.417, H2b +0.119) unchanged; invariants and invariant details unchanged; 44 non-H11 ablation rows unchanged; H11 0.742 → 0.880 and its 11 ablation rows (incl. new `evidence_interval = wilson_hull`) changed as expected (D-032 R2) |
| [x] | F5b Bern operators | script below | UC-078 | SJYID match rate per operator at Bern (RBS, BLS, SBB) next to the per-hub rates, and the share of Bern pairs whose minimum comes from the RBS→RBS operator rule (`srq2_official_pairs`, measures `match_rate` and `operator_rule_share`); paste both into the summary | Bern arrivals matched: RBS 100 % (7,156), BLS 99.3 % (14,818), SBB 86.2 % (5,838), SOB 94.2 %, TPF 96.4 %; RBS→RBS operator rule sets the minimum of 27,669 / 332,387 Bern pairs = 8.3 % |
| [ ] | F6 screenshots | as D4 (real data, no `-- --sample`) | UC-072 / UC-076 / UC-078 | retake `paper/figures/app_form.png`, `app_answer.png`, `app_official.png` and `app_chatbot.png`: they must show the official transfer rule (minimum next to the slider, rule label in each view) and the evidence rule (answer view: the H1.1 note under "Why" and each extra sentence's evidence range) | |

F5:

```sh
python3 - <<'PY'
import csv, json
old = json.load(open("results_batchE/results.json"))
new = json.load(open("results/results.json"))
keys = ["H1a", "H1b", "H1c", "H2a", "H2b", "H3a", "H3b", "H3c"]  # must not change
print("changed hypotheses:", [k for k in keys if old["hypotheses"][k] != new["hypotheses"][k]])
print("H11 (expected to change, D-032 R2):", old["hypotheses"]["H11"]["point"], "->",
      new["hypotheses"]["H11"]["point"])
print("invariants equal:", old["invariants"] == new["invariants"])
rows = lambda p: [r for r in csv.DictReader(open(p)) if r["hypothesis"] != "H11"]
same = rows("results_batchE/tables/ablations.csv") == rows("results/tables/ablations.csv")
print("non-H11 ablation rows equal:", same)
PY
```

F5b:

```sh
python3 - <<'PY'
import csv
rows = list(csv.DictReader(open("results/tables/srq2_official_pairs.csv")))
for r in rows:
    if r["measure"] == "hub_summary":
        print(r["hub"], "arrivals", r["arrival_match_rate"], "departures", r["departure_match_rate"])
for r in rows:
    if r["measure"] == "match_rate" and r["hub"] == "Bern":
        print("Bern", r["operator"], r["side"], r["n_matched"], "/", r["n"], "=", r["match_rate"])
    if r["measure"] == "operator_rule_share":
        print(r["hub"], r["operator"], r["n_rule"], "/", r["n_pairs"], "=", r["share"])
PY
```

Do not run `make ablations` after F3: it empties `ablations.csv` and overwrites
`results.json` (#78). F3 must leave every entry H1a–H3c of `results.json` unchanged; H11 and
its ablation rows change by design (D-032 R2, UC-077).

## Batch G — everything on the revised rules (D-034; after UC-080 merges, and after batch F is merged)

Adds H3.1–H3.3 (`H31`–`H33`) and changes I4's scope (D-034). Same machine and data as batch F
(`data/processed/` incl. `transfer_times.json` and `hub_journeys.parquet` from F1 must exist).
G2 needs the GPU partition; G3–G5 run on CPU. Back up the batch F results first (**never
inside `paper/`**).

*First attempt, 10 Dec 2026 (stopped):* at `97ca04e` the revised question set had 122
questions (120 sampled + 2 examples). G0 and G1 passed; G2 ran as job 24823008 (12 tasks
exit 0, 1,464 rows, 0 `no_prompt`). G3–G5 (job 24828401) was **cancelled during `make eval`
and no output was opened**: the question set was corrected to the full official set (D-034
correction, UC-081). The 122 answered questions keep byte-identical records and stay done; the
rerun of G2 only adds the other 330. `results/` may hold partial output of job 24828401:
restore it from `results_batchF/` (G0) before G3.

*Rerun, 10 Dec 2026 (done):* on UBELIX at `f778592` (main with #94); the untracked
`slurm/realdata_G.sbatch` (identical to the committed one) was removed before the pull. G8 is
left to Nikhil; the evidence-range display issue noted in G7 must be fixed first.

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | G0 backup | if `results_batchF/` does **not** exist: `cp -r results results_batchF && cp paper/numbers.tex results_batchF/numbers.tex`. If it exists (first attempt, 10 Dec), **never overwrite it**: keep it and restore `results/` from it before G3: `rm -rf results && cp -r results_batchF results && rm results/numbers.tex && cp results_batchF/numbers.tex paper/numbers.tex` | — | batch F results kept outside `paper/`; `results/` = batch F again (no partial output of job 24828401) | `results_batchF/` existed (first attempt) and was kept as is; `results/` and `paper/numbers.tex` restored from it, `diff -rq` clean except `numbers.tex` (moved to `paper/`); the partial output of 24828401 was never opened |
| [x] | G1 questions | `make questions-llm`, then `git status --short eval/` | UC-080 / UC-081 | `eval/questions_llm_revised.jsonl` + `_manifest.json` reproduced byte for byte (committed in UC-081; no data needed): 452 questions = all 450 of `eval/questions_official.jsonl` + `example_main`, `example_flag` | 452 questions and manifest reproduced byte for byte (sha256 equal, `git status` clean) |
| [x] | G2 LLM run | staging check below, then `sbatch --partition=gpu-invest --qos=job_gpu_preemptable --requeue --array=0-11%4 slurm/run_llm_revised.sbatch` | UC-080 / UC-081 | `data/interim/llm_revised/**.jsonl`: 12 tasks exit 0; 12 files × 452 question IDs (the 122 of the first attempt are kept, 330 added); count rows per `parse_status` (`json`, `invalid_json`, `free_text`, `empty`, `no_prompt` per condition) | staging check passed. Job 24829599 on `gpu-invest` / `job_gpu_preemptable`, `--requeue`, `--array=0-11%4` (not `%2` on `job_gratis`: gratis was blocked on `QOSGrpGRES` with 414 jobs pending, job 24822960 cancelled before start; same RTX 4090s, requeue + per-question resume). 12 tasks exit 0, 14:40–22:00 each, no requeue. The first 122 rows of every file byte-identical to before the rerun (prefix sha256), 3,960 rows added; 12 files × 452 IDs, all `rules: revised`. stats_only 2,677 `json` / 35 `invalid_json`, fuzzy_grounded 2,693 / 19 (all invalid at T = 0.7), 0 `no_prompt`; T = 0 seeds identical for 452 / 452 in both conditions; new rows 2.63 s per answer on average (median 2.56, max 7.82) |
| [x] | G3–G5 eval, examples, numbers | `sbatch slurm/realdata_G.sbatch`: one Slurm job, in this order: `make eval`, `make example-answers`, `make paper-numbers` (first attempt: job 24828401, cancelled during `make eval`, no output opened) | UC-080 / UC-079 | `results.json` with `H31`–`H33`, I4 on the new scope; `results/tables/example_answers.json` matching these results; `paper/numbers.tex`, I6 pass. Since UC-079 `make paper-numbers` fails without real example answers that match the current results | job 24830921 (epyc2), COMPLETED in 1:00:48: `make eval` 1:00:15, 4.4 GB; `make example-answers` 0:19, 3.2 GB (`sample: false`); `make paper-numbers` 0:13, 0.2 GB, 376 macros, 7 tables, I6 pass, H2.1 figure written |
| [x] | G6 unchanged check | script below | UC-080 | H1a–H3c, H11, H21, H22, I1–I3, I5 and all their ablation rows equal batch F; I4 changes (new scope, D-034); H31–H33 and their ablation rows are new | no unexpected difference: changed hypotheses `[]`; I1–I3, I5 pass with equal details; 55 / 55 earlier ablation rows equal; I4 pass on the new scope (452 answers = 450 questions + 2 / 2 examples, 1,808 sentences, 81 with a vocabulary gap, 0 failed; batch F 540 / 2,160 / 42); H31–H33 and 16 ablation rows new; `sample: false`, `git_sha` `f778592` |
| [x] | G7 report | `results/tables/example_answers.json`; script below | UC-080 | the example answers (badge, official-view verdict, "not offered" flag, every sentence with its range) for `example_main` and `example_flag`, and the chatbot answers of both at temperature 0 (both conditions); H31–H33 point, CI / p, verdict, `n_no_prompt`, excluded questions | H31 0.713 (803 / 1,127) [0.685, 0.738] supported (H3a 0.650); H32 −0.579, p = 7.7e-36, supported (H3b −0.500); H33 0.047 (111 / 2,366) [0.039, 0.056] inconclusive (H3c 0.042); `n_no_prompt` 0, 0 questions excluded; no H31–H33 ablation changes a verdict. Unverifiable share: stats_only 0.773, fuzzy_grounded 0.759 (batch C 0.810, 0.791). `example_main`: At risk, official view Safe, not below the 6-min minimum; `example_flag`: Risky, official view Safe, below the minimum, "not offered" note shown. T = 0 chatbot: `example_main` fuzzy_grounded 1 of 3 claims verifiable (true, crisp agrees; 2 causal), stats_only 0 of 4; `example_flag` 0 of 2 and 0 of 3. Evidence ranges below 1 % are shown as "range 1–1 %": fix before G8 (separate ticket) |
| [ ] | G8 screenshots | as D4 (real data) | UC-078 / UC-080 | `paper/figures/app_*.png` (Nikhil): the 7-min example for `app_answer.png` / `app_official.png`, the 4-min one where the flag is shown, the chatbot view with the Batch G label | |

G2, before `sbatch` (stop and stage the model if this fails; do not submit). The check asks
for the same files the staging in docs/llm.md downloads (`allow_patterns`); without them it
also asks for LICENSE, `.gitattributes` and evaluation files that are never staged and fails
although the model is complete (found on the first attempt, 10 Dec):

```sh
export HF_HOME="$PWD/data/interim/hf-cache"
uv run --locked --offline --extra llm python - <<'PY'
import yaml
from huggingface_hub import snapshot_download
from urban_computing.llm.runner import STUDY_CONFIG, model_revision
s = yaml.safe_load(STUDY_CONFIG.read_text(encoding="utf-8"))["llm"]
path = snapshot_download(s["model_id"], revision=model_revision(s), local_files_only=True,
                         allow_patterns=["*.json", "*.jinja", "*.safetensors"])
print("staged:", path)
PY
```

G2 runs on the preemptable QoS (`gpu-invest`, `job_gpu_preemptable`, `--requeue`,
`--array=0-11%4`), as Batch C did: on the first attempt the free pool (`job_gratis`, the
default of `slurm/run_llm_revised.sbatch`, at most 2 tasks at a time) was blocked on
`QOSGrpGRES` with 414 jobs pending (job 24822960, cancelled before any task started). Same
GPU type (RTX 4090); a preempted task is requeued and resumes per question. If a task fails or
is not requeued, resubmit only its indices (`--array=<i,…>`).

If it raises (not in the cache), run the staging commands of docs/llm.md ("Run the study")
first, then repeat the check. After the array: per-file row counts and `parse_status`:

```sh
python3 - <<'PY'
import json, pathlib, collections
c = collections.Counter()
for p in sorted(pathlib.Path("data/interim/llm_revised").rglob("*.jsonl")):
    rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    print(p.relative_to("data/interim/llm_revised"), len(rows))
    c.update((p.parts[3], r["parse_status"]) for r in rows)
print(dict(c))
PY
```

G6:

```sh
python3 - <<'PY'
import csv, json
old = json.load(open("results_batchF/results.json"))
new = json.load(open("results/results.json"))
keys = ["H1a", "H1b", "H1c", "H2a", "H2b", "H3a", "H3b", "H3c", "H11", "H21", "H22"]
print("changed hypotheses:", [k for k in keys if old["hypotheses"][k] != new["hypotheses"][k]])
print("invariants:", {k: (old["invariants"].get(k), v) for k, v in new["invariants"].items()})
print("I1-I3, I5 details equal:", all(old["invariant_details"].get(k) == new["invariant_details"].get(k)
      for k in ("I1", "I2", "I3", "I5")))
new_hyps = ("H31", "H32", "H33")
rows = lambda p: [r for r in csv.DictReader(open(p)) if r["hypothesis"] not in new_hyps]
print("old ablation rows equal:", rows("results_batchF/tables/ablations.csv") == rows("results/tables/ablations.csv"))
for k in new_hyps:
    h = new["hypotheses"][k]
    print(k, h["point"], h.get("ci_low"), h.get("ci_high"), h.get("p"), h["verdict"],
          h["details"].get("n_no_prompt"), h["details"].get("n_questions_excluded_no_prompt"))
PY
```

G7 (chatbot answers of the examples at temperature 0):

```sh
python3 - <<'PY'
import json, pathlib
for p in sorted(pathlib.Path("data/interim/llm_revised").glob("*/*/0.0/1.jsonl")):
    for r in map(json.loads, p.read_text().splitlines()):
        if r["question_id"] in ("example_main", "example_flag"):
            print(p.parts[3], r["question_id"], r["parse_status"], r["raw_output"])
PY
```

Do not run `make ablations` after G3: it empties `ablations.csv` and overwrites
`results.json` (#78).

## Batch H — planned tracks of hub journeys (UC-086, D-035 proposed; after batch F)

App-only input for the "Exact trip" view; no hypothesis, result or paper number changes.
Needs `data/processed/hub_journeys.parquet` (F1) and the pinned HRDF zip in `data/raw/hrdf/`.
Streams the 1.6 GB `GLEISE_LV95` once (under a minute): run it as a Slurm job, not on the
login node.

*Pre-merge run, 11 Dec 2026:* on UBELIX at `88b6531` with the branch code from a separate
directory (`PYTHONPATH=$HOME/uc-086-run/src`, script and sbatch copied there), output written
to `data/processed/` of the checkout; the checkout's tracked files were not changed. Re-running
after the merge with `sbatch slurm/hub_tracks.sbatch` must give the same bytes.

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | H1 tracks | `sbatch slurm/hub_tracks.sbatch` (= `make data-hub-tracks`) | UC-086 | `data/processed/hub_tracks.parquet` + `hub_tracks_log.json`; Bern on 6 Oct 2026: S52 016223 / 000033 track 13, sectors D-F; IC1 000707 / 000011 track 8; IC81 000809 / 000011 0756 track 2, 0802 track 2; IC81 without a track from 20 Oct | jobs 24883287 and 24883300 (epyc2, 4 CPUs, 16G), COMPLETED in 0:50 and 0:40 (script 0:33 and 0:29, 0.4 GB); identical parquet bytes (sha256 `9b7f5948…`). 36,349,370 GLEISE lines read, 59,289 hub assignment lines, 102 references defined; 115,255 rows (Zürich HB 50,611, Bern 42,922, Olten 21,722; 2.1 % with a time column). Matched journeys with a track: Zürich HB 50,591 / 50,609 (0.9996), Bern 41,708 / 41,708, Olten 21,722 / 21,722; 18 matched Zürich HB journeys without a GLEISE row on their day; 0 rows without definition, 0 ambiguous, 0 days with timed and untimed rows. Bern checks all reproduced (IC81 last day with a track 18 Oct = last matched day) |

## Batch I — slack grace, post hoc (UC-095, D-038; after batch G)

"Missed" with one minute of grace measured on the real data: five tables in
`results/tables/slack_grace_*.csv`, then the paper macros, table and figure. Needs
`data/processed/connections.parquet`, `transfer_times.json`, `hub_journeys.parquet` and
`hub_journeys_log.json` (batch F). `make slack-grace` does not touch `results.json`; the next
full `make eval` writes the same tables. About 15 s on a laptop.

*Pre-merge run, 11 Dec 2026:* on Nikhil's laptop at the branch head, with the October data
symlinked from the main checkout. `make paper-numbers` there stops on the older local
`results.json` (10 Dec, before batch G: H3.1–H3.3, revised SRQ3 tables, example answers); the
slack-grace macros themselves are complete. Run I2 after a batch-G `make eval`.

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | I1 tables | `make slack-grace` | UC-095 | 5 CSVs; 896,795 change days, 7.3 % short, 30 / 51 / 73 / 82 % of them < 0.5 / 1 / 2 / 3 min short; 34,588 patterns, risky 13 % → 5.8 % (cancelled left out 9.4 % → 1.8 %), 0 stricter | laptop, 11 Dec 2026: as expected, 12 s |
| [x] | I2 paper | `make paper-numbers` | UC-095 | `paper/numbers.tex` with `\SlackGrace…`, `paper/tables/slack_grace.tex`, `paper/figures/slack_grace.pdf`; I6 pass | laptop, 12 Dec 2026, on the UBELIX batch-G `results.json` (10 Dec, 18:31) and `quality.json`: 415 macros, I6 pass, both figures drawn; the paper compiles (23 pages) |

## Batch J — the Exact trip's 13-week window (UC-099, D-040; app only)

The app's own history: 13 weeks ending on the newest published day (on 12 Dec 2026:
12 Sep – 11 Dec), under `data/app/` with its own manifest; the study's October data and every
result stay unchanged. Months with an archive (Sep, Oct, Nov) come from the monthly archives
(fetched in parallel), the current month day by day from the catalogue's daily files. Ingest
and arrivals run one day per process (`WORKERS` = `SLURM_CPUS_PER_TASK`; same output as one
worker, tested), connections in DuckDB on all cores.

```bash
sbatch slurm/app_data.sbatch                 # J1 + J2 on one epyc2 node, 64 CPUs, 240 GB
# if compute nodes cannot reach the portal: on the login node first
make app-config && uv run python scripts/download_data.py --data-dir data/app --workers 4 \
  --period $(uv run python scripts/app_config.py --print-period)
# then copy data/app/study.yaml and data/app/processed/ to the laptop (rsync)
```

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | J1 app data | `sbatch slurm/app_data.sbatch` (= `make app-data`) | UC-099 | `data/app/study.yaml`, `data/app/MANIFEST.json`, `data/app/processed/{arrivals,connections,hub_journeys,hrdf_hub_trips,hub_tracks}.parquet` + `transfer_times.json` for the 91 days | laptop, 12 Dec 2026, `make app-data WORKERS=8`, 37 min: 12 Sep – 11 Dec (91 days, Sep–Nov from the archives, 1–11 Dec daily files), 218,757,943 rows ingested; 12,732,172 arrivals; 4,053,693 connections; SJYID match 95.4 %; hub tracks coverage ≥ 99.98 %. The pinned atlas link was 404; the atlas came from the catalogue (`service-point-v2`), recorded in the manifest |
| [x] | J2 smoke | `uv run python scripts/app_smoke.py` | UC-099 | the period; Wed 16 Dec and Sat 19 Dec Bern Bümpliz Nord → Zürich HB with verdicts (the Saturday ones no longer "only N weekend days") | laptop, 12 Dec 2026, on the 2027 timetable: Wed 16 Dec 6 connections, all Safe; Sat 19 Dec 6 connections, the 4 S52 > IR16 / IR35 Safe, the 2 S5 > IC81 (07:46, 08:46) no verdict, "only 6 weekend days of history" |

### Nightly update (UC-101; laptop cron)

`scripts/app_update.py` takes the newest timetable release (rebuilds
data/app/processed/planned/ when it is newer) and adds every newly published day to the app
window (needs J1's data/app/ incl. raw/service-points on the laptop). Crontab line, 03:17
every night, log in data/app/cron.log:

```
17 3 * * * cd <repo worktree> && <path to uv> run python scripts/app_update.py >> data/app/cron.log 2>&1
```

*Check, 12 Dec 2026:* `--dry-run` and a real run: timetable 2027 (release of 11 Dec) is the
newest, no day after 11 Dec published yet, exit 0. The one-day path (`add_day`) on 11 Dec,
which is already in the window, gives the same rows as the full build (arrivals 146,497,
connections 47,205, HRDF hub trips 4,427, hub journeys 4,435), 46 s.

On macOS, cron needs Full Disk Access (System Settings → Privacy & Security → Full Disk
Access → add /usr/sbin/cron) to read a repository under ~/Documents.

## Batch K — the study on 13 weeks (UC-103, D-041; after batch G and J)

The study's own data, questions, language-model runs and evaluation on 12 Sep – 11 Dec 2026
(91 days); hypotheses, rules and seeds unchanged. The batch-G October results stay as the
pre-registered check (`results_october/`, the paper's `tables/october_check.tex`). On UBELIX,
as one chain of Slurm jobs; each job fits the free QoS (11,520 running CPU-minutes per user).

```bash
# K0 backup (login node; never overwrite an existing results_october/ or data/october/)
cp -r results results_october && cp paper/numbers.tex results_october/numbers.tex
mkdir -p data/october/interim && mv data/processed data/october/processed
mv data/interim/llm data/interim/llm_revised data/october/interim/   # the runner resumes per question id
cp data/MANIFEST.json data/october/ && cp -r eval data/october/eval
mkdir -p data/processed && git checkout -- data/processed/.gitkeep
# K1 code, K2 download (login node: compute nodes may not reach the portal)
git checkout uc-103-study-13-weeks && make data-download
# K3 -> K4 (both Apertus runs, 24 GPU tasks) -> K5, chained (HF_HOME exported for K4)
export HF_HOME="$PWD/data/interim/hf-cache"
K3=$(sbatch --parsable slurm/realdata_K.sbatch)
KA=$(sbatch --parsable --dependency=afterok:$K3 --partition=gpu-invest --qos=job_gpu_preemptable \
     --requeue --array=0-11%12 slurm/run_llm.sbatch --rules preregistered)
KB=$(sbatch --parsable --dependency=afterok:$K3 --partition=gpu-invest --qos=job_gpu_preemptable \
     --requeue --array=0-11%12 slurm/run_llm_revised.sbatch)
sbatch --dependency=afterok:$KA:$KB slurm/realdata_K_eval.sbatch
```

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | K0 backup | above | UC-103 | `results_october/` (batch G, git `f778592`), `data/october/{processed,interim/llm,interim/llm_revised,MANIFEST.json,eval}` | UBELIX, 12 Dec 2026 |
| [x] | K2 download | `make data-download` | UC-103 | Sep and Nov archives, 1–11 Dec daily files; `data/MANIFEST.json` | UBELIX login node, 12 Dec 2026: under 2 min for the new files, about 57 GB raw in all |
| [x] | K3 data + questions | `sbatch slurm/realdata_K.sbatch` | UC-103 | I3 pass; arrivals, connections (laptop app build of the same days: 4,053,693, SJYID match 95.4 %), quality, transfer times, hub tracks, summaries; `eval/questions*.jsonl` + manifests (540 / 450 / 452) to commit; `docs/data-quality.md` to commit | job 24944113, 12 Dec 2026, 15 min: I3 pass, I5 pass (11,737,921 of 12,572,673 arrivals punctual), SJYID match 95.4 % (283,163 of 296,745 hub arrivals), hub tracks 99.98–99.99 %; questions 540 / 450 / 452 |
| [x] | K4 LLM | the two arrays above | UC-103 | `data/interim/llm/` and `data/interim/llm_revised/`: 12 files each, rows per `parse_status` | arrays 24944114 (preregistered, 19:46–22:04) and 24944115 (revised, 21:48–00:04), 24 tasks exit 0, 29–52 min each. Pre-registered: 540 rows per file, invalid JSON 0 at temperature 0.0 and 0–19 at 0.7. Revised: 452 rows per file, invalid JSON 0–1 at 0.0 and 0–14 at 0.7 |
| [x] | K5 eval, examples, numbers | `sbatch slurm/realdata_K_eval.sbatch` | UC-103 | `results.json` (I1–I5 pass), example answers, `paper/numbers.tex` with the October check, I6 pass | job 24944116, 13 Dec 2026, 3 h 48 min (eval 3 h 46 min): I1–I5 pass, I6 pass, 448 macros, 9 tables; 13 of 14 verdicts as in October, H2b supported → not supported (+0.07, p = 0.145; October +0.12, p = 0.015) |
| [x] | K6 back | rsync `results/`, `results_october/`, `paper/numbers.tex`, `paper/tables/`, `paper/figures/`, `eval/questions*`, `docs/data-quality.md`, `data/interim/llm_revised/fuzzy_grounded/` to the laptop | UC-103 | the paper compiles; the app's chatbot page shows the 13-week answers | laptop, 13 Dec 2026; the four tests that pinned the October question files updated (UC-103) |

## Batch L — H2.1 / H2.2 on the change rule (UC-109, D-045; after batch K)

Post hoc: H2.1 and H2.2 asked again on the rule the app uses (crisp official minimum vs the
fuzzy `change_missed` between the official minimum and the planned change time), per change
pattern, on batch K's 13-week data. H21 / H22 (D-033) and every other result stay as
reported. L1 alone takes minutes and writes only `results/tables/srq2_change_*.csv` and
`results/srq2_change.json`; L2–L4 repeat K5 so that `results.json` and `paper/numbers.tex`
carry H21c / H22c (strict export needs every hypothesis).

```bash
# on UBELIX, in the batch K checkout (keep batch K's uncommitted eval/questions* files)
git fetch && git checkout uc-109-connection-rule   # or main once UC-109 is merged
sbatch slurm/realdata_L.sbatch
```

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [x] | L0 preview, October | `make srq2-change` on the October processed data (laptop) | UC-109 | H21c, H22c on 28 days | laptop, 14 Dec 2026, 24 s: 33,921 patterns; H21c 0.184 (CI 0.179–0.188, supported by the rule); H22c +0.596, p < 0.001 |
| [x] | L1 change rule | `make srq2-change` | UC-109 | `results/tables/srq2_change_{patterns,sensitivity,sweep}.csv`, `results/srq2_change.json` | UBELIX job 25032849, 14 Dec 2026, 230 s, branch code in a separate directory on batch K's `data/processed` (equivalent script, results.json untouched): 65,507 patterns; H21c 0.170 (CI 0.167–0.173) → supported; H22c +0.605, p < 0.001 → supported; sweep H21c 0.14–0.20, H22c +0.29 – +0.69 |
| [x] | L2–L4 eval, examples, numbers | `sbatch slurm/realdata_L.sbatch` | UC-109 | `results.json` with H21c / H22c (I1–I5 pass), `paper/numbers.tex` (I6 pass), `tables/h21c_{flips,spare}.tex` | UBELIX job 25032907, 14 Dec 2026, 2 h 05 min (L2 eval 2 h 01 min), commit 8a2c20b in a separate worktree on batch K's data (batch K checkout untouched); L4 repeated on 4ce565d for the `\ChangeRule…` macros. I1–I6 pass. The 14 pre-registered verdicts as in batch K (H2b not supported; H33, H3c inconclusive; all others supported). H21c 0.170 (CI 0.167–0.173) → supported, 11,145 of 65,507 patterns flip (10,128 fuzzy more lenient, 1,017 more cautious); H22c 0.636 − 0.032 = +0.605, p < 0.001 → supported. Crisp risky 10 %, fuzzy risky 2.2 %; Bern flip rate 75 % at b = 0 to 1.9 % at b ≥ 6 |
| [x] | L5 revised rule (w = 1) | `uv run python -m urban_computing.evaluation.srq2_change --out results_w1/tables` | UC-109 | `results_w1/srq2_change.json`, `results_w1/tables/srq2_change_{patterns,sensitivity,sweep,cutpoints}.csv` | UBELIX job 25055080, 14 Dec 2026, 1 min 50 s, D-045 as revised (centred soft edge, w = 1), batch K data, results.json untouched: 65,507 patterns; H21c 0.042 (CI 0.040–0.043) → inconclusive; H22c +0.123, p < 0.001 → supported; w sweep 0.021 / 0.042 / 0.117; train view vs fuzzy 33.4 % (b ≤ 1: 68.4 %, b ≥ 3: 25.7 %). L1–L4 above are the first version of D-045 (superseded). |

## Batch M — final report numbers (UC-110; after batch L)

L2–L4 ran on the first version of D-045, and L5 (the revised rule) wrote only
`results_w1/`, so `results.json` and `paper/numbers.tex` do not yet carry the revised H21c /
H22c and the train-view comparison (`\ChangeRuleTrain…`) that the report quotes. Repeat
batch L on the report branch; nothing else changes.

```bash
# on UBELIX, in the batch K checkout (keep batch K's uncommitted eval/questions* files)
git fetch && git checkout uc-110-final-report   # or main once UC-109 and UC-110 are merged
sbatch slurm/realdata_L.sbatch                  # L1 srq2-change, L2 eval, L3 examples, L4 numbers
# back on the laptop: rsync results/, paper/numbers.tex, paper/tables/, paper/figures/
cd paper && tectonic main.tex                   # the red sample banner must be gone
```

| ✓ | Step | Command | Ticket | Expected output | Summary |
|---|---|---|---|---|---|
| [ ] | M1–M4 | `sbatch slurm/realdata_L.sbatch` on `uc-110-final-report` | UC-110 | `results.json` with H21c 0.042 / H22c +0.123 (as L5), I1–I6 pass, `paper/numbers.tex`, `paper/figures/report_{termsets,results}.pdf` | |
| [ ] | M5 back | rsync as K6 | UC-110 | the report compiles without the sample banner, body ≤ 8 pages | |

## Rules

- Never edit `data/raw/`. If a step fails because of the data, open an issue with the
  error and the ticket id; do not patch files by hand.
- Paste only summaries here (counts, pass/fail). Do not paste data rows.
- After A4 and B2, commit the generated docs file / question set in a PR titled
  `realdata: batch A` / `realdata: batch B`.
