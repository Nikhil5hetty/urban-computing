# UC-040 Apertus runs on UBELIX

The configured model is `swiss-ai/Apertus-8B-Instruct-2509`. Staging and inference use
the full commit hash from `llm.model_revision` when set in `config/study.yaml`. The
checked-in config explicitly pins `b946d40447b2b597999b9c86d44bee0b452c919f`.
Inference loads the weights and tokenizer at the resolved revision and records it in each row.
[Swiss AI model revision](https://huggingface.co/swiss-ai/Apertus-8B-Instruct-2509/tree/b946d40447b2b597999b9c86d44bee0b452c919f).

## Review scope exception

The owner's PR #62 review explicitly requests the `config/study.yaml` revision pin
as an exception to UC-040's original `touches:` list. This records the existing model
snapshot in the study config, as required by the ticket, without changing it. Staging,
inference and output metadata all use the shared revision resolver.

## Prompt evidence

- `stats_only` uses uncancelled, measured arrivals in the question's segment. It supplies
  their count, mean, median, and linearly interpolated 90th percentile delay in minutes,
  plus the share at or above the configured 3-minute threshold. It also supplies the
  count of known connections and the share with personal slack below zero. Personal slack
  uses the existing margin calculation in [methods §5](methods.md#5-assistant-decision-rule-uc-031).
  Cancelled departures count as missed, and unknown gaps are excluded. An empty
  denominator yields a count of zero and null for the associated statistics.
- `fuzzy_grounded` uses the assistant's decision and explanation sentences with their
  truth and observation counts. It includes the fallback note when the decision uses
  arrival delays. A measured-share explanation can fall between the available quantifiers,
  so the prompt allows an empty claims list when the evidence supports no claim in the
  requested vocabulary.

Both prompts ask for up to three sentences and one JSON entry per quantified claim,
followed by the same answer as plain text. UC-041 parses both representations for audit.

## Run the study

On UBELIX, place the UC-033 question file at `eval/questions.jsonl` and the processed
tables at `data/processed/{arrivals,connections}.parquet`. The runner needs either the
local atlas export at `data/raw/service-points/actual-date-swiss-service-point.csv` or
resolved `connections.hub_stop_ids` in the study config.

From the root of the UBELIX checkout, prepare the Python environment and stage the
model on storage visible to the GPU nodes. The cache holds roughly 16 GB of model files.

```bash
uv sync --locked --extra llm --extra dev
export HF_HOME="$PWD/data/interim/hf-cache"
uv run --locked --extra llm python - <<'PY'
import yaml
from huggingface_hub import snapshot_download

from urban_computing.llm.runner import STUDY_CONFIG, model_revision

settings = yaml.safe_load(STUDY_CONFIG.read_text(encoding="utf-8"))["llm"]
snapshot_download(
    settings["model_id"],
    revision=model_revision(settings),
    allow_patterns=["*.json", "*.jinja", "*.safetensors"],
)
PY
sbatch slurm/run_llm.sbatch
```

The job array uses one RTX 4090 per task, with up to two concurrent tasks. It indexes the
configured product of two conditions, temperatures 0.0 and 0.7, and three seeds. Keep
`uv` on the job's PATH. The prebuilt PyTorch wheel supplies its CUDA libraries, so the
job needs no CUDA or cuDNN module loads. Transformers generates from the cached model
on the allocated GPU with Hugging Face offline mode enabled.
[UBELIX PyTorch setup](https://hpc-unibe-ch.github.io/software/packages/pytorch/).

UBELIX rejects a job that requests `--mem` without `--nodes`, so the script requests
one node and one task. If an unauthenticated model download stalls, set
`HF_HUB_DISABLE_XET=1` before `snapshot_download` to use plain HTTP downloads, which
resume partial files. When the free GPU pool (`job_gratis`) is full, the same array
can run on the free preemptable QoS, on the same GPU type. Preempted tasks are requeued
and resume as described below.

```bash
sbatch --partition=gpu-invest --qos=job_gpu_preemptable --requeue --array=0-11%4 \
    slurm/run_llm.sbatch
```

Submit the same array again to resume. Each task locks its output file and skips
question IDs with complete records. It removes an unterminated final record before
continuing. Use a fresh `--out-dir` for changes to the model revision, questions, dataset,
or prompts.
Temperature 0.0 uses greedy decoding. Temperature 0.7 uses sampling and resets the
configured seed before each question so the result is independent of earlier
completions. Repeatability checks use the same GPU type and software environment.

After the array finishes, run this from the evaluation checkout with SSH access to UBELIX.

```bash
UBELIX_LLM_SOURCE="campus-user@submit02.unibe.ch:/absolute/checkout/data/interim/llm" \
    make llm-collect
```

Collection preserves the directory structure under `data/interim/llm/`.
[UBELIX SSH access](https://hpc-unibe-ch.github.io/firststeps/loggingin/).

## Output and verification

The path is `data/interim/llm/<condition>/<model>/<temperature>/<seed>.jsonl`.
The model directory replaces the slash in the Hugging Face ID with `--`. Each row
contains `question_id`, the run settings and model revision, the SHA-256 `prompt_hash`
of the rendered prompt before the model's chat template, the decoded `raw_output`,
`elapsed_seconds` for generation, and software and GPU versions. The structural
`parse_status` is `json`, `invalid_json`, `free_text`, or `empty`. UC-041 determines
claim validity and handles free-text fallback. Every completion is retained for audit.

To exercise the CLI on CPU, point it at a Question JSONL file.

```bash
uv run --locked python scripts/run_llm.py --mock --questions eval/questions.jsonl
```

Mock mode uses synthetic evidence and writes deterministic output to
`data/interim/llm-mock/` with zero recorded generation time. It uses only the question
file and study config. The offline snapshot and integration tests create the questions
and processed tables they need from synthetic factories.

On a UBELIX GPU allocation with the staged model, run the smoke test to check that two
greedy completions of the same prompt are identical.

```bash
HF_HUB_OFFLINE=1 uv run --locked --offline --extra llm --extra dev \
    pytest -m gpu tests/test_prompts.py
```

Batch C on UBELIX, 4–5 Dec 2026 (model revision `b946d40447b2b597999b9c86d44bee0b452c919f`):

- GPU smoke test: 1 passed in 159 s on an NVIDIA GeForce RTX 4090 (driver 590.48.01).
- Arrays 24531958 (tasks 6–11) and 24532429 (tasks 0–5) on `job_gpu_preemptable`: all 12
  tasks completed with exit code 0 in 24–43 min each, including model loading (about 12 min for the two tasks on gnode32).
- 6,480 rows (12 files × 540 unique question IDs), all generated on RTX 4090 GPUs.
  `parse_status`: 6,436 `json`, 44 `invalid_json` (all at temperature 0.7).
- Generation time per answer: mean 2.45 s, median 2.38 s, max 7.69 s.
- Temperature 0.0: the three seeds produced identical raw output for all 540 questions in
  both conditions, on different nodes.
- Software: Python 3.11.18, torch 2.15.0+cu132, transformers 5.24.1, accelerate 1.16.0.

## Revised run (Batch G, D-034, UC-080)

Since D-034 everything operational runs on the revised rules, and the language-model study
is repeated on them. Same model, revision, conditions, temperatures, seeds and
`max_new_tokens` as Batch C; only the prompts and the questions change (`llm.rules: revised`,
the default; `--rules preregistered` reproduces Batch C).

- **Questions:** `eval/questions_llm_revised.jsonl` (`make questions-llm`; committed with its
  manifest): all 450 questions of `eval/questions_official.jsonl` plus the example questions
  `example_main` and `example_flag` of `eval/examples.jsonl` (452; D-034 correction, UC-081:
  the full set, like Batch C).
- **Prompts:** both conditions name the official minimum transfer time of the change and the
  passenger's buffer above it ("not offered" when the margin is below it). `stats_only` gives
  the Batch C arrival statistics and the connection statistics of the usable offered pairs
  with slack against each pair's official minimum. `fuzzy_grounded` gives the app's answer:
  the decision and the evidence-selected sentences with their truth, n and 95 % range.
- **Inputs on UBELIX:** `data/processed/{arrivals,connections}.parquet`,
  `data/processed/transfer_times.json` and `data/processed/hub_journeys.parquet`
  (`make data-transfer-times`, Batch F), and the staged model (above).
- **Outputs:** `data/interim/llm_revised/<condition>/<model>/<temperature>/<seed>.jsonl`, the
  layout of Batch C, with `"rules": "revised"` in every row. A revised run never writes into
  `data/interim/llm/` (the CLI refuses that directory). A question whose prompt cannot be
  built gets a row with `parse_status: no_prompt`, an empty `raw_output`, `prompt_hash: null`
  and `no_prompt_reason`; SRQ3 revised leaves it out of both conditions and counts it.

```bash
sbatch slurm/run_llm_revised.sbatch          # array 0-11, at most 2 at a time, RTX 4090
uv run --locked python scripts/run_llm.py --mock --rules revised   # CPU check, llm-mock-revised/
```

The job script is `slurm/run_llm.sbatch` with `--rules revised`; the preemptable-QoS variant
above works the same way. Resubmitting resumes, as for Batch C.
