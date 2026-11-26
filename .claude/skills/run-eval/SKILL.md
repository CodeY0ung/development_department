---
name: run-eval
description: Run a VS Code prompt version evaluation on the version ladder (eval/ladder.py), build its report and record it. Use when the user asks to run, resume or check an evaluation or to make a new prompt version.
---

# Run a ladder evaluation

> **2026-11-27: the labelling criteria changed.** `eval/ladder.py`, the schemas, metrics and the `prompts/v0..v6` files are for the OLD criteria (200-item golden set). Before evaluating on `data/vscode/v2/`, new output schemas, per-label precision/recall metrics and a new v0 prompt are needed. Read `data/vscode/v2/README.md`. Improve prompts from validation errors only and never open the test set while editing prompts.

The ladder replaced the full technique grid (docs/SPEC.md "Definition of done"). Rules and traps: `docs/GUIDE.md`.

## New version
1. Read `docs/STATE.md`. Start from the best version listed there, not from the highest number.
2. Change ONE thing. Look at the confusion matrix or item errors first and say which errors the change targets.
3. Create `prompts/{ver}/{classify,extract,score}.py` (`SYSTEM` string). Never edit an evaluated version's files.
4. Register the version: `service/chain.py` (spec function and `SPECS`), `eval/ladder.py` (`VERSIONS` and the spec map in `run_stage`), `service/results_ladder.py` (`VERSIONS` with change and parent).
5. Do not copy golden-set sentences into a prompt.

## Run
1. A stage whose system prompt and upstream inputs are unchanged can be reused: copy `results/vscode/ladder/{task}_{parent}.json` to `{task}_{ver}.json`, set `version` and `reused_from`. `system_sha` must match.
2. Tell the user the number of new calls (200 per rerun stage), then run in the background:
   `PYTHONIOENCODING=utf-8 python -m eval.ladder run <ver> --note "what changed"`
   Saved rows are not called again, so an interrupted run resumes. `report <ver>` recomputes without calls.
3. Test data is always the 200-item golden set with the default gold version. `GOLD_VERSION=g1` recomputes on the original gold; never compare across gold versions.

## Check before claiming an effect
- Compare with the parent version item by item (paired interval, fixed and newly wrong counts), not only with v0.
- Same-prompt reruns differ (extraction by about .04). Two versions with identical prompts differ only by noise.
- If the change repeats a rule used to correct gold, check g1 as well.
- Report accuracy, cost and speed. Adoption: 95% interval above 0 and flow p95 at most 10 s.
- The 200 items are now a validation set. Call the numbers validation results; they are not performance on unseen data.

## Record
1. `python -m eval.report <ver>` writes `results/vscode/ladder/reports/<ver>.html`. Publish it as an artifact (every evaluation).
2. `experiments.csv` is appended by `run`; do not rewrite earlier rows.
3. Overwrite `docs/STATE.md`, add a `docs/HISTORY.md` entry, run `python -m pytest tests -q`.
4. Keep the dev servers running and restart the API (port 8001, by PID) if service code changed.

## Model
Use the default model in `llm_config.MODEL` through `llm_config.get_client()`. Run another Claude model only when the user asks, record it, and do not compare it as the same condition.

## Earlier grid evaluation
`python -m eval.runner screen|confirm|select|sources` is the earlier full-grid and per-document path (results in `results/vscode/v1/`, `lit/`). Run it only when the user asks for it; it takes tens of thousands of calls.
