# SPEC

## Goal
A VS Code maintainer-team issue triage assistant (see `PLAN.md` for the concept), built to find, per task, the prompt-engineering combination that performs best on real data, and to finish the project with performance pushed to its maximum.

Tasks: classification (5 labels), information-completeness scoring (0-2), extraction (os, symptom), known-issue linking (function calling), reply drafting (Korean output, English input).

## Requirements
1. **Model and calls**: `claude-haiku-5-5` is the default Claude model (owner, 2026-11-26: the Haiku-only restriction was removed; another model is set in `llm_config.py` and passed per call, and results record which model was used). All calls go only via `llm_config.get_client()` (headless `claude -p`, no API key). Model id and call settings live in `llm_config.py` only.
2. **Prompt layout**: every LLM call separates the system prompt from the user prompt. Main call parameters (max tokens, temperature if supported, stop conditions, timeout) are set explicitly per task in one config place, not scattered.
3. **Prompt-engineering techniques are kept as they are**: markdown template (M), few-shot (F), decomposition (D), prompt chaining (P), CoT (C), rubric (R), refuse-on-insufficient-info (A). Implementation: `vscode/combo_v1.py`.
4. **Structured output**: every task returns JSON constrained by a JSON Schema (classification included). No regex parsing of free text.
5. **Function calling**: read-only tools `search_known_issues`, `get_issue`, `request_missing_info`, at most 3 calls per issue. Requires a multi-turn check of `llm_config.py` first.
6. **Context engineering**: select which parts of the issue and which tool results enter the prompt, decide where they are placed, and manage state across calls and chained steps.
7. **Prefix-cache-aware layout**: stable content (role, rubric, few-shot, schema) first, variable content (issue text, tool results) last, so the cacheable prefix stays identical across calls.
8. **Multi-task composition**: classify, score, extract and link can be combined into one pipeline; compare running them as separate calls versus chained or merged calls.
9. **Harness around the work**: CLAUDE.md + docs/SPEC.md, STATE.md, HISTORY.md for state; hooks, skills and subagents added where they remove repeated manual work.
10. **Evaluation drives improvement, and comes last**: build all features first, then evaluate with the golden-set rules in `NOTES.md` (3-4), improve by metrics and confusion matrices, and stop when a new version is not distinguishable from the previous one.
11. **Evidence rule**: a case that claims to follow a document (paper, official docs) must come from a full-text read of that document, with the read range, unread parts and interpretation recorded per document in `eval/candidates.py`. A document that could not be read gets no case. Never present a preprint as peer reviewed.

12. **Performance metrics**: performance is always reported on three axes: accuracy (task metrics), cost (tokens, cost index, list-price USD per 1,000 issues) and speed (per-issue latency p50, p95, mean). Comparisons, selection reports and result pages show all three. Speed is comparable only between runs with the same concurrency.
13. **Service stack and UI** (owner, 2026-11-26): React frontend, the existing FastAPI backend, PostgreSQL with pgvector (RAG comes later). A VS Code inquiry page with a clean, grand design where a user submits an inquiry and gets an automatically processed answer; an auto-fill button fetches a real issue from the microsoft/vscode GitHub issues. Screens, API and schema are in `PLAN.md` (under review; items marked as assumptions are not approved).

## 화면과 역할 (owner, 2026-11-26)
사용자는 세 부류이고, 계정마다 역할 하나를 가진다. 권한은 서버가 검사하고 화면은 같은 규칙으로 보여 준다.

| 화면 | 경로 | 문의자 user | 개발팀 team | FDE fde | 관리자 admin |
|---|---|---|---|---|---|
| 문의 작성, 내 문의, 팀 전달, 의견 | `/`, `/my`, `/inquiries/:id` | 본인 것만 | 본인 것만 | 본인 것만 | 본인 것만 |
| 게시판, 상세, 본인 글 공개 설정 | `/board`, `/board/:id` | ○ | ○ | ○ | ○ |
| 개발팀 콘솔 (처리 과정, 알림, 확인 완료) | `/console` | × | ○ | ○ | ○ |
| 글 숨기기와 해제 | `/api/team/...` | × | ○ | ○ | ○ |
| 성능 평가 결과 (v0, 버전 비교, 참고 문서) | `/results`, `/results/v0`, `/results/ladder` | × | × | ○ | ○ |
| 사용자 목록, 권한 변경 | `/admin` | × | × | × | ○ |

