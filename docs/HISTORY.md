# HISTORY (newest first, append at the top, never import with @)

## 2026-11-26
- Decision: Bugzilla is reference-only (results kept, no further edits). Keep the `archive/bugzilla` branch + worktree plan from PLAN.md; main becomes the VS Code project (a `refactor/vscode` working branch merged into main is the recommended way).
- Done: added the "Work state management" rules to CLAUDE.md and created docs/SPEC.md, docs/STATE.md, docs/HISTORY.md. Folded the new requirements (system/user prompt split, call parameters, structured output, function calling, context engineering, prefix cache layout, task composition, harness, evaluation last) into SPEC.md.
- Decisions: evaluation runs last, after all features exist. Techniques M/F/D/P/C/R/A stay unchanged.
- Next: confirm PLAN.md, check multi-turn tool support, then start the refactor.

## 2026-11-25
- Done: surveyed the project, built `vscode/combo_v1.py` (7 techniques, full factorial, 384 combinations), started then stopped the V1 evaluation and deleted its records, researched arXiv/GitHub recommended combinations (thin results), wrote `PLAN.md` (VS Code maintainer-team concept, tools, folder layout).
- Decisions: Bugzilla records go to a git worktree (`archive/bugzilla`); known issues come from the real VS Code pool; input English, output Korean; plan first, then refactor.
- Next: see docs/STATE.md.
