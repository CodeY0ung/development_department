# HISTORY (newest first, append at the top, never import with @)

## 2026-11-26 (refactor to the VS Code project)
- Done: created `archive/bugzilla` + worktree; on `refactor/vscode` moved data/results/tools into the new layout and deleted Bugzilla-only code. Wrote llm_config call params + `client.call`, service/ (prompts for all 7 techniques, tasks, context, tools, agent loop, pipeline with separate/merged/gated, store, FastAPI app), eval/ (data, metrics, runner), config/selected.json, harness (.claude hook, 2 skills, 2 subagents), README/GUIDE/PLAN/CLAUDE.md updates.
- Decisions: headless `claude -p` has no temperature and no native multi-turn tool use, so function calling is a JSON-schema action loop run by code; classification now uses structured output; evaluation is still last and was not run.
- Findings: analysis step overflowed the 1200 output-token cap, so TASK_PARAMS were raised (max_tokens live only in llm_config); prefix cache works (about 2,244 tokens read from the second call).
- Next: see docs/STATE.md.

## 2026-11-26
- Decision: Bugzilla is reference-only (results kept, no further edits). Keep the `archive/bugzilla` branch + worktree plan from PLAN.md; main becomes the VS Code project (a `refactor/vscode` working branch merged into main is the recommended way).
- Done: added the "Work state management" rules to CLAUDE.md and created docs/SPEC.md, docs/STATE.md, docs/HISTORY.md. Folded the new requirements (system/user prompt split, call parameters, structured output, function calling, context engineering, prefix cache layout, task composition, harness, evaluation last) into SPEC.md.
- Decisions: evaluation runs last, after all features exist. Techniques M/F/D/P/C/R/A stay unchanged.
- Next: confirm PLAN.md, check multi-turn tool support, then start the refactor.

## 2026-11-25
- Done: surveyed the project, built `vscode/combo_v1.py` (7 techniques, full factorial, 384 combinations), started then stopped the V1 evaluation and deleted its records, researched arXiv/GitHub recommended combinations (thin results), wrote `PLAN.md` (VS Code maintainer-team concept, tools, folder layout).
- Decisions: Bugzilla records go to a git worktree (`archive/bugzilla`); known issues come from the real VS Code pool; input English, output Korean; plan first, then refactor.
- Next: see docs/STATE.md.
