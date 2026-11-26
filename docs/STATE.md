# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Branch `refactor/vscode` is the working branch. Bugzilla is frozen in `archive/bugzilla`; no merge into master (owner decision 2026-11-26).
- Chrome (Playwright MCP, `--browser chrome`) works after restart. Papers read in full via the browser on 2026-11-26: Koyuncu TOSEM 2026 (full text OK, prompt-type study on open models), ICPC 2025 Heo-Lee (conclusion says prompt optimization is future work, so no prompt evidence), Aracena arXiv 2401.04637 (fine-tuning, no prompt technique). Details in `eval/candidates.py` RECOMMENDED_NOT_USED.
- Findings so far: classification saturated (0.860-0.895, no case beats the no-technique control); score rubric +0.34..+0.40; extract rubric +0.16. No paper so far gives a per-task prompt combination for Haiku.

## Next
1. Decide whether Koyuncu's prompt-type results (CoT, ITER, etc.) become a case in `eval/candidates.py` (owner decision; full text was read, but results are for open models).
2. Read DAIR.AI Prompt Engineering Guide and DSPy docs in full via Chrome; record read range per document.
3. Colavito NLBSE few-shot paper: not on arXiv; try the DOI page via Chrome, or ask the owner for the PDF.
4. Choose final per-task combos (cheapest indistinguishable) into config/selected.json; improvement loop with golden set G2.
5. Human re-label 40-50 items of labels_g1 (label-auditor subagent); linking/answer eval data and function-calling eval.
6. Optional: full 2^7 grid (about 34,500 calls), effort variants, `compose`.

## Blocked
- ACM/IEEE pages need the browser to wait for the page to load; no login was required for the papers above. Colavito NLBSE paper is not reachable (403 on ACM and Semantic Scholar, not on arXiv).

## How to run (new PC)
- `git clone`, `git checkout refactor/vscode`, `pip install -r requirements.txt`, Claude Code logged in (`claude`, `/login`).
- Service and results page: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`, then http://127.0.0.1:8001/results
- Eval: `EVAL_WORKERS=16 python -m eval.runner <sources|screen|confirm|select|compose|cache_probe|smoke>` (16 workers; 32 caused memory pressure)
- Playwright MCP is per PC, not in git: `npx -y @playwright/mcp@0.0.84 --help` once (slow first download), then `claude mcp add playwright -- npx -y @playwright/mcp@0.0.84 --browser msedge`, then restart the session.
- Bugzilla records: `git worktree add ../development_department_bugzilla archive/bugzilla`