- 순위는 user < team < fde < admin이다. FDE는 개발팀 화면을 포함한다(순위가 위이므로). FDE만 쓰게 하려면 순위를 분리해야 한다. **확인 필요.**
- 성능 평가 화면과 `/api/results*` 데이터는 FDE 이상만 본다. 로그인하지 않으면 401, 권한이 없으면 403.
- 게시판의 골든셋 글 상세에서 버전별 예측과 정답 라벨(`eval_results`, `eval_reference`)은 FDE 이상만 본다. 다른 사용자에게는 빈 값이 간다. 게시판 목록의 분류 라벨은 골든셋 글에서 정답 라벨이므로 누구나 보게 되어 있다. 이 라벨도 숨길지 **확인 필요.**
- 문의자가 답변이 마음에 들지 않으면 "팀에 전달"을 누른다. 그러면 Slack #새-채널에 요약 카드(원문 제외)가 가고, 개발팀 콘솔에도 쌓인다.
- 평가 결과 화면은 React 페이지(`frontend/src/pages/results`)이다. 예전 FastAPI HTML 페이지(`service/static/results*.html`)는 같은 권한 검사를 받지만 아직 남아 있다.

## 데이터셋과 성능 목표
- **새 기준의 데이터 (owner, 2026-11-27).** 판정 기준을 다시 정해(`docs/LABEL_REDESIGN.md`) 예전 골든셋 200건과 v0~v6 결과는 기록으로만 남기고 직접 비교하지 않는다.
  - 검증셋 100건: Claude(세션 모델, 평가 대상 Haiku가 아님)가 실제 문의의 모양을 본떠 **직접 작성**하고 정답을 함께 정한다. 성능 개선에 쓴다.
  - 평가셋(골든셋) 100건: **실제 GitHub 글**을 Claude가 수집하고 정답 초안을 단 뒤 **소유자가 전부 검수**한다. 처음 20건은 Claude의 답을 가린 채 소유자가 라벨링해 비교한다. 개선에는 쓰지 않는다. 설계에 쓴 이슈(`results/vscode/design/excluded_from_test.json`)는 제외한다.
  - 분포(100건 기준): 유형 결함 64, 기능 요청 18, 질문·도움 12, 판단 불가 6. 결함의 증상 8개는 각 8건. 접근성 12 이상, 보안 8 이상. 난이도 쉬움 40, 보통 35, 경계 25. 보기별 최소 건수를 보장하는 분포이므로 전체 정확도는 실제 비율의 정확도가 아니다. 실제 글로 못 채우는 칸은 합성으로 채우지 않고 부족 건수를 밝힌다.
  - 확정(owner, 2026-11-27): 보안이 애매하면 붙임(허용 없는 실행·접근·노출이 일어났거나 일어날 수 있다고 말할 때만), 점수 항목이 애매하면 충족, 기능 요청 점수는 원하는 동작이 있고 3개면 2점·2개면 1점·그 외 0점. 지침의 "작은 경계"(비활성 메뉴, 음성 입력의 접근성)는 초안이다.
  - **개정(owner, 2026-11-27, 지금 적용):** 증상은 **멀티 라벨**(서로 다른 보고는 각각, 원인·결과는 하나, 지나가는 말 제외, 기타·판단불가는 단독). `기대 대 실제`는 기대를 글에 직접 적은 경우만. 재현 절차는 따라 해야 하는 행동만 셈(업데이트·설치 제외). 결함/질문은 안 되는 대상으로 구분. AI 행동의 보안은 승인·설정·범위 같은 장치를 무시했다고 말할 때만. OS는 글만으로 알 수 있으면 인정. 지침: classification_v3, symptom_v5, score_v3.
  - 평가 지표: 증상은 보기별 precision·recall과 목록 완전 일치 비율.
  - 파일과 만든 방법, 한계: `data/vscode/v2/README.md`.
