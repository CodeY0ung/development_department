# STATE (overwrite at the end of every step; max 30 lines)

## Now
- Criteria: classification_v5, symptom_v5, score_v5 (owner chose A); labels validation_v6, boundary_v3, boundary_feature_v2 (27 unseen), boundary_feature_owner_v2 (12 human). UX decided; UI not changed yet.
- Prompts per task: prompts/rules/{task}_vN.py. CURRENT (= r14): classify_v1, symptom_v3 (adopted, not distinguishable), score_defect_v1, score_feature_v4. Defect score runs parallel to symptom. Not adopted: symptom_v1, score_defect_v2/v3(chain)/v4, score_feature_v5/v6/v7.
- r6 = chain base re-scored on v5 labels (0 calls): type 100/100, symptom 59/64, defect 61/64, feature 14/18, whole 90/100; boundary type 43/43, whole 33/43. On old labels the same responses give 99, 59, 61, 13/17, 89; boundary 41, 31. The rise is the label change only. History r0-r2: docs/HISTORY.md.
- Why unchained + measured (report): https://claude.ai/artifact/K2ELDMsZkPHh6PDBLmQyWf . Real run, 20 defect posts: mean 12.5 -> 9.6 s, p95 14.9 -> 11.4 s, within 10 s 1 -> 15/20; cost same. Still above the 10 s p95 cap.
- r12 few-shot (v7) not adopted. r13 = defect score unchained (0 calls), newest run = CURRENT: val defect items 62/64, flow 94/100, boundary 35/43 (one run each). Same response times: defect flow p95 19.0 s serial -> 14.4 s parallel. Feature score 3-sample mean (v4) val 17.7/18. https://claude.ai/artifact/PAk9jrYWJUutXFdaNd1YD3
- r3 symptom_v1: held (validation gain also appeared in a same-prompt repeat; boundary 18 -> 21, no repeat there).
- Feature score repeats (3 samples, v5 labels, 124 calls): val score v1 16/13/13, v2 14/16/15 of 18; boundary 12/13 in all six. Chain effect not visible. Wrong in 4+ of 6: B005, V026, V063, V068 (V068 is a miss; 23 of 27 wrong samples are over-calls). 3x majority: +0 to +1, 3x cost. https://claude.ai/artifact/G5VKW2Mmro9jeVVC2xQxmi
- TEST measured ONCE (t1, owner asked, totals only, CURRENT): symptom exact 51/64 (val r14 61/64), env 63/64, evidence 59/64 (same guides); reference (v3 gold): type 93/100, defect score 56/64, whole 68/100. https://claude.ai/artifact/EqcQhQzYhaLA2gDQCwLLn1 Do NOT open results/vscode/rules/test_runs/*/responses or test_*.jsonl rows; do not change prompts or pick versions from test totals (per-label totals are in summary.json). Gold: data/vscode/v2/test_v3review.jsonl. Uncommitted.
- r4 = chaining only (symptom_v2, score_defect_v3, score_feature_v2; upstream JSON in user prompt). vs unchained adopted combo: whole 91 -> 89/100, boundary 32 -> 31/43, not distinguishable; score flips mostly missing -> present. Serial p95 18.6 s vs parallel 14.2 s on the same r4 latencies. The owner then kept the chain as the base. Report https://claude.ai/artifact/6vJCTMY2kA4xku43xLvCsH
- English system prompt test (score_feature), NOT adopted. r9 first translation lower on all sets; r10 refined translation (v6): better than r9 (+4.3pp pooled) but vs Korean v4 -3.8pp (not distinguishable; owner set 7.0 vs 8.0); input -13%, list cost about -11%, speed not different (measured on r9). Recommended: end the experiment. https://claude.ai/artifact/1bVTtHAq1HJvQHQpTYtxaz
- Local only: chwijung chat-log hooks are ON for this folder (branch chore/chwijung-hooks). The .claude/settings.json change holds this PC's absolute paths: do NOT commit it or settings.json.bak. Off: `chwijung-mcp hooks uninstall` here.
- Call route (owner, 2026-11-27): keep headless claude -p for the rest of this project; no API key. The CLAUDE.md rule is unchanged.

## Next
0. Owner checks: B045 stays cannot-judge (line drawn by Claude); item labels of V040, B006, B013 (set after seeing model answers). r5 score_defect_v4 not adopted.
1. Raise symptom list exact match and defect score accuracy. WAITING: owner quiz results/vscode/design/defect_boundary_v1/quiz.html (27 posts -> defect_owner_labels.jsonl). Then: build gold files (27 clear posts agreed by intent + 2 raters = unseen set; 27 owner posts), run CURRENT on them, one prompt change per task. Do not read the post bodies or run the model on them before owner answers. Stable errors: symptom V011 V031 V084 B039 B044; defect V031 B009 B019 B031.
2. Owner decides: is a vague wish ('make it better') 판단 불가? 10 s cap; metric for the 90% target.
3. test.jsonl after review: apply the v4 and v5 rule changes (quiz uses v3), compare blind20 as counts only. Service still uses the old pipeline; UI redesign; GitHub autofill SSL.

## Blocked
- Nothing.

## How to run
- New PC: follow README "다른 PC에서 이어서 하기"; artifact links in docs/ARTIFACTS.md.
- Eval: `python -m eval.rules_eval run r3 --use score_defect=v1 --use symptom=v1 --note "..."`, then `boundary r3`. Tests: `python -m pytest tests -q` (needs .env and the db container; without them: `python -m pytest tests/test_rules_eval.py tests/test_triage_rules.py -q --noconftest`).
- Server: `DEV_LOGIN=1 python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`; client: `cd frontend && npx vite --host 127.0.0.1 --port 5173`; results at /results/rules.
