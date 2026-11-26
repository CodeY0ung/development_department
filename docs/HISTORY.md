# HISTORY (newest first, append at the top, never import with @)

## 2026-11-26 (wrap-up on this PC)
- Done: installed the Playwright MCP (`@playwright/mcp@0.0.84`, Edge, local scope; connected, but tools only load after a session restart). Updated STATE/SPEC/README/CLAUDE.md/GUIDE and the run-eval skill; committed and pushed everything to `refactor/vscode`.
- Decisions: master was not merged (owner decision pending), so the new work lives only on `refactor/vscode`; documents say so. Per-PC things not in git: the Playwright MCP registration (`~/.claude.json`), Claude Code memory notes, `data/service.db` (rebuilt on first run), logs.
- Lessons recorded in docs/GUIDE.md and CLAUDE.md: read documents in full before building cases from them; stop processes by port or PID, never by a name pattern that can match the shell itself; keep temp scripts outside the repo.
- Next: see docs/STATE.md.

## 2026-11-26 (per-document recipes rebuilt from full reads)
- Done: the user objected that the earlier per-document cases came from search snippets. One web-fetch agent per document read the full text (verbatim quotes, headings read, unreadable parts listed). Rebuilt `eval/candidates.py`: 10 documents + a no-technique control, 17 cases (classify 9, score 4, extract 4). Dropped the NLBSE case (its papers were unreadable: PDF bytes / 403), corrected the claim that the rubric survey cites CheckEval, replaced it with ResearchRubrics for scoring, added MSR 2024 (the only paper whose peer review was confirmed, read as the author's accepted preprint) and The Prompt Report. Added prompt variants (shots5/7/10, retr3 similarity-retrieved examples, norule, ev evidence quotes, XML examples) in service/prompts.py, service/retrieval.py. Fixed a hook false positive on URLs. Old snippet-based table kept as sources_comparison_snippet_based_OLD.csv.
- Results (200 items, 0 errors): classify 0.860-0.895, no case distinguishable from the no-technique control (0.890); score: every case with a rubric beats the control by +0.34 to +0.40 (checklist with evidence quotes 0.815, Anthropic recipe 0.790, rubric-only 0.755, control 0.420); extract: rubric-only 0.770, Anthropic 0.765, CoT 0.760 vs control 0.605, differences among the three not distinguishable.
- Not done: peer-reviewed TOSEM 2026 and ICPC 2025 papers were abstract-only; DAIR.AI guide, DSPy docs, HELM not read; no ICSE/FSE paper on perf/a11y/security labels found.
- Next: see docs/STATE.md.

## 2026-11-26 (per-document recipe comparison)
- Done: replaced the mixed literature candidates with one case per document (`eval/candidates.py`, mode `python -m eval.runner sources`): 13 cases from 9 documents (classify 7, score 3, extract 3), all evaluated on all 200 golden items; table in `results/vscode/lit/csv/sources_comparison.csv`. Added XML-tag prompt style (M=2) for the Anthropic recipe; effort support remains in code but the effort variants were not run.
- Results (200 items, 0 errors in every case): classify 0.865-0.895 accuracy, all cases indistinguishable from the shortest prompt (0.890); score checklist (2606.08625) QWK 0.849 and Anthropic recipe 0.807 vs shortest 0.463 (paired diff +0.35 to +0.40, CI excludes 0); extract Anthropic 0.755 and 2510.19334 0.760 vs shortest 0.605 (+0.15, CI excludes 0).
- Next: see docs/STATE.md.

## 2026-11-26 (literature-candidate evaluation)
- Done: instead of the full 2^7 grid, evaluated 17 literature-based candidates (classify 6, score 5, extract 6; `eval/candidates.py`, `--set lit`) on the 60-item screening set, top 3 per task on the 140-item holdout, results in `results/vscode/lit/`. Then added 7 candidates (effort low/high variants, classify with P=1) from Anthropic Haiku 5.5 docs and NLBSE papers; code supports `effort` in specs and config; those 7 are NOT run yet.
- Results (screening 60 / holdout 140, 0 errors everywhere, so no reasoning_extraction refusals seen): classify best holdout accuracy 0.886 (R1 F1), all three finalists indistinguishable (CI about 0.81-0.94), cheapest R0 F1 selected; score checklist (D=1) clearly beats holistic (QWK 0.88 vs 0.83 on screening), selected R1 D1 without few-shot; extract rubric + few-shot + abstain rule lifts accuracy from 0.62 (no-technique control) to about 0.80, C=1 led the screening (0.85) but fell to 0.78 on holdout, P=1 (two calls) was worse and about 2x cost; selected R1 F1 A1.
- Decisions: `select` was run without `--apply`, so config/selected.json is still provisional.
- Next: run the 7 added candidates, then decide how to apply selection; see docs/STATE.md.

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
