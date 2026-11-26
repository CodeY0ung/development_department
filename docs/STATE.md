# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Redesign in discussion (2026-11-26). Owner decided UX: customer = static FAQ + inquiry form + "my inquiries" (login stays), no auto answer; team = read-only inquiry board by category; FDE = performance pages; remove the 200 golden posts from the board.
- Label/score/extract redefinition: DRAFT in docs/LABEL_REDESIGN.md (not approved). Do it before UI or prompt work. No code, prompt or gold file changed yet.
- Old results (v0-v6, G1-G3) stay as records; best v4 (G3): classify .910, extract .855, score .850 / QWK .906. The 200 items are validation only.

## Next
1. Symptom options round 1 done (Haiku subagents, 450 issues; fit kappa .908, same-model raters, no human check). Approved: merge slow+resource into 성능저하; unknown loss of user work -> 데이터손실 (guide v2 saved, not re-tested). Owner labeled 35 (Korean quiz): human vs Haiku .743/.714 (Haiku A-B .914); 10 splits. Guide v3 (symptom_v3/): 8 defect symptoms + 없음, 판단불가; merge into 화면이상 approved; not re-tested. 10-item recheck done: A-B 10/10, human 7/10; 데이터손실 not exercised. Symptom options provisionally fixed. Classification decided: two axes; 4 types; defect vs feature = what the text claims. Guides classification_v1 (definitions approved) and score_v1 (type-specific items, mapping, both env, attachments count) written, not tested. Combined 10 done; owner decided 4 gaps. Current guides: classification_v2, symptom_v4 (표시·안내이상), score_v2 (not yet used for labeling; 3 rules TEMPORARY). Next: collect new validation + test sets (plan to be approved), then gold labeling. Also still open: two-axis classification, score items, area.
2. Open: ask customers for missing info after submit? admin screen removal confirmed?
3. Then: labeling guide, ~50-item blind pilot, new validation + test sets, update PLAN/SPEC, then UI.

- Criteria narrative artifact (Claude Docs, add each task when decided): https://claude.ai/artifact/4hK7xok7t3JAZ84LSYAeVj

## Blocked
- Colavito NLBSE paper is not reachable (403 on ACM and Semantic Scholar, not on arXiv).

## How to run
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`.
- Ladder: `python -m eval.ladder run <ver> --note "..."`; `report <ver>` recomputes without calls; HTML: `python -m eval.report <ver>`. Tests: `python -m pytest tests -q`.
- PC setup (done on the home PC 2026-11-26): `.env` from `.env.example`, `docker compose up -d db`, `python -m alembic upgrade head`; register dev-{user,team,fde,admin}@example.com once for DEV_LOGIN buttons. Node 22.11 is too old for Vite 8: `npm install --no-save --force @rolldown/binding-win32-x64-msvc@1.2.19` (or Node 22.12+).
