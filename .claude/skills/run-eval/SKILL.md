---
name: run-eval
description: Run a VS Code prompt evaluation (new criteria: eval/rules_eval.py with per-task prompt versions; old criteria: eval/ladder.py), build its report and record it. Use when the user asks to run, resume or check an evaluation or to make a new prompt version.
---

# Run an evaluation

## New criteria (current)
Prompts are versioned PER TASK FILE: `prompts/rules/{classify,symptom,score_defect,score_feature}_vN.py`. Add a file only for a task you change (one change per new file), never edit an evaluated one, never create version folders. Several tasks may be raised in the same run. Run (background): `PYTHONIOENCODING=utf-8 python -m eval.rules_eval run rK --use score_defect=v1 --use symptom=v1 --note "what changed"`. A new run starts from the previous run's combination; unchanged task versions reuse `responses/{task}_vN.json` with no calls (their cost and latency are from the earlier measurement). Tell the user the number of new calls first. When a version is adopted, set `CURRENT` in `service/triage_rules.py`. After the run: compare each changed task with the previous run item by item (fixed / newly wrong), read the wrong validation items, write `results/vscode/rules/runs/rK/analysis.json`, run `python -m eval.rules_report rK`, publish the HTML as an artifact (every evaluation), add the numbers to the per-task rules docs, check `/results/rules`. Never open test files.

- Other commands: `python -m eval.rules_eval boundary rK` (boundary_v3 posts, kept apart from validation), `repeat rK` (same prompts again to measure run-to-run variation, stored under `variance/`), `report rK` (recompute without calls). Labels: `GOLD_VERSION` in the runner (now validation_v6). If labels change, also score under the previous labels and report both.
- Feature score is noisy: the same prompt moved 13-16 of 18 validation posts across three samples. Judge a score_feature change on three samples per version (31 posts, 93 calls; pattern in `eval/feature_repeat.py`), not on one run.
- New unseen feature set: `python -m eval.feature_new run` (boundary_feature_v1, feature score only, three samples). Few-shot versions: follow NOTES.md 6-5 (the model must not echo example answers; check evidence for example sentences and the item-pattern distribution).
- Few-shot examples need two checks before running: a blind rater reproduces their labels, and a separate agent compares them with every evaluation post for the same situation (report ids only). The literal leak test does not catch same-situation examples. After running: `python -m eval.fewshot_echo <base> <new>`.
- Symptom changes are also judged on three samples (`python -m eval.symptom_repeat run <base> <new>`). `variance/*/summary.json` is reserved for `rules_eval repeat`; give other measurements a different file name.
- Adoption (owner approved): targeted errors down and more fixed than newly broken, and not worse on the boundary set; under 6 net fixes say "adopted, not statistically distinguishable". Same-prompt reruns moved whole-issue accuracy by 5 of 100.
- Run in the foreground if the machine is short on memory (background tasks were once killed). Keep 8 concurrent calls so speed stays comparable.
- Report links and which documents to update: `docs/ARTIFACTS.md`.

The sections below are the OLD ladder.

> **2026-11-27: the labelling criteria changed.** `eval/ladder.py` and `prompts/v0..v6` are for the OLD criteria (200-item golden set). The current path is the "New criteria" section above (`eval/rules_eval.py`, `prompts/rules/`, `validation_v6.jsonl`). Read `data/vscode/v2/README.md`. Improve prompts from validation errors only and never open the test set while editing prompts.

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