- 용어와 규칙은 `docs/GUIDE.md` "데이터셋의 구분"도 본다(예전 골든셋 기준의 설명이 남아 있다). 학습셋은 필요 없다(파인튜닝 없음).
- 성능 목표(owner, 2026-11-26): "전체적으로 90% 이상". 새 기준에서 어떤 지표에 적용할지는 **미정**. recall과 precision을 보기별로 함께 보고한다.

## Definition of done
- All requirements above implemented and used by the service.
- **Cross-task chaining for the new criteria (owner, 2026-11-27):** classify -> symptom -> score: each later task receives the model output of its upstream tasks in the user prompt (`UPSTREAM` in the prompt file). Defect score receives classify and symptom, feature score receives classify. Only the chaining structure follows the class practice; its prompt techniques are not required. Owner decision 2026-11-27: the chain is the fixed base structure; later versions build on it and are compared with the previous chained run. This is a structural decision, not an adoption by the performance rule (r4 did not differ from the unchained combination and its serial p95 is longer).
- **Chain revised (owner, 2026-11-27, later the same day):** an upstream output is passed only where there is evidence or a stated rule for using it. The defect score no longer receives the symptom output (score_defect v1) and runs in parallel with the symptom call: no accuracy evidence for the input, and on the same response times the serial defect flow p95 was 19.0 s against 14.4 s parallel. Classification still routes every later call, and symptom and feature score still receive the classification output (not re-examined). This replaces the line above where they differ.
- **v0 for the new criteria (owner, 2026-11-27): `prompts/rules/*_v0.py`** is a system prompt per task written from the agreed rules (definitions, tie-break rules, ambiguity rules, evidence before judgment), not a "no technique" prompt. Techniques come in only as the rules need them. Each task file has its own version number (owner, 2026-11-27): only the task being improved gets a new file, several tasks may be raised in one evaluation run, and each new file version changes one thing, starting from validation errors. A run (r0, r1, ...) records the version combination. Adoption (owner approved 2026-11-27): the targeted errors go down and more posts are fixed than newly broken, and the boundary set is not worse than the previous version; with fewer than 6 net fixes it is recorded as adopted but not statistically distinguishable. Criteria in force since 2026-11-27 evening: classification_v5, symptom_v5, score_v5; labels validation_v6 and boundary_v3 (model labels, no human check). score_v5 (owner chose option A after labelling 12 debatable posts): asking to add a setting/option/control is not by itself an example or approach (a named setting or value, a screen position, a means of operation or another tool's behaviour is); a short when/where/purpose phrase, a constraint or a restatement is not a reason. classification_v5 (owner, 2026-11-27): a request to make a named feature or area better is a feature request even when the wanted behaviour is not concrete (the score item measures that); a complaint followed only by "fix it / look at it / do something" stays cannot-judge. This replaces "v0 = no technique" below for the new criteria; the next line is the record of the old ladder.
- Prompts improved by a version ladder (owner decision 2026-11-26, replaces the full 2^7 grid): v0 = no technique, each later version adds one change, measured on the same 200 items with `eval/ladder.py`. A version is adopted when the paired 95% interval of the primary metric is above 0 and the latency p95 of the whole chained flow is at most 10 s. v1 adds cross-task prompt chaining (classify -> extract -> score), following the class practice. Cross-task chaining is the fixed base structure (owner decision 2026-11-26): every version from v2 on builds on the chain and is compared with the previous chained version, regardless of whether v1 passed the adoption rule. v2 = v1 + a rubric for all three tasks. Compare the result with externally recommended combinations (arXiv, GitHub).
- Final evaluation reported on accuracy, cost and speed, with confidence intervals for accuracy (synthetic included / real only). Results on the current 200 items are reported as validation results.
- Bugzilla records preserved in the `archive/bugzilla` branch and worktree; main is fully VS Code based.
