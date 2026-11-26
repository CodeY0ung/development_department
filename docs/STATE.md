# STATE (overwrite at the end of every step; max 30 lines)

## Now
- All work is on branch `refactor/vscode`. Owner decided (2026-11-26): Bugzilla is frozen in `archive/bugzilla` and no merge is needed. `master` (same commit as `archive/bugzilla`, includes the pre-refactor VS Code data) stays as is. A fresh clone lands on master: run `git checkout refactor/vscode` first.
- Done: VS Code refactor (service/, eval/, config/, data/vscode/, results/vscode/, tools/, .claude harness); structured-output pipeline with tool-calling loop; results page `/results` (tabs: classify, score, extract, sources; confusion matrices); per-document prompt recipes rebuilt from full-text reads (10 documents + control, 17 cases, 200 items, 0 errors).
- Findings: classification is saturated (0.860-0.895, no case beats the no-technique control; 14 of 200 are wrong in every case, likely label noise). Score/extract gains come from having a rubric (+0.34..+0.40 / +0.16); examples, CoT, XML, retrieved examples add nothing measurable.

## Next
1. In a new session with the Playwright MCP, check the results page: mobile width (~400px), dark theme, tab switching, console errors.
2. Unread sources: TOSEM 2026 Koyuncu and ICPC 2025 Heo-Lee (full text blocked; the user can download the PDFs), DAIR.AI guide, DSPy docs.
3. Choose final per-task combos (cheapest indistinguishable: classify control, score rubric or checklist, extract rubric-only) into config/selected.json; improvement loop with a new golden set G2.
4. Human re-label 40-50 items of labels_g1 (label-auditor subagent); build linking/answer eval data and function-calling eval.
5. Optional: full 2^7 grid (about 34,500 calls), effort variants, `compose`.

## Blocked
- Nothing.

## How to run (new PC)
- `git clone`, `git checkout refactor/vscode`, `pip install -r requirements.txt`, Claude Code logged in (`claude`, `/login`).
- Service and results page: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`, then http://127.0.0.1:8001/results
- Eval: `EVAL_WORKERS=16 python -m eval.runner <sources|screen|confirm|select|compose|cache_probe|smoke>` (16 workers; 32 caused memory pressure)
- Playwright MCP is per PC, not in git: `npx -y @playwright/mcp@0.0.84 --help` once (slow first download), then `claude mcp add playwright -- npx -y @playwright/mcp@0.0.84 --browser msedge`, then restart the session.
- Bugzilla records: `git worktree add ../development_department_bugzilla archive/bugzilla`
