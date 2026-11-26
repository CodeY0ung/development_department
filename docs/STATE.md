# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Branch `refactor/vscode` pushed to origin: commit 9156722 "VS Code 기반 서비스·평가 체계로 전환" (all prior work incl. harness docs). `.playwright-mcp/` is gitignored. Dev servers stay running (owner): API 8001 (DEV_LOGIN=1), Vite 5173. Roles user < team < fde < admin; evaluation pages FDE+. Tests: 25 pass (before the docs-only harness update).
- Harness docs updated 2026-11-26 (CLAUDE.md, SPEC, GUIDE, PRACTICE_GUIDE, README, NOTES 6, LEARNING_LOG 11-12, run-eval skill, both agents).
- The 200-item golden set is now a VALIDATION set (error analysis since v3; gold edited after seeing model answers). No test set exists. No training set is needed. Rules: docs/GUIDE.md.
- Gold G3 default = g1 + corrections_g2 (40, owner reviewed) + corrections_g3 (11, owner policy). Other labels have no human check.
- Best v4 (G3): classify .910 (real-only .899), extract .855 (g1 .745), score exact .850 / QWK .906. v5, v6 did not improve score (QWK .884, .874).
- Same-prompt rerun noise: extract about .04; v0 score QWK .556/.458.
- No version adopted: flow p95 about 22-24 s (cap 10 s).

## Next (asked the owner; not yet approved)
- v7 = v4 + one extract sentence on the none vs other boundary (rule was used in gold adjudication: check g1 too).
- Review list for score gold disagreements on `expected` and `steps`, judged by the owner.
- Decide whether to build a human-checked test set before claiming 90% (check pool.jsonl overlap first).
- Target (owner): every task 90%+ (metric choice unconfirmed, see SPEC).
- Open: speed cap; multi-label cls; fde separate from team; golden labels on board. Stale: /results/v0 reasoning text is g1; board sync covers v0, v0repeat, v1 only.

## Blocked
- Colavito NLBSE paper is not reachable (403 on ACM and Semantic Scholar, not on arXiv).

## How to run
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`.
- Ladder: `python -m eval.ladder run <ver> --note "..."`; `report <ver>` recomputes without calls; HTML: `python -m eval.report <ver>`. Tests: `python -m pytest tests -q`.
