# 기획 문서: VS Code 개발팀 이슈 트리아지 어시스턴트 (초안)

상태: **초안, 확정 전.** 확정되면 이 문서를 기준으로 리팩토링한다. 미정 항목은 "열린 질문"에 모았다.
확정된 결정(2026-11-25~26): Bugzilla는 결과만 참고(수정하지 않음, 보관용 `archive/bugzilla` 브랜치 + worktree) / 알려진 이슈는 VS Code 실제 이슈 풀 / 입력 영어·출력 한국어 / 기획 확정 후 리팩토링.

## 1. 컨셉
- **사용자**: VS Code 저장소의 메인테이너(개발팀). 새 GitHub 이슈가 올라오면 이 도구로 먼저 정리한다.
- **입력**: GitHub 이슈 글(제목+본문, 영어).
- **출력**(한국어, 구조화): 분류 라벨, 정보 완성도 점수, 추출한 OS·증상, 연결된 알려진 이슈, 제보자에게 보낼 보충 요청·안내 답변 초안.
- **목적(변함 없음)**: 과제(분류·점수·추출·연결·답변)마다 어떤 프롬프트 기법 조합이 가장 좋은지 실제 데이터로 찾아 나만의 기준을 만든다. 서비스는 그 기준을 담는 그릇이다.

## 2. 기능과 과제

| 과제 | 입력 → 출력 | 구현 방식 | 평가 정답 (입력은 모두 골든셋 G1 200건) |
|---|---|---|---|
| 분류 | 이슈 → 5개 라벨(결함, 개선 요청, 성능·안정성, 접근성, 보안) 또는 빈값 | structured output(enum) | 이슈 라벨에서 온 `cls` (golden_g1.jsonl) |
| 점수 | 이슈 → 체크리스트 5항목(env, steps, expected, timing, error) 충족 → 0~2점(코드가 계산) | structured output(boolean 5개) | 직접 라벨링한 `bits` (labels_g1.jsonl) |
| 추출 | 이슈 → os, symptom | structured output(enum) | 직접 라벨링한 `os`, `symptom` (labels_g1.jsonl) |
| 연결 | 이슈 → 알려진 이슈 후보 | **function calling**(검색 도구) | 신규 필요(아래 4장) |
| 답변 | 위 결과 → 보충 요청·안내 초안(한국어) | LLM 작성 + 코드 검증 | 신규 필요(기준 정의부터) |

공통 원칙: 모델은 `claude-haiku-5-5`만, 호출은 `llm_config.get_client()`만, 점수는 모델이 아니라 코드가 계산, 이슈 본문 속 지시문은 데이터로만 읽는다.

## 3. 기법 평가 구조 (지금 하는 일)
- 요인 7개 전수 조합: M(마크다운), F(Few-shot), D(Decomposition), P(Prompt Chaining), C(CoT), R(Rubric), A(정보 부족 시 답변 불가). 과제당 128개. 구현은 `vscode/combo_v1.py`.
- 스크리닝 60건 → 과제별 상위 5개 → 홀드아웃 140건 확인. 이후 상위 조합만 버전업(골든셋 규칙은 NOTES.md 3-4).
- **구조화 출력 전환(미적용)**: 분류가 아직 자연어 + `최종 라벨:` 줄이다. 점수·추출처럼 도구 스키마로 받도록 바꾼다. 바꾸면 분류 조합이 달라지므로 전수 평가를 다시 돌리기 전에 반영한다.
- 외부 추천 조합(arXiv, GitHub) 조사 후 전수 결과와 비교하는 트랙은 별도로 진행한다.

## 4. Function Calling 기획
### 도구(읽기 전용, 처음엔 3개)
| 도구 | 입력 | 출력 | 쓰는 때 |
|---|---|---|---|
| `search_known_issues` | `query: string`, `limit: int(≤5)` | 이슈 번호, 제목, 상태, 요약 목록 | 이슈와 비슷한 해결된 이슈를 찾을 때 |
| `get_issue` | `number: int` | 제목, 본문 일부, 라벨, 링크 | 후보를 자세히 확인할 때 |
| `request_missing_info` | `fields: enum[]`(os, version, steps, expected, error 등) | (코드가 제보자용 질문 문장 틀을 채워 반환) | 점수 항목이 비어 정보가 부족할 때 |

### 호출 정책
- 한 이슈당 도구 호출 최대 3번. 후보가 없으면 "찾지 못했다"고 답하고 지어내지 않는다.
- 답변에 인용한 이슈 번호는 코드가 실제 검색 결과에 있는지 검증한다(현재 `llm_answer.py` 방식 유지).
- 도구 결과는 데이터로만 취급한다(인젝션 방어). 쓰기 도구는 만들지 않는다.

### 데이터
- 알려진 이슈 = `vscode/data_raw/vscode_pool.jsonl`(1,144건)에서 골든셋 G1 200건을 뺀 해결된 이슈. DB는 `known_issues` 테이블에 넣는다.
- 한국어 번역·요약은 **미리 만들어 저장하지 않고**, 필요하면 출력 시점에만 한국어로 쓴다(입력은 영어 원문).
- 검색은 지금처럼 코드(IDF 가중 겹침)로 시작한다. 임베딩 검색은 나중 과제.

