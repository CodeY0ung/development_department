# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Criteria: classification_v5, symptom_v5, score_v5 (owner chose A); labels validation_v6, boundary_v3, boundary_feature_v2 (27 unseen), boundary_feature_owner_v2 (12 human). UX decided; UI not changed yet.
- Prompts per task: prompts/rules/{task}_vN.py. CURRENT = chain base: classify_v1, symptom_v2, score_defect_v3, score_feature_v3. Not adopted/held: score_defect_v2/v4, symptom_v1.
- r6 = chain base re-scored on v5 labels (0 calls): type 100/100, symptom 59/64, defect 61/64, feature 14/18, whole 90/100; boundary type 43/43, whole 33/43. On old labels the same responses give 99, 59, 61, 13/17, 89; boundary 41, 31. The rise is the label change only. History r0-r2: docs/HISTORY.md.
- r7 score_feature_v3 adopted (not distinguishable): val 3 samples v2 14/16/15 -> v3 17/15/15 of 18; boundary 12/13 all. V063, V002 fixed; remaining V026, V057, V092, B005. r7 is the newest run. https://claude.ai/artifact/HxGTPnMYELxLietyqWPjrv (others: docs/ARTIFACTS.md)
- r3 symptom_v1: held (validation gain also appeared in a same-prompt repeat; boundary 18 -> 21, no repeat there).
- Feature score repeats (3 samples, v5 labels, 124 calls): val score v1 16/13/13, v2 14/16/15 of 18; boundary 12/13 in all six. Chain effect not visible. Wrong in 4+ of 6: B005, V026, V063, V068 (V068 is a miss; 23 of 27 wrong samples are over-calls). 3x majority: +0 to +1, 3x cost. https://claude.ai/artifact/G5VKW2Mmro9jeVVC2xQxmi
- Owner reviews the TEST quiz (22/100 at last save). Do not open or screenshot test files while editing prompts. Session work committed on refactor/vscode (not pushed).
- r4 = chaining only (symptom_v2, score_defect_v3, score_feature_v2; upstream JSON in user prompt). vs unchained adopted combo: whole 91 -> 89/100, boundary 32 -> 31/43, not distinguishable; score flips mostly missing -> present. Serial p95 18.6 s vs parallel 14.2 s on the same r4 latencies. The owner then kept the chain as the base. Report https://claude.ai/artifact/6vJCTMY2kA4xku43xLvCsH

## Next
0. Owner checks: B045 stays cannot-judge (line drawn by Claude); item labels of V040, B006, B013 (set after seeing model answers). r5 score_defect_v4 not adopted.
1. r8 score_feature_v4 (v5 rules as text, no examples): 3-sample item-exact means v3 -> v4: val 15.7 -> 17.7/18, boundary 11.0 -> 10.7/13, unseen 22.3 -> 23.3/27, owner 2.7 -> 8.0/12 (only this CI excludes 0; not unseen). Adoption WAITS for owner; CURRENT = v3; r8 is the newest run (pass --use score_feature=v3 if rejected). https://claude.ai/artifact/UM6XJxu4zhpaxKEBjJW4tA
   After that: few-shot (NOTES 6-5; do not read boundary_feature_v2 text; no owner-set sentences).
2. Owner decides: is a vague wish ('make it better') 판단 불가? 10 s cap; metric for the 90% target.
3. test.jsonl after review: apply the v4 and v5 rule changes (quiz uses v3), compare blind20 as counts only. Service still uses the old pipeline; UI redesign; GitHub autofill SSL.

## Blocked
- Nothing.

## How to run
- New PC: follow README "다른 PC에서 이어서 하기"; artifact links in docs/ARTIFACTS.md.
- Eval: `python -m eval.rules_eval run r3 --use score_defect=v1 --use symptom=v1 --note "..."`, then `boundary r3`. Tests: `python -m pytest tests -q` (needs .env and the db container; without them: `python -m pytest tests/test_rules_eval.py tests/test_triage_rules.py -q --noconftest`).
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`; results at /results/rules.
