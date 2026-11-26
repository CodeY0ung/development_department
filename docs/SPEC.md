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
- 용어와 규칙은 `docs/GUIDE.md` "데이터셋의 구분"이 기준이다. 학습셋은 필요 없다(파인튜닝 없음). 지금의 골든셋 200건은 **검증셋**이다. 처음 보는 데이터로 재는 **평가셋은 아직 없다.**
- 성능 목표(owner, 2026-11-26): "전체적으로 90% 이상". 적용한 지표는 분류 정확도, 추출 OS+증상 동시 정확도, 점수 완전일치(QWK 병기)이다. 이 지표 해석은 **확인 필요**.
- 검증셋에서 90%를 넘겨도 목표 달성으로 확정하지 않는다. 평가셋을 만들어 확인할지는 **미결정**(권고).

## Definition of done
- All requirements above implemented and used by the service.
- Prompts improved by a version ladder (owner decision 2026-11-26, replaces the full 2^7 grid): v0 = no technique, each later version adds one change, measured on the same 200 items with `eval/ladder.py`. A version is adopted when the paired 95% interval of the primary metric is above 0 and the latency p95 of the whole chained flow is at most 10 s. v1 adds cross-task prompt chaining (classify -> extract -> score), following the class practice. Cross-task chaining is the fixed base structure (owner decision 2026-11-26): every version from v2 on builds on the chain and is compared with the previous chained version, regardless of whether v1 passed the adoption rule. v2 = v1 + a rubric for all three tasks. Compare the result with externally recommended combinations (arXiv, GitHub).
- Final evaluation reported on accuracy, cost and speed, with confidence intervals for accuracy (synthetic included / real only). Results on the current 200 items are reported as validation results.
- Bugzilla records preserved in the `archive/bugzilla` branch and worktree; main is fully VS Code based.