### 평가(도구 호출)
- 도구 선택 정확도, 인자 적절성(검색어가 이슈 핵심을 담았는가), 최종 연결 정확도(정답 링크를 찾았는가), 호출 횟수.
- **정답 데이터 아이디어**: GitHub의 `*duplicate` 이슈는 "Duplicate of #N"으로 정답 링크를 갖고 있다. 지금 골든셋 수집은 duplicate를 제외했으므로, 연결 평가용으로 duplicate 이슈를 별도 수집해 쓸 수 있다. (실현 가능성은 수집해서 확인해야 한다.)

## 5. 안전·품질 규칙
- 모든 과제: 근거 없는 추측 금지, 정보 부족은 빈값·없음·미충족으로.
- 답변: 목록에 없는 원인·수정 버전·일정은 쓰지 않는다. 사과는 한 번.
- 개인정보: 수집한 GitHub 이슈는 공개 데이터지만 작성자 ID 등은 저장하지 않는다.

## 6. 폴더 구조 (구현됨)
```
development_department/            master 브랜치(VS Code 개발팀 컨셉; 작업은 refactor/vscode 브랜치에서 한 뒤 합친다)
  PLAN.md  README.md  CLAUDE.md  NOTES.md  LEARNING_LOG.md
  llm_config.py                    모델·호출 설정 단일 지점 (CallParams, TASK_PARAMS, client.call)
  service/                         prompts  tasks  context  tools  agent  pipeline  store  config  app  static/
  eval/                            data  metrics  runner
  config/selected.json             과제별 선정 조합
  data/vscode/                     pool, golden_g1, labels_g1, label_targets
  results/vscode/                  v0 참고 수치, v1 조합 평가(아직 비어 있음), screen_idx.json
  tools/data_build/                수집·골든셋 생성·라벨링 도구
  docs/                            SPEC  STATE  HISTORY  GUIDE  LABELING_GUIDE
  .claude/                         settings.json(hooks), hooks/, skills/, agents/
../development_department_bugzilla/  git worktree (branch: archive/bugzilla) = Bugzilla 평가 상태 그대로 보관, 수정하지 않음
```

## 7. 리팩토링 순서와 진행
1. (완료) `archive/bugzilla` 브랜치 + 워크트리. **원격 push는 아직 안 함**(확인 대기).
2. (완료) 새 폴더 구조로 이동, Bugzilla 전용 코드·데이터·결과 삭제(보관 브랜치에 있음).
3. (완료) 서비스 과제 코드를 `service/`로 재작성: 시스템/유저 분리, JSON Schema 구조화 출력(분류 포함), 과제별 호출 파라미터, 컨텍스트 선별·배치, prefix cache 배치, 과제 조합(separate/merged/gated).
4. (완료) 평가 코드를 `eval/`로 정리: 7개 요인 전수 조합(과제당 128), 스크리닝→확인→선정, 호출 묶기 비교, 캐시 확인. 같은 `service.tasks.run_task`를 쓴다.
5. (완료) function calling: 도구 3개와 도구 선택 루프. 헤드리스 `claude -p`는 모델이 도구를 골라 쓰는 다중 턴을 직접 지원하지 않아, 매 턴을 "다음 행동을 JSON Schema로 고르는 호출"로 만들고 코드가 도구를 실행해 결과를 덧붙이는 방식으로 구현했다(8장 1번 해결).
6. (완료) 하네스: PostToolUse hook(LLM 호출 규칙 검사), skills(run-eval, triage-smoke), subagents(label-auditor, eval-analyst).
7. (다음) 평가 실행 -> 선정 -> 개선 루프 -> 최종 평가. 평가는 맨 마지막(SPEC 10번).

## 8. 열린 질문
1. (해결) 헤드리스는 다중 턴 도구 사용을 직접 지원하지 않아 "행동 선택 JSON + 코드 실행 + 결과 덧붙이기" 루프로 구현했다. 남은 질문: 다른 환경에서 네이티브 tool use를 쓸지.
2. 연결·답변 과제의 정답 데이터를 어떻게 만들지(duplicate 수집 여부).
3. 답변 초안의 "좋음"을 무엇으로 볼지(번호 정확성, 정보 요청의 적절성 등 규칙 기반 지표 + 사람이 보는 소수 샘플).
4. 결과 화면(`results.html`)을 Bugzilla 탭 없이 VS Code 전용으로 새로 만들지.
5. 한국어 출력 범위: 라벨 이름은 지금처럼 한국어 고정으로 둘지.
6. 점수·추출 정답(`labels_g1.jsonl`)은 한 모델이 라벨링했다. 평가 마무리 전에 사람이 40~50건을 독립 재라벨링해 일치도(κ, QWK)를 구하고, 결과 보고에 "정답은 모델 라벨링 기준" 한계를 적는다.
