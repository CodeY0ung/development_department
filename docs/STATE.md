# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Branch `refactor/vscode` holds the finished refactor (not yet merged into master): service/, eval/, config/, tools/, .claude/ harness, docs. The literature-candidate evaluation (17 combos) is done: results/vscode/lit/. The 7 added candidates (effort variants, classify P=1) are coded but not run. The full 2^7 grid has not been run.
- Verified so far (small checks only): service pipeline end to end (separate and merged modes, tool loop, citation check), eval wiring smoke (2 combos x 4 items per task), prefix cache probe (cache_read > 0 from the 2nd call), server starts, hook blocks rule violations.

## Next
1. User decisions: merge `refactor/vscode` into master; push `archive/bugzilla` and master to origin (not done, needs approval).
2. Calibrate linking: `service/store.py` search `min_score=8.0` is a guess. Linking and answer quality have no ground truth yet (PLAN.md open question 2: collect duplicate issues with "Duplicate of #N" as gold links).
3. Per-document comparison is done (results/vscode/lit/csv/sources_comparison.csv). Use 16 workers (32 hit memory pressure). Open: decide whether to apply a selection to config/selected.json, run effort variants, run the full grid (34,500 calls) and `compose`. Classification looks saturated near 0.87-0.89; weakest class was 개선 요청.
4. Improvement loop on the selected combinations (version up prompts, new golden set G2), then the final evaluation.
5. Human re-labelling sample of labels_g1 via the label-auditor subagent (PLAN.md open question 6).
6. Results viewer UI is not rebuilt yet (CSV files only).

## Blocked
- Nothing is stuck. Waiting for the user on push/merge and on when to run the evaluation.

## How to run
- Service: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`
- Smoke: `EVAL_WORKERS=8 PYTHONIOENCODING=utf-8 python -m eval.runner smoke` (then delete results/vscode/_smoke)
- Cache check: `python -m eval.runner cache_probe`
- Evaluation: `EVAL_WORKERS=32 python -m eval.runner screen` -> `confirm` -> `select [--apply]` -> `compose`
- Bugzilla records: `git worktree add ../development_department_bugzilla archive/bugzilla` (already present)
