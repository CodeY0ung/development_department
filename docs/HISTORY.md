# HISTORY (newest first, append at the top, never import with @)

## 2026-11-27 (test set measured once: t1)
- Done: owner asked to try the reviewed test set although criteria differ in part. eval/test_once.py: gold file from draft texts + review labels, CURRENT prompts (commit 720252b), 252 calls, 0 errors, totals only; report, artifact, experiments.csv.
- Results: same-guide judgements: symptom exact 51/64 = 79.7% (68.3-87.7), env 63/64, evidence 59/64. Reference (labels v3, prompts v5): type 93/100, repro 55/64, expected 59/64, defect items 50/64, defect score 56/64, feature items 16/18, whole 68/100. Flow p95 15.3 s, about $1.89/1k.
- Disclosed: the script also printed per-label totals and confusion tables to the session (no post ids or text). They must not drive prompt changes. The test set is no longer first-look.
- Next: keep improving on validation and boundary sets only; causes of the symptom gap cannot be examined on the test set.

## 2026-11-27 (test review complete)
- Done: found the completed review in Downloads, checked counts only (100 reviewed, 20 blind; the 22 earlier ones unchanged; types 64/18/10/8; no hard flags, memos or original views), copied it into the repo. No post text or labels shown, no model calls.
- Guide gap to current: classification rules 6-7; score repro counting, update-after wording, feature item boundaries. Symptom guide, environment and evidence items unchanged.
- Next: owner decides on a one-time aggregate-only measurement.

## 2026-11-27 (new defect boundary posts and owner quiz)
- Done: sonnet agent wrote 54 posts (24 debatable, 30 clear); no overlap with prompts; shared phrases with old sets are version/OS/log boilerplate. Two blind raters (opus, sonnet) labelled only the 30 clear posts: raters agree on 28-30/30 per judgement; writer intent + both agree fully on 27 (8 of those carry an unsure flag), 3 split -> quiz. Raters used score_v4; its defect section equals score_v5.
- Quiz: 27 posts, symptoms multi-select + 4 items, Korean, no model answers (tools/data_build/v2/build_defect_quiz.py). D013, D019, D037 translated by this session after the split.
- Next: owner answers.

## 2026-11-27 (symptom_v3 adopted; commit)
- Done: owner asked to commit and raise symptom and defect-score accuracy further. symptom_v3 adopted (read from the request; owner may reverse). Commit.
- Next: new defect boundary posts and owner judgements before prompt changes.

## 2026-11-27 (r14: symptom_v3 grouped output)
- Done: owner asked to raise accuracy. v3 changes only the output structure. Sample 1 (87 calls), then two more samples for v2 and v3 with eval/symptom_repeat.py (348 calls), 0 errors. Report.
- Results (v2 -> v3, 3-sample means): val 60.0 -> 61.0/64, boundary 20.0 -> 20.7/23; extra-label samples 18 -> 13, missed 6 -> 7; multi-symptom posts not worse; pooled +1.9pp CI -0.4..+4.6. Output tokens +18%, list cost about +9%.
- Fixed my bug: chain_timing saved variance/chain_timing/summary.json, which the report and the results page read as a repeat measurement; renamed and added a test.
- Next: owner decides adoption; stable errors need gold review or another approach.

## 2026-11-27 (call route: stay on headless)
- Done: owner asked about calling the API with a key. Checked the claude-api reference (Haiku 5.5: adaptive thinking on by default, effort default medium on the API, non-default temperature rejected) and the official help pages: API use is billed apart from plan limits; Max includes monthly API credits that must be linked once (after 7 days), no rollover, calls stop when used up unless credits are bought or auto-reload is on.
- Decisions: keep headless for this project. No code or rule change.
- Next: effort test continues on headless (waiting for owner go-ahead).

## 2026-11-27 (effort=low smoke on defect score)
- Done: owner chose step 1. Added TASK_PARAMS score_defect_low (effort low), eval/effort_check.py; 5 posts paired (10 calls, 0 errors).
- Results: output tokens 829 -> 666 mean (lower on 5/5), call time 5.3 -> 4.6 s, input same, items correct 5/5 both. Check only, not a conclusion. CURRENT and service settings unchanged.
- Next: owner choice.

