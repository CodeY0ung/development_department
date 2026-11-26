---
name: run-eval
description: Run the VS Code prompt-combination evaluation (screen, confirm, select, compose) and report results. Use when the user asks to run, resume or check the evaluation.
---

# Run the evaluation

Evaluation runs last in this project (see docs/SPEC.md requirement 10). Run it only when the user asks or when all features are done.

## Steps
1. Read `docs/STATE.md` to see whether features are finished. If not, say so and ask before running.
2. Cost warning: the full grid is 384 combinations (128 per task). Screening is about 34,500 calls (2+ hours). Tell the user the expected size before starting.
3. Run in the background and keep the log out of the repo root:
   `EVAL_WORKERS=16 PYTHONIOENCODING=utf-8 python -m eval.runner screen` (then `confirm`, then `select`).
   Saved responses in `results/vscode/v1/` are reused, so an interrupted run resumes where it stopped.
4. Never re-draw the screening sample: `results/vscode/screen_idx.json` is frozen.
5. Golden-set rules (NOTES.md 3-4): do not tune prompts on the holdout. If a result is used to change a prompt, that data becomes development data and a new golden set is needed.
6. After `screen`, read `results/vscode/v1/csv/*_screen_summary.csv` and `finalists.json`. After `confirm`, read `finalists_screen_vs_holdout.csv`. `select` writes `selected.json`; use `--apply` only after the user agrees, because it overwrites `config/selected.json`.
7. Update `docs/STATE.md` and add a `docs/HISTORY.md` entry when a stage finishes.
8. For a metrics summary, delegate to the `eval-analyst` subagent.

## Per-document comparison (`sources` mode)
`EVAL_WORKERS=16 PYTHONIOENCODING=utf-8 python -m eval.runner sources` evaluates the document-based cases in `eval/candidates.py` on all 200 items (comparison, not selection) and writes `results/vscode/lit/csv/sources_comparison.csv`. View it at `/results`. Rebuild cases only from full-text reads (SPEC requirement 11). Use 16 workers.

## Only LLM model allowed
`claude-haiku-5-5` through `llm_config.get_client()`. Never call other models.
