# Unnoticed by Design: evaluation artifacts

Artifacts for the paper *Quiet Is Not Fine: What SQL over LLM Telemetry Can and Cannot Tell an
Operator About Failures, Regressions and Compliance* (AISSA 2026, accepted).

The paper asks three questions an operator puts to LLM telemetry, and answers each with plain SQL
over the tables of [anySQL](https://github.com/sadayamuthu/anysql). For each one it compares the
check that ships today with a better SQL check, and measures what neither can see.

| Study | Folder | Question | Default check | Better SQL check |
|---|---|---|---|---|
| 1 | `stuck/` | Did the agent fail? | Shipped loop and error checks catch 30% of failures | Six frozen detectors catch 44% at a 6% false-alarm rate |
| 2 | `silent/` | Did a prompt change make it worse? | Shipped threshold alert catches 28% of 5–12 point regressions on 200 items | Paired McNemar test catches 95% at 0.8% false alarms |
| 3 | `policy/` | Can we show we met our obligations? | Columns filled by the replay look complete | 4 of 13 obligations evidenced from the trace, 2 in part |

## Contents

| Path | What |
|---|---|
| `fetch_data.sh` | Downloads the third-party inputs (AgentDojo runs, GSM8K, MMLU-Pro) at the versions used |
| `stuck/run_bench.py` | Records benign AgentDojo v1.2.2 runs of current models (Claude 5.5 through the Anthropic API; Qwen2.5-Coder through Ollama) |
| `stuck/runs/` | Our recorded runs: Claude Haiku, Sonnet and Opus 5.5 (medium effort) and Qwen2.5-Coder 7B and 14B, 97 tasks each |
| `stuck/load_runs.py` | Replays AgentDojo runs into anySQL through its public tracer API; labels stay outside the database |
| `stuck/queries/*.sql` | Detectors B1–B2 (shipped) and S1–S6, with shared views in `_common.sql` |
| `stuck/queries/FROZEN.sha256` | SHA-256 hashes recorded before the first test session was scored (20 Nov 2026) |
| `stuck/evaluate.py` | Scores the detectors on the `dev` (GPT-4o) or `test` (9 held-out models) split |
| `silent/run_versions.py` | Runs 13 prompt and configuration versions of GSM8K and MMLU-Pro on Claude Haiku 5.5 |
| `silent/runs/` | Our graded responses: 600 items × 13 versions × 2 tasks |
| `silent/queries/*.sql` | Alert queries R0–R1 (shipped threshold) and R2 (unpaired z), R3 (paired McNemar) |
| `silent/simulate.py` | Establishes the truth per version on the full pool, then simulates checks at 25–200 items |
| `policy/obligations.csv` | The 13 obligations, their sources, the evidence they need and the schema columns |
| `policy/evidence.py` | Field inventory of the traces, schema fill after replay, and checks C1–C5 |
| `silent/make_tables.py` | Also writes the power table (items per check for 80% power), checked against the simulation |
| `record/fields.py` | What each field of the minimum evidence record closes and what it adds to Study 3's replayed sessions |
| `*/results/` | Raw outputs used in the paper |
| `*/make_tables.py`, `*/make_figure.py` | Regenerate the paper's tables and figures into `<study>/out/` |

`policy/` reuses Study 1's runs: `policy/public_runs` and `policy/fresh_runs` are symlinks.

## Reproduce

Requires Python 3.12, git and curl.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt     # anySQL pinned to commit 88e2a40 (version 0.2.0)
./fetch_data.sh                     # AgentDojo runs at 089ed46; GSM8K and MMLU-Pro, checked by SHA-256

# Study 1: failures
cd stuck && python -I evaluate.py dev && python -I evaluate.py test && python -I make_tables.py test && cd ..
# Study 2: regressions (about 1.5 minutes)
cd silent && python -I simulate.py --reps 200 && python -I make_tables.py && cd ..
# Study 3: compliance evidence
cd policy && python -I evidence.py && python -I make_tables.py && cd ..
# Evidence record: value and cost per field (uses Study 3's runs)
cd record && python -I fields.py && cd ..
```

`-I` runs Python in isolated mode, because the recorded runs are untrusted input. Re-running
reproduces every file in `*/results/`; DuckDB may return the per-session files
(`*_hits.csv`, `checks_sessions.csv`) in a different row order, with the same rows.

Recording new runs (`stuck/run_bench.py`, `silent/run_versions.py`) costs API credit and needs
`ANTHROPIC_API_KEY`. Both take a required `--max-usd` spending cap. Our runs cost about $11.60
(Study 1) and $2.50 (Study 2) on 20 Nov 2026.

### Checking the freeze

```sh
cd stuck/queries && shasum -a 256 -c FROZEN.sha256
```

Every query should report `OK` (the file's first line is the freeze time and is reported as
improperly formatted).

## Changes from the code that produced the paper

Only four, none of which touches a query or a result:

- Table and figure scripts write to `<study>/out/` instead of the paper's build folder.
- `run_bench.py` and `run_versions.py` read the API key from `ANTHROPIC_API_KEY` first.
- The AgentDojo runs and datasets are downloaded by `fetch_data.sh` instead of sitting next
  to the code.
- `record/fields.py` reads Study 3's files from `../policy/` instead of the paper's folder.

## Data and licences

- Code, queries, obligations catalogue and results: Apache License 2.0 (see `LICENSE`).
- Our recorded runs (`stuck/runs/`, `silent/runs/`): Apache License 2.0. They contain model
  outputs from Claude 5.5 models and Qwen2.5-Coder, and AgentDojo task text.
- AgentDojo runs are not redistributed; `fetch_data.sh` downloads them from the AgentDojo
  repository under its MIT licence.
- GSM8K (MIT) and MMLU-Pro (MIT) are not redistributed; `fetch_data.sh` downloads them from
  Hugging Face.
- The EU AI Act, the NIST AI RMF and the OWASP Top 10 are cited, not copied; `obligations.csv`
  paraphrases them.

## Citation

```bibtex
@inproceedings{sadayamuthu2026quiet,
  author    = {Karthikeyan Sadayamuthu},
  title     = {Quiet Is Not Fine: What {SQL} over {LLM} Telemetry Can and Cannot Tell an Operator
               About Failures, Regressions and Compliance},
  booktitle = {Proc.\ Int.\ Conf.\ AI-Centric Systems, Services and Applications (AISSA)},
  address   = {San Antonio, TX, USA},
  year      = {2026},
  note      = {To appear}
}
```