## 2026-11-27 (chwijung chat-log hooks turned on)
- Done: owner agreed to the consent notice (prompts, tool names, stop time, folder name go to chwijung; coaches and operators can view). Rebuilt the chwijung MCP outside this repo and ran `chwijung-mcp hooks install -y` in this folder; existing check_rules.py hook kept. Branch chore/chwijung-hooks created (owner's choice); uncommitted work came along; nothing committed.
- Decisions: the .claude/settings.json change and settings.json.bak stay uncommitted (this PC's absolute paths).
- Next: check with `chwijung-mcp hooks status` that queued records are sent (server receipt not yet verified).

## 2026-11-27 (measured: serial vs parallel flow)
- Done: owner asked to run it. eval/chain_timing.py runs triage() on 20 random validation defect posts both ways, alternating order, one post at a time (126 calls incl. 6 warm-up, 0 failures). Added to the unchain report.
- Results (serial -> parallel): mean 12.5 -> 9.6 s (diff -2.9, CI -3.5..-2.3), p50 12.7 -> 9.5, p95 14.9 -> 11.4 (n=20), within 10 s 1 -> 15 of 20, faster on all 20. Cost per 1k 2.084 -> 2.070 USD list. Defect items 20 -> 19/20 (one V034 over-call), symptoms 19/19 (single run each).
- Note: the earlier computed numbers (19.0 -> 14.4 s p95) came from latencies recorded at different times; the measured gap is about 3 s.

## 2026-11-27 (report: why the defect score was unchained)
- Done: owner asked for an artifact of the chained vs unchained comparison and a detailed reason. tools/data_build/v2/build_unchain_report.py builds it from stored responses (no calls); layout checked in a browser on a temporary local server (stopped by port). https://claude.ai/artifact/K2ELDMsZkPHh6PDBLmQyWf
- Note: the r4 comparison and the r13 comparison use the same two stored response sets, so they are one measurement, not two.

## 2026-11-27 (defect score unchained, r13)
- Done: analysed remaining symptom and defect errors and cost/latency. Owner allowed unchaining where there is no reason to pass the upstream output; defect score back to v1 (v3 without upstream), recorded as r13 with stored responses (0 calls). SPEC and CURRENT updated; service calls symptom and defect score together (checked).
- Results: r11 -> r13 val defect items 61 -> 62/64, boundary 18 -> 20/23 (single runs, not a claim). Same response times: flow p95 18.6 -> 14.4 s (all posts), defect posts 19.0 -> 14.4 s. Cost nearly same.
- Found: output tokens are far more than the visible JSON (defect score 945 tokens for 415 characters), likely hidden reasoning (not verified); effort is unset.
- Next: owner decision on the effort test.

## 2026-11-27 (r12: few-shot, not adopted)
- Done: v7 = v4 + six invented examples. Before running: blind rater matched all 6 labels; overlap agent found 2 VS Code-topic examples matched an evaluation post as the same request (literal test had passed) and the other 4 were close, so topics were moved to other apps (labels and overlap not re-checked by agents). eval/fewshot_echo.py. 210 calls, 0 errors. Subagent tokens about 139k.
- Results (item-exact means v4 -> v7): val 17.7 -> 17.0, boundary 10.7 -> 10.7, unseen 23.3 -> 22.7, owner 8.0 -> 9.0. Echoed example text 0; ungrounded evidence 2.9% -> 3.0%. Input tokens +46%, list cost about +22%.
- Decisions: not adopted. CURRENT unchanged (score_feature v4). Not committed.
- Next: owner chooses between label re-check, test review, or another task.

## 2026-11-27 (score_feature_v4 adopted)
- Done: owner adopted v4. CURRENT updated; r11 records the adopted combination with stored responses (0 calls) so the newest run equals CURRENT. Report.
- Decisions: adoption although boundary item-exact is a third of a post lower than v3 (score exact not lower). Only the owner-set interval excludes 0, and those posts are not unseen.
- Next: few-shot version based on v4 after owner approval. Not committed.

## 2026-11-27 (r10: refined English translation)
- Done: owner asked for a more careful translation. A Sonnet reviewer, blind to results, listed 11 scope differences between the Korean and first English text (about 58k subagent tokens); all applied as score_feature_v6. Stop rule set before running. 210 calls, 0 errors. Report.
- Results (item-exact means v4 / v5 / v6): val 17.7/16.3/16.3, boundary 10.7/9.7/11.0, unseen 23.3/22.0/22.7, owner 8.0/6.0/7.0. v6 vs v5 pooled +4.3pp (CI +1.0..+8.1); v6 vs v4 -3.8pp (CI -10.0..+1.9). Input tokens -13%.
- Decisions: not adopted; recommend ending the English experiment per the stop rule. CURRENT unchanged. Not committed.
- Next: v4 adoption decision, then few-shot.

## 2026-11-27 (r9: English system prompt experiment)
- Done: owner asked to test the claim that an English system prompt cuts cost and latency. score_feature_v5 = v4 translated; checked by a blind back-translation (about 51k subagent tokens). 210 accuracy calls + 64 paired timing calls, 0 errors. eval/lang_timing.py. Report.
- Results: input tokens -437 (-14%), output same, list-price cost $0.657 -> $0.607 per 1k feature calls; latency 4.57 -> 4.45 s mean, CI -0.61..+0.38. Item-exact means v4 -> v5: val 17.7 -> 16.3, boundary 10.7 -> 9.7, unseen 23.3 -> 22.0, owner 8.0 -> 6.0.
- Decisions: not adopted. CURRENT unchanged. Not committed.
- Next: v4 adoption decision, then few-shot.

## 2026-11-27 (leak check widened to boundary sets)
- Done: owner asked to add it. The test now compares every prompt version (system + schema) with validation, boundary and feature sets and written.jsonl (6-word shingles or a 25+ character line; preprocessor marker allowed); a detector test added. Replaces the validation_v3-only check. 23 rules tests pass. No model calls.
- Limits: literal matches only; short lines and the test set are not covered. Not committed.
- Next: v4 adoption decision, then few-shot.

## 2026-11-27 (r8: score_feature_v4 with the v5 rules; commit)
- Done: v4 replaces the reason and example boundaries with the score_v5 rule text (no examples). 210 new calls, 0 errors. Report. Owner asked to commit.
- Results (3-sample means, v3 -> v4): score val 15.7 -> 17.7, boundary 12.0 -> 12.3, unseen 22.3 -> 23.7, owner 5.3 -> 8.0; item-exact val 15.7 -> 17.7, boundary 11.0 -> 10.7, unseen 22.3 -> 23.3, owner 2.7 -> 8.0. Reason over-calls val 6 -> 0, owner 16 -> 3. Boundary B042 desired missed in 2 of 3.
- Decisions: F002/F008 keep the owner's labels. Adoption of v4 left to the owner (boundary item-exact slightly lower).
- Next: adoption decision, then few-shot.

## 2026-11-27 (score guide v5: owner chose A; blind relabel)
- Done: guide score_v5 (feature item boundaries, invented examples only). Two Sonnet raters relabelled 70 anonymized posts (58 existing + 12 owner for calibration; about 147k subagent tokens). New files validation_v6, boundary_v3, boundary_feature_v2, boundary_feature_owner_v2; stored v2/v3 responses re-scored with no calls. Report, process doc, score doc.
- Results: raters agreed with each other on all 210 items (same model; quote overlap 51% vs 67% in the previous independent round); owner reproduced 34/36. Label changes: B006 reason, F004 and F015 example. v3 means unchanged on validation, boundary, unseen score; owner set 6.3 -> 5.3 of 12 (F026 change).
- Decisions: option A (owner). Reason rule applied because all 12 owner labels fit it; owner did not answer it separately.
- Next: v4 prompt with the v5 rules as text, then few-shot.

## 2026-11-27 (owner labels for the 12 debatable feature posts)
- Done: owner labelled all 12 in the quiz; saved to the design folder and data/vscode/v2/boundary_feature_owner_v1.jsonl. score_feature v3 measured three times (48 calls, 0 errors). Report and score criteria doc.
- Results: score agreement 7/7/5 of 12; item-exact 4/4/3. desired 36/36, reason 20/36 (all: model present, owner absent), example 19/36 (11 owner present/model absent, 6 reverse). Much lower than agreement with model-made labels (these are only the debatable posts, one labeler).
- Decisions: none yet. Rule read from the labels is a proposal awaiting the owner.
- Next: owner confirms the rule.

## 2026-11-27 (new unseen feature set measured; owner few-shot condition)
- Done: 42 posts (Sonnet writer), 30 rated blind by two Sonnet raters, 27 fully agreed -> data/vscode/v2/boundary_feature_v1.jsonl; 12 debatable posts in an owner quiz (script checked with a stubbed page). score_feature v2/v3 three samples (189 calls, 0 errors). Subagent tokens about 185k.
- Results: score samples v2 22/19/21, v3 23/23/21 of 27; item-exact diff +6.2pp, CI -3.7..+18.5. Desired-behaviour over-calls 6 -> 0 on unseen posts; no misses by either version. 7 of 9 wrong item judgements were marked unsure by a rater but labelled absent.
- Owner: few-shot examples must be written so the model does not echo the example answers (saved to CLAUDE.md, NOTES 6-5, memory).
- Next: owner quiz, boundary rule, then few-shot version.

## 2026-11-27 (r7: score_feature_v3 adopted; new feature boundary set started)
- Done: v3 adds one desired_behavior sentence for vague wishes; three samples (93 calls, 0 errors). Report, score criteria doc. Started a Sonnet writer for 42 new feature-request posts (written after v3 was fixed).
- Results: val score samples v2 14/16/15 -> v3 17/15/15 (mean 15.0 -> 15.7); boundary unchanged 12/13; targeted V063/V002 wrong samples 3 -> 0; no new misses.
- Decisions: adopted by the written rule; not statistically distinguishable. CURRENT score_feature = v3. Owner approved the recommended next steps. Boundary posts are measurement data, not few-shot, and must not be copied into prompts.
- Next: blind raters, owner quiz for the two debatable categories, then measure v2/v3 on the new posts.

## 2026-11-27 (feature score repeat measurement)
- Done: eval/feature_repeat.py; score_feature v1 and v2 called twice more on the 31 feature posts with saved classify input (124 calls, 0 errors). Report and score criteria doc.
- Results: same prompt moves 13-16 of 18 on validation; v1 mean 14.0, v2 mean 15.0, so the earlier 16 vs 14 did not hold. Boundary 12/13 in all samples. 3x majority adds 0-1 post at about 3x call cost: not recommended.
- Decisions: future feature-score changes are judged on three samples per version (written into the run-eval skill).
- Next: owner approval for the vague-wish desired_behavior sentence.

## 2026-11-27 (classification v5: vague improvement wishes; r6 re-score)
- Done: owner chose option A. Guide classification_v5, validation_v5 and boundary_v2 (V040, B006, B013 cannot-judge -> feature request, score 0) by tools/data_build/v2/relabel_vague_wish.py; originals untouched. r6 re-scores the chain base with 0 calls. Reports, classification and process docs updated.
- Results, same responses old -> new labels: validation type 99 -> 100/100, whole 89 -> 90; boundary type 41 -> 43/43, whole 31 -> 33. This is the label change, not a model gain. No prompt change was needed.
- Caveats: item labels of the three posts were set by Claude after seeing the model answers; keeping B045 as cannot-judge is Claude's wording, owner to confirm. Test review must apply the same rule.
- Next: owner checks; symptom or feature-score candidate.

## 2026-11-27 (r5: score_defect_v4 not adopted)
- Done: owner picked defect score first. v4 makes the model type each action and code counts the repeated ones (87 calls, 0 errors). Analysis, report, score criteria doc.
- Results: validation repro 62 -> 63/64; boundary repro 21 -> 18/23 (real steps typed as one-time events, symptoms typed as repeated actions); defect score cost $0.868 -> $1.341 per 1k.
- Decisions: not adopted; CURRENT keeps score_defect v3.
- Found: validation labels disagree on vague wishes (V002 feature vs V040 cannot-judge); the written guide has no sentence for it.

## 2026-11-27 (chain kept as base; r4 error analysis)
- Done: owner chose to keep the chain; CURRENT switched to the chained combination. Read every r4 error on validation and boundary and grouped it per task in analysis.json; report republished.
- Findings: classification errors are all vague wishes (3/3); symptom 7/9 add one extra label; score wrong judgments are 13/14 missing -> present (repro steps from state or background, symptom text as expectation, restatement as reason or example).
- Correction: the earlier guess that upstream evidence caused the new score errors is not supported by the data.
- Next: owner picks the first change and decides the vague-wish rule.

## 2026-11-27 (r4: chaining evaluated)
- Done: r4 (146 calls) and boundary r4 (59 calls), 0 errors; analysis, report, artifact, symptom and score criteria docs, ARTIFACTS.md. Opened the test quiz in the default browser for the owner without reading it.
- Results vs unchained adopted combo (v4 labels): symptom 59 -> 59/64, defect items 62 -> 61/64, feature 15 -> 13/17, whole 91 -> 89/100; boundary whole 32 -> 31/43. Not distinguishable. Score changes mostly missing -> present. With the same r4 latencies, serial vs parallel p95 18.6 vs 14.2 s.
- Decisions: none yet on adopting the chain; CURRENT unchanged.
- Next: owner decision on the chain as base structure; owner continues the test review.

## 2026-11-27 (cross-task chaining built for the new criteria)
- Done: runner and service function support UPSTREAM (upstream JSON after the issue in the user prompt, serial calls where needed, response files keyed by upstream versions, critical-path latency). New files symptom_v2, score_defect_v3, score_feature_v2 (adopted base + one chaining paragraph). Unchained versions keep the same input and hashes. No model calls.
- Decisions: owner wants only the chain structure from the practice, not its techniques. CURRENT unchanged.
- Next: r4 and boundary r4 after the owner approves (205 calls).

## 2026-11-27 (r3: symptom_v1)
- Done: git pull (fast-forward to 8e66c76); symptom_v1 (cause and effect count as the effect only, 3 new examples); r3 (64 calls) and boundary r3 (23 calls), 0 errors; analysis.json, report published, symptom criteria doc and ARTIFACTS.md updated.
- Results: validation symptom 59 -> 61/64 but the unchanged v0 repeat run was also 61 with the same wrong ids, so no effect can be claimed there. Targeted V011 and V084 still wrong. Boundary 18 -> 21/23, no new wrong, no repeat run to compare. r3 also reverted score_defect to v1, so score differences from r2 are not from this change.
- Decisions: adoption held, CURRENT unchanged (the written rule is met against r2, but the validation gain also appears in the repeat run). Prompt examples are invented, not copied from items.
- Next: owner decision; optionally a v0 repeat on the boundary set.

## 2026-11-27 (handoff to another PC)
- Done: owner's partial review saved into data/vscode/v2/test_review.jsonl (copied without reading test text; 22 of 100 reviewed incl. blind 20); the quiz can now load a saved file (round trip checked in a fresh headless browser, identical); docs/ARTIFACTS.md; README setup for a new PC; local memory notes moved into CLAUDE.md; old-criteria agents and skills marked; commit and push of refactor/vscode.
- Next: symptom_v1; owner finishes the test review.

## 2026-11-27 (r1, r2, variation run, boundary set)
- Done: guides classification_v4 and score_v4; classify_v1, score_defect_v1/v2, score_feature_v1; runner compare/repeat/boundary; validation_v4 (6 label changes) and boundary_v1 (43 of 48 new posts) via 1 Sonnet writer + 2 blind Sonnet raters (about 275k subagent tokens). Variation run stopped once by low memory, resumed. Reports r1 https://claude.ai/artifact/Hu7iskMENqvVRXge7NVw8m , r2 https://claude.ai/artifact/TaAT9X9E3L3mJp2NXX2TBG . 41 tests pass.
- Results on v4 labels (r0 first / r0 repeat -> r1 -> r2): type 95/95 -> 99 -> 99; symptom 59/61 -> 59 -> 59 of 64; defect items 54/57 -> 62 -> 63 of 64; feature 11/12 -> 15 -> 15 of 17; whole 77/82 -> 91 -> 92. On old v3 labels whole is 82/87 -> 89 -> 90 and feature shows no gain. Boundary (43): whole 24 -> 32 -> 31. Per-issue p95 15.3 -> 16.2 -> 16.7 s (not interpretable).
- Decisions: adopted classify_v1, score_defect_v1, score_feature_v1 (CURRENT); score_defect_v2 not adopted (worse on boundary, noise-sized). Dropped the prompt examples that came from validation V099.
- Next: symptom_v1 (one phenomenon counted as two); owner decision on vague wishes ('make it better'); test review must apply the v4 rule changes.

## 2026-11-27 (per-task prompt versions)
- Done: prompts moved to prompts/rules/{task}_v0.py (SYSTEM and SCHEMA unchanged); responses stored per task version, runs record the combination; the earlier run is now r0 (experiments.csv columns changed from version to run + prompt; values unchanged). Metrics identical before and after the move; 39 tests pass; web and artifact updated. Dry count: raising only score_defect needs 67 new calls, the other tasks 0.
- Decisions (owner): version each task file on its own; one evaluation may raise several tasks.
- Next: rules change for r1 (not yet approved).

## 2026-11-27 (rules_v0 evaluated on validation_v3)
- Done: eval/rules_eval.py + rules_report.py + tests; 252 Haiku calls, 0 errors, concurrency 8. Report https://claude.ai/artifact/NAgQdde9ipdzKYxd64g8ia ; web page /results/rules (FDE+, API /api/results/rules, browser-checked); results added to the 3 rules docs. 37 tests pass.
- Results (validation, synthetic): type 97/100; type+tags 96/100; symptom exact 60/64; defect items and score 56/64; feature 14/18; end-to-end whole issue 82/100; $1.63 per 1,000 issues at list price; per-issue p95 15.3 s (26/100 within 10 s).
- Error reading (by the session, causes unverified): 20 wrong judgments; repro steps 7 (4 invented, 3 dropped), feature items over-credited 4, 판단 불가→결함 3, symptom count 2, tag 1, debatable gold 3. 4 validation items are non-English by design, but the prompts say the input is English.
- Next: rules_v1, one change, from validation errors (proposed: the repro-steps definition).

## 2026-11-27 (rules_v0 prompts and runner for the new criteria)
- Done: `prompts/rules_v0/` (4 prompts with schemas, written from guides v3/v5/v3), `service/triage_rules.py`, `tests/test_triage_rules.py`, 3 TASK_PARAMS keys. 34 tests pass. Live check on a few validation items (13 Haiku calls, predictions not scored): schemas hold; the fixed prefix is read from cache from the 2nd call, also in a new process (classify 2529, symptom 3101, score_defect 2486, score_feature 1554 tokens). Editing a system prompt left only the schema part cached.
- Decisions: v0 = rule-based prompt (owner). Proposed by the agent, not yet confirmed by the owner: route by type in code instead of passing upstream text; separate defect/feature score prompts; symptom and score_defect run in parallel; input processed like collection (no 3,200-char cut).
- Next: eval code for the new criteria, then run on validation_v3.

## 2026-11-27 (labeler gaps decided; multi-label relabel; review quiz)
- Done: guides classification_v3, symptom_v5, score_v3. 4 Sonnet raters relabeled validation (98/100 identical), 1 added a second symptom to 11 items, 1 verified them (11/11 as intended). 2 relabeled the test draft (기대 대 실제 61->32 of 65; defect scores 5/30/30 -> 22/22/21). 3 translated the 100 test items. Built and tested the review quiz. Updated 3 rules docs and the narrative doc. 11 agents, about 0.9M subagent tokens.
- Decisions (owner): narrow 기대 대 실제; multi-label symptoms; repro/defect-vs-question/AI-security/OS rules; small boundaries approved.
- Note: the main session saw test item #21 in a UI screenshot.
- Next: eval code and v0 on validation_v3; owner test review.

## 2026-11-27 (final rules, rules docs, validation and test data)
- Done: owner approved the 3 rules; finalized guides; created three per-task rules artifacts. Validation 100: design sheet, 4 Sonnet writers, 2 blind Sonnet verifiers (type 99, tags 99, symptom 100; 기대 대 실제 47/64), adjudicated. Test: 387 real candidates (curl list + search API), 6 Sonnet labelers (all quotes verbatim), selected 100 (short 기타 6, 판단 불가 1). About 1.25M subagent tokens in 12 agents. Updated CLAUDE.md, GUIDE, SPEC, run-eval skill.
- Decisions: Haiku is not used to write or label data. The main session did not read the test items.
- Next: Korean review quiz; new eval code and v0 on validation.

## 2026-11-27 (commit, hook fix, dataset plan)
- Done: hook path uses $CLAUDE_PROJECT_DIR (tested from a subfolder); committed and pushed 6cd88f7.
- Decisions: validation 100 (written by Claude) and test 100 (real, Claude drafts labels, owner reviews all, first 20 blind); proposed distribution accepted; owner asked for an explanation before confirming the 3 temporary rules.
- Next: confirm rules, then build both sets; update eval code for the new criteria.

## 2026-11-27 (guides after the combined check)
- Decisions: uncertain-blame data loss and observed-bug-with-questions are 결함; 화면이상 renamed 표시·안내이상; implied expected-vs-actual counts.
- Done: classification_v2, symptom_v4, score_v2 guides; narrative doc updated.
- Next: plan for new validation and test sets.

## 2026-11-27 (combined check result)
- Done: 2 blind Haiku raters on the combined 10; per-task comparison (about 135k subagent tokens).
- Decisions: none yet. The hook uses a relative path and failed while the shell cwd was a subfolder (files were written; hook config not changed).
- Next: owner decisions on guide gaps, then new validation and test sets.

## 2026-11-27 (combined quiz: type, symptom, score items)
- Done: picked 10 new issues by GitHub label buckets (hidden in the quiz; attachments kept as markers), translated them, built combined_v1/quiz.html.
- Decisions: owner asked for the quiz; the three open rules are applied as temporary, not approved.
- Next: 2 blind agents on the same 10, compare per task, fix guides.

## 2026-11-27 (score criteria v1)
- Decisions: 접근성·보안 definitions accepted; score items by type; defect bands require reproduction steps for 2; env needs version and OS; attachments count as evidence.
- Done: wrote score_v1/guide_score_v1.md; updated the narrative doc.
- Next: three open points (보안 tie-break, feature bands, ambiguity), then a combined check quiz; context.clean must keep an attachment marker.

## 2026-11-27 (classification guide v1)
- Decisions: 성능·안정성 is attached by code from the symptom; question vs defect = whether the text blames VS Code; 판단 불가 only when the type cannot be told.
- Done: wrote classification_v1/guide_classification_v1.md; updated the criteria narrative doc.
- Next: approve 접근성·보안 definitions, test classification on new issues, then score criteria.

## 2026-11-27 (classification: type axis decided)
- Decisions: two axes (type + attributes); types 결함, 기능 요청, 질문·도움, 판단 불가; defect vs feature by what the text claims; symptom rule: automatic actions that do not happen are 작업실패.
- Next: attribute definitions, question vs defect boundary, 판단 불가 rule.

## 2026-11-27 (guide v3 recheck; start classification criteria)
- Done: 2 blind Haiku raters on the 10 new issues: A-B 10/10, human-A and human-B 7/10. Looked up team labels for 4 issues.
- Decisions: owner wanted to move on after this check.
- Next: classification type axis; the support-request-shaped report (#338978) is its first boundary case.

## 2026-11-27 (10-item recheck quiz for guide v3)
- Done: picked 10 unused external-author issues (3 with loss words, 3 display words, 2 behavior words, 2 random; 150-4000 chars), translated them and built symptom_v3/quiz10.html. Fetched bug pages 2, 4, 6, 7 for candidates.
- Decisions: 10 items only (owner wants to move on). This is a check for obvious gaps, not a rate for all issues.
- Next: compare with 2 blind agents, then OS/area or classification criteria.

## 2026-11-27 (symptom options: merge into 화면이상)
- Done: merged 화면표시이상 and 항목안보임 into 화면이상 in guide v3 (not yet used for labeling, so edited in place).
- Decisions: owner approved the merge and the name 화면이상; it includes missing items/indicators and missing screen-reader announcements, and excludes wrong behavior.
- Next: recheck on new issues, or OS/area and classification criteria.

## 2026-11-27 (human vs agent labels on 35 issues)
- Done: saved the owner's labels, ran 2 blind Haiku raters on the English originals (about 200k subagent tokens). A-B .914 (kappa .900); human-A .743 (.702); human-B .714 (.670).
- Decisions: later the owner set 3 rules (guide v3) and proposed merging the two UI options (pending). Splits point to guide gaps: accessibility indicators, changes to user data without words like "lost", 다르게동작 boundaries, helper-process crash.
- Next: guide v3 from the owner's answers.

## 2026-11-27 (labeling sheet -> Korean quiz)
- Done: owner found the English list too uncomfortable. Translated the 35 issues (long ones condensed, marked) into human_items_ko.json and rebuilt the page as a one-question quiz with all 11 options. Fixed a bug where "<" in issue bodies was not escaped inside the data script.
- Decisions: keep all 11 options (no per-item narrowing). Agent labels for these 35 are still not generated.
- Next: compare owner labels with agent labels given the English originals; note that the two see different language versions.

## 2026-11-27 (criteria narrative doc, human labeling sheet)
- Done: created the narrative doc https://claude.ai/artifact/4hK7xok7t3JAZ84LSYAeVj (extraction written; classification and score pending). Built a local blind labeling sheet with 35 unused external-author issues, full bodies (the unlabeled-recent group had no unused external issues, so 35 not 40).
- Decisions: owner approved guide v2 (merge into 성능저하; unknown loss -> 데이터손실). Recall/precision is so far reflected only in that guide rule.
- Next: compare owner labels with guide-v2 agent labels, fix the guide; then OS options and area, classification, score. Append each decision to the narrative doc.

## 2026-11-26 (symptom option design, round 1)
- Done: fetched 450 issues via GitHub API with curl (Python SSL verify fails on this PC). 6 Haiku agents described symptoms freely (300 issues, quotes verified by code); wrote guide v1; 6 Haiku agents labeled 150 new issues in pairs: agreement .920, kappa .908. About 1.5M subagent tokens. Saved under results/vscode/design/.
- Decisions: none approved yet; guide v2 proposal is in docs/LABEL_REDESIGN.md. Issues used for design are excluded from any future test set.
- Next: owner decision, human blind labeling check.

## 2026-11-26 (reading VS Code issues to redefine labels)
- Done: with a visible Edge window driven by playwright-core from the scratchpad (the MCP tools were not loaded in the session), read 3 triage wiki pages, issue templates, SECURITY.md, 12 issue lists and 70 issue bodies; counted gold statistics. Wrote docs/LABEL_REDESIGN.md with read ranges.
- Decisions: owner fixed the new UX (see STATE) and wants labels, score criteria and extraction options redone before improving the LLM.
- Next: owner review of the draft.

## 2026-11-26 (run the pulled service on the home PC)
- Done: installed dependencies, created `.env` (no Slack webhook), new pgvector container, migrations, 4 dev accounts, API 8001 and Vite 5173. One test inquiry ("[동작 확인] ...") finished all 4 stages in 27 s (link_answer 14 s). Role check: results API 403 for user/team, 200 for fde/admin.
- Noted: the service still uses `chain-v1+score-D` (service/inquiry_service.py), not the best evaluated v4.
- Next: owner tries the UI; see STATE.

## 2026-11-26 (harness update: dataset roles and this session's rules)
- Done: owner asked to organize everything so far into the harness. Recorded the dataset roles (GUIDE, SPEC, CLAUDE.md, memory), noise and gold traps, ladder workflow (run-eval skill, eval-analyst), PRACTICE_GUIDE rewrite (.py prompts, v0-v6), label-auditor now keeps corrections and results out of its blind phase, README, NOTES 6, LEARNING_LOG 11-12.
- Decisions: no training set (no fine-tuning). The 200 golden items are treated as validation. A test set is recommended but not decided by the owner.
- Correction: error analysis on the golden set started with v3's classification rule, not v4 as said earlier.
- Next: see STATE (v7, score gold review, test set decision).

## 2026-11-26 (v4, v5, v6 toward the 90% target)
- Done: v4 adds item definitions to extraction only: OS+symptom .665/.700 (two v3 runs) -> .855 on G3, .575/.610 -> .745 on original g1, so the gain does not come from the gold edits. v5 makes score item-wise (D): no gain (QWK .906 -> .884). Items are now stored: mostly `expected` (model-only met 46) and `steps` (16). v6 adds the two-step condition to `steps`: no change (steps model-only met 18), QWK .874.
- Decisions: v4 stays the best base. Each version changed one thing; unchanged stages reused saved responses.
- Next: extract boundary sentence (v7), owner check of score gold for expected/steps, fresh holdout before claiming 90%.

## 2026-11-26 (gold G3 and unchanged v3 rerun)
- Done: owner decided that synthetic security reports describing first-hand observed behaviour have symptom "other": 11 corrections in corrections_g3.jsonl (G3 = G2 + these). Reran v3 unchanged (about 600 calls, 0 errors) and recomputed all versions under G3.
- Results (G3, first/second run): v3 classify .910/.905, extract .665/.700, score .892/.889; v0 classify .895/.895, extract .610/.650, score .556/.458. Score gain reproduced; flow p95 21-23 s, over the 10 s cap.
- Correction: the earlier statement that extraction got worse in v3 was wrong. v2 and v3 use identical extract and score prompts, so that gap was run noise.
- Next: one change from v3 aimed at speed.

## 2026-11-26 (golden set G2: gold corrections)
- Done: blind model relabel of all 200 items (agreement cls 176, symptom 119, os 195, score 165). Read the full text of 111 disputed or previously doubted items and corrected only clearly wrong labels: 40 corrections on 36 items (symptom 20, cls 8, os 3, score bits 9; 2 synthetic). Every correction has a reason and a quote that code checks against the issue text. All saved responses recomputed under g2 without model calls; board labels and eval rows resynced; report published.
- Decisions: owner asked to fix gold that is clearly wrong. Original g1 files are not edited; g2 = g1 + data/vscode/corrections_g2.jsonl. Ambiguous cases keep g1.
- Caveats: adjudicated by a model, with the relabel visible, after having seen v2 predictions for some items earlier. Symptom corrections favour prompts that state the definition (guide/v2/v3), so the extract ranking change is not evidence of improvement. Class corrections raise every version equally.
- Owner review: the owner looked at the 40 corrections and said the work was done well.
- Next: owner decision on the synthetic-security symptom policy.

## 2026-11-26 (summary of the same day's earlier work, logged late)
- Login/roles incl. fde, public board, React result pages, frontend redesign, prompt versions guide/v2/v3 as Python files, per-version change history on /results/ladder, per-evaluation report script. v2 and v3 raised score QWK on g1 (0.495 -> 0.833 / 0.848); flow latency is over the 10 s cap.

## 2026-11-26 (console, client wiring, end-to-end check)
- Done: console API (list, detail with stage inputs/outputs, tokens, tool calls; resolve). Console pages in the client (notifications, filterable list, detail with the chain shown per stage, resolve button). Live GitHub autofill verified (issues #350357, #350490, #350428 fetched). Browser run with the real model: autofill, submit, answer (no known issue cited, asks 4 follow-up questions), helpful, escalate, console, resolve. The webhook URL was empty during the check, so nothing was sent to Slack.
- Decision: the two test messages in #새-채널 stay in place (owner: not necessary to delete).

## 2026-11-26 (Slack Incoming Webhook)
- Done: owner asked for webhook and integration. Created Slack app "Demo App" in vscode_dev_dep via api.slack.com (manifest, no scopes), enabled Incoming Webhooks, authorized #새-채널. URL stored only in .env (SLACK_WEBHOOK_URL), not printed or logged. service/notify.py sends a summary card when a team escalation is made (non-blocking, skipped when no URL). Tests run with SLACK_WEBHOOK_URL empty.
- Mistake: the first test run sent a card to #새-채널 before the block was added. Also one connection-test message was sent on purpose. Both need owner confirmation before deletion.
- Next: confirm cleanup; console screens; client wiring.

## 2026-11-26 (M2 backend)
- Done: PostgreSQL tables (inquiries, runs, stage_results, tool_calls, inquiry_feedback, escalations, known_issues) with Alembic migration b864aa35df86 (creates vector extension first). Known issues load from the pool (closed, minus golden) on startup. Search excludes the sample's own number. Inquiry processing runs in a worker pool: classify -> extract -> score (D factor, unevaluated with the chain) -> link_answer (agent, <=3 tool calls). Failed stage skips the later ones. Restart marks interrupted work as failed. Escalate and feedback follow the UX decision; notifications are the in-app list.
- Checks: 6 pytest tests with a fake LLM (flow, escalate, feedback, 404/409/422, failure path). One real run with the real model: 4 stages done, 3 tool calls, answer cites a known issue. GitHub autofill fell back to the saved sample because GitHub returned 403 (rate limit) in this session.
- Decisions: public API does not show labels, OS, symptom, scores or tokens. Legacy /api/triage now writes its record to PostgreSQL.
- Next: console screens and client wiring (see STATE).

## 2026-11-26 (inquiry UX decisions)## 2026-11-26 (inquiry UX decisions)
- Done: owner decided the UX: auto answer is shown immediately; inquirer can escalate to the team and leave helpful / not helpful feedback; console notifications first (in-app), Slack later. PLAN 2-1 added; schema adds escalations and inquiry_feedback; API adds escalate, feedback and notifications. Client result page shows the actions; build passes. Industry context (Zendesk, Intercom, Jira Service Management, GitHub issue forms) was from general knowledge, not checked online.
- Next: M2 backend with these endpoints.

## 2026-11-26 (DB up, React client v0)
- Done: after reboot, PostgreSQL (pgvector/pgvector:pg16) started with docker compose; pgvector 0.8.7 verified with a distance query. React client v0 in frontend/ (Vite 8, React 19, react-router 7; pins checked against the registry): inquiry page with auto-fill button and submit, result page with stage list and 2-second polling, styles with light/dark tokens and reduced-motion support. Build and typecheck pass; browser check of the inquiry page passed.
- Note: the request mentioned frontend skills; the loaded artifact-design skill targets single Artifact pages, so only its principles (tokens, contrast, responsive, real data) were applied to the repo app. Design is a first pass and not yet the requested 'grand' level.
- Not done: backend endpoints, auto-fill from GitHub (needs the API), console screens, Vite preview of the built app.
- Next: M2 backend.

## 2026-11-26 (model rule change, Docker install)
## 2026-11-26 (plan rewritten for the service)
- Done: owner paused evaluation and set the stack and UI (SPEC 13). Rewrote PLAN.md with screens, auto-fill via the GitHub REST API (60 requests/hour without a token, checked), backend layout and API, PostgreSQL schema, RAG preparation, milestones; unapproved items are marked as assumptions. Checked tools: Node 26 and npm 11 present, Docker and PostgreSQL absent. No code changes.
- Open: PostgreSQL setup (Docker Desktop recommended), approval of assumptions, deadline, embedding model exception for RAG.
- Next: owner review, then M0-M1.

## 2026-11-26 (v0 repeat run: run-to-run noise)
- Done: reran v0 unchanged (600 calls, 0 errors, 8 workers; `eval.ladder run v0repeat`); /results/ladder shows both v0 runs and a variation table.
- Result: classify 0.865 -> 0.865 (5 answers differ), extract 0.605 -> 0.620 (23), score QWK 0.495 -> 0.398, exact 0.445 -> 0.385 (29), paired CI [-0.159, -0.040] excludes 0 although nothing changed.
- Retracted: the v1 reading that score got worse or that over-scoring grew because of chaining. Extract shifts also appear between identical runs (none->other 39 / 35 / v1 34; other->none 2 / 5 / v1 6; none among predicted feature requests 21 / 25 / v1 30). Over-scoring of 0-point issues is present in all three runs (80 / 88 / 93 of 107). Cause of the noise unverified.
- Next: decide the repeated-run adoption rule, then approve v2 prompts.

## 2026-11-26 (v1: cross-task chaining only)
- Done: owner chose to follow the class practice with chaining only as v1. Added service/chain.py (v0 prompts + a short previous-stage note; upstream output after the issue in the user prompt), `extras` in run_task, eval/ladder.py (experiments.csv with date and change note, error stop), /results/ladder, speed cap 10 s in metrics and runner.select (select not run end to end). 400 new calls, 0 errors; classify reuses v0.
- Result: extract 0.605 -> 0.610 (+0.005 [-0.035, +0.045]; fixed 9, broke 8). Score QWK 0.495 -> 0.441 (-0.054 [-0.117, +0.005]; fixed 12, broke 23). Flow p50 9.7 s, p95 11.7 s, $1.002/1k vs parallel estimate 3.8 s / 4.7 s, $0.955 (estimate, not a parallel run). Not adopted by the rule.
- Observed: extract none->other 39 -> 34 but other->none 2 -> 6; items classified as feature request answered symptom none 21 -> 30 times; items classified security 1 -> 2. Score answers rose on 31 items and fell on 7, also where extracted os was none, so the predicted lowering risk did not show. One run each; run-to-run noise unknown.
- Dropped: a draft of the class technique bundle was shown in chat and not used. Earlier ladder draft file was rejected and never saved.
- Next: owner picks v2 and its base.

## 2026-11-26 (performance metrics are accuracy, cost and speed)
- Done: owner required all three axes. metrics.cost_of now skips error rows and adds usd_per_1k and latency p50/p95; runner outputs carry them, Pareto is 3-axis, new rows record `workers`; /results/v0 (summary table, per-task tiles) and /results show them. SPEC requirement 12, GUIDE rule, eval-analyst updated. v0_summary.csv rebuilt from stored responses, no LLM calls.
- Decisions: price in llm_config.PRICE_USD_PER_MTOK ($0.10 in, $0.50 out, official pricing page, prompts up to 100K). USD is list price without cache discount or write premium (rows do not store cache-write tokens). Selection priority unchanged (accuracy tie, then cheapest); speed only breaks cost ties until the owner decides.
- Caveats: latency includes the claude -p process, excludes failed retry attempts, depends on concurrency. select/confirm paths were not run end to end after this change.
- Next: owner decides the speed rule in selection and the v1 grid plan.

## 2026-11-26 (technique recommendations redone from v0 results only)
- Done: owner asked for recommendations reasoned from the v0 results, not from stored past records. /results/v0 now shows, per task, observation -> cause hypothesis -> alternatives -> recommendation -> risk -> how to verify; the lit-response tables were removed. No LLM calls. Read: all 27 classify errors (first 420 chars), samples of score and symptom errors, OS-error clue search.
- Recommendations (untested): classify R (accessibility definition, security include/exclude), D second; score D+R; extract R after gold-label review.
- Found: 18 of the 39 symptom none->other errors are synthetic items (18 of all 22 synthetic). #33 and #164 have "Windows 11" in the body but gold os is none. Synthetic #189 and #190 describe observed behavior but gold symptom is none.
- Next: owner reviews those gold labels and chooses the v1 grid plan.

## 2026-11-26 (v0 baseline on the golden 200 and v0 results page)
- Done: ran v0 = R0F0D0P0C0A0M0 (role, label/item names, structured output only) on 200 items per task, 0 errors: classify acc 0.865 (macro-F1 0.865), score exact 0.445 / QWK 0.495, extract OS+symptom 0.605 (OS 0.955, symptom 0.635). Added /results/v0 (service/results_v0.py, static/results_v0.html): task tabs, metrics, confusion matrices, error types, technique hypotheses with counts from stored lit responses (markdown on, one run).
- Earlier incident: `eval.runner v0` fell through to the full grid before `v0` was in the mode list; it was stopped, all-error files deleted, and unknown arguments are now rejected. Mass failures had exit code 3221225794 (cause not confirmed).
- Findings: score errors are mostly over-scoring of 0-point issues (v0 prompt has no count-to-score rule). Extract mostly 'none' answered as 'other'. Classify accessibility errors did not shrink with any tested technique.
- Next: owner chooses the v1 grid plan (A: 6-factor full grid then chaining on top 5, B, C); add an error-rate stop to the runner before running it.

## 2026-11-26 (class recipe checked: few-shot + CoT + empty rule + markdown)
- Done: (a) Bugzilla-era ladder (archive/bugzilla, ablation/results/archive_v1; 100 synthetic items x 2 runs, 20 gold empty): v1 79%, rubric 80, +few-shot 79.5, +CoT 80, +empty rule 100; rubric + empty rule only 99% (out tokens 87 vs 539). v1 already had 98.75% on non-empty items, so the gain came from the empty rule. (b) On VS Code golden 200 (no empty gold): R1F1D0P0C1A1M1 0.880 and R0F1D0P0C1A1M1 0.870 vs control 0.890, not distinguishable, 0 empty answers on the 200, cost 2.1-2.4x. (c) The 20 old vague inquiries (Korean synthetic, probe only): both class recipes answer empty 20/20, control 0/20 (its schema has no empty label).
- Decisions: the earlier A=0 classify choice was made on a set that cannot measure abstention. Config not changed yet.
- Next: test the empty rule without CoT/few-shot (R0A1) and build real vague-issue items for the golden set; then revisit classify in config/selected.json.

## 2026-11-26 (similar GitHub repositories read; TF-IDF baseline)
- Done: read triage-bench (llm.py, systems/labels.py, systems/duplicates.py, README, results) and issue-triage-bench llm.py. Recomputed triage-bench duplicate metrics from its saved predictions (vscode and uv): they match its table. Its code was not run. Trust: one author, 0 stars, 15 commits in 5 days (all co-authored by Claude), not peer reviewed; use as a design reference only.
- TF-IDF + logistic regression on our golden 200 (scratch script, scikit-learn in a temp folder): same-filter pool (467, no security examples) 0.655; unfiltered pool (966, may include AI-written and advisory texts) 0.705; Haiku control 0.890. On the four non-security classes: 131/160 and 140/160 vs Haiku 140/160. Selection unchanged.
- Ideas to test (not done): 5 nearest-issue examples for classify; for known-issue linking, compare embeddings with the current IDF overlap and present links as suggestions only.

## 2026-11-26 (provisional per-task combos selected)
- Done: recomputed paired comparisons from stored responses (results/vscode/lit) on all 200, holdout 140 and real-only 178; applied the cheapest-indistinguishable-from-best rule; updated config/selected.json; one live call per task, spec ids match evaluated files.
- Decisions: classify control (R0F0D0P0C0A0M1), score rubric+decomposition (R1F0D1P0C0A0M1), extract rubric only (R1F0D0P0C0A0M1). Provisional: one run, one wording, single-model labels, markdown not compared.
- Correction: arXiv 2611.13470 already had a case (shots7+norule) before today's re-read.
- Next: see docs/STATE.md.

## 2026-11-26 (full read of two arXiv papers)
- Done: read arXiv 2602.04297 and 2611.13470 (body; figures and references not read) and recorded read range, results and our interpretation in eval/candidates.py. Neither gives a Haiku recipe, so no cases.
- Findings: 2602.04297 supports an instruction-level control and shows wording variance matters. 2611.13470's +1.2 pp compares different models, decomposition alone did not reliably help, and rules came from errors on the evaluation set.
- Next: see docs/STATE.md.

## 2026-11-26 (literature source search in Chrome)
- Done: checked sources for this project. Useful: arXiv advanced search (abstract has prompt + "issue reports" + LLM: 11 results), OpenAlex API (finds peer-reviewed venues, broad ranking), GitHub repository search. Poor: GitHub monthly trending (agent tools only), Hugging Face Papers search (mostly unrelated). DBLP showed a bot check and was not used.
- Candidates found (abstract or README only): arXiv 2611.13470, 2602.04297, issue-triage-bench, triage-bench. No cases written.
- Next: read the candidates in full; see docs/STATE.md.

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
