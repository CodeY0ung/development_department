# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Planning is complete as a draft (`PLAN.md`, `docs/SPEC.md`). No refactoring started yet.
- Uncommitted work in the tree: `vscode/combo_v1.py` (2^7 combinations, 128 per task), `vscode/run_vscode.py` (uses it), `PLAN.md`, `docs/*`, `CLAUDE.md` edit, deleted old V1 result files.

## Next
1. User confirms `PLAN.md` (open questions in section 8).
2. Verify whether `llm_config.py` supports multi-turn tool use (decides the function-calling design).
3. Refactor step 1: commit current state, create branch `archive/bugzilla`, `git worktree add ../development_department_bugzilla`, push (ask before push).
4. Refactor steps 2-5 from `PLAN.md` section 7 (new folder layout, structured output for classification, eval code cleanup, docs).
5. Build features (tools, context layout, prefix-cache layout, task composition, harness hooks/skills/subagents), then run the full evaluation last.

## Blocked
- Nothing is stuck. Waiting for the user's confirmation of `PLAN.md`.

## How to run
- Full V1 evaluation (stopped, results deleted): `EVAL_WORKERS=32 python vscode/run_vscode.py all` (about 34,500 calls, 2+ hours).
- V0 reference results: `ablation/results/vscode_full/csv/v0_summary.csv`.
- Service: `python -m uvicorn app:app --host 127.0.0.1 --port 8001`.
