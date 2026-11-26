# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Criteria: classification_v4, symptom_v5, score_v4. UX decided (customer FAQ + form + my inquiries; team read-only board; FDE performance); UI not changed yet.
- Prompts per task: prompts/rules/{task}_vN.py. Adopted (CURRENT): classify_v1, symptom_v0, score_defect_v1, score_feature_v1. score_defect_v2 not adopted (newest run r2 used it: pass --use score_defect=v1 next time).
- validation_v4 (v4 labels), r0 first/repeat -> r1: type 95/95 -> 99; symptom 59/61 -> 59/64; defect 54/57 -> 62/64; feature 11/12 -> 15/17; whole 77/82 -> 91. Old v3 labels: whole 82/87 -> 89, feature no gain. boundary_v1 whole 24 -> 32/43, symptom 18/23.
- Reports: r1 https://claude.ai/artifact/Hu7iskMENqvVRXge7NVw8m , r2 https://claude.ai/artifact/TaAT9X9E3L3mJp2NXX2TBG ; web /results/rules. Plan https://claude.ai/artifact/HxDviER6ojdRMk9kyLhiw1
- Owner is reviewing the TEST quiz (made with v3 guides): 22/100 saved in data/vscode/v2/test_review.jsonl (quiz can load it). Do not open test files while editing prompts. All work committed and pushed (refactor/vscode).

## Next
1. symptom_v1: stop counting cause/effect as two symptoms (validation V047, V084 + boundary).
2. Owner decides: is a vague wish ('make it better') 판단 불가? 10 s cap; metric for the 90% target.
3. test.jsonl after review: apply the 4 v4 rule changes, compare blind20 as counts only. Service still uses the old pipeline; UI redesign; GitHub autofill SSL.

## Blocked
- Nothing.

## How to run
- New PC: follow README "다른 PC에서 이어서 하기"; artifact links in docs/ARTIFACTS.md.
- Eval: `python -m eval.rules_eval run r3 --use score_defect=v1 --use symptom=v1 --note "..."`, then `boundary r3`. Tests: `python -m pytest tests -q` (needs .env and the db container; without them: `python -m pytest tests/test_rules_eval.py tests/test_triage_rules.py -q --noconftest`).
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`; results at /results/rules.
