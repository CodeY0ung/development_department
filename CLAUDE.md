# CLAUDE.md

## 개발 규칙

- Claude LLM API는 **`claude-haiku-5-5`를 기본 모델**로 사용한다. 다른 모델이 필요하면 `llm_config.py`에서 정하고 `client.call(..., model=...)`로 넘긴다. 평가 결과에는 사용한 모델을 남기고, 모델이 다른 결과끼리는 구분해서 비교한다.
- 모델 ID와 API 키 설정은 `llm_config.py` 한 곳에만 둔다. 다른 파일에 모델명을 하드코딩하지 않는다.
- 모든 LLM 호출은 `llm_config.get_client()`가 돌려준 클라이언트를 사용한다. `anthropic.Anthropic()`이나 `claude` 명령을 다른 곳에서 직접 호출하지 않는다.
- 호출은 **Claude Code 헤드리스 모드(`claude -p`)**로 한다. API 키(`ANTHROPIC_API_KEY`)는 쓰지 않으며, `llm_config.py`는 키 환경변수를 자식 프로세스에 넘기지 않는다. 인증은 로그인된 Claude Code 계정(Docker에서는 `CLAUDE_CODE_OAUTH_TOKEN`)으로 한다.
- `get_client()`의 호출은 모델을 지정하지 않으면 기본 모델을 쓴다. Claude가 아닌 모델을 요청하면 오류를 낸다(헤드리스 `claude -p`는 Claude 모델만 호출한다).
- 모든 LLM 호출은 시스템 프롬프트와 유저 프롬프트를 분리하고 JSON Schema 구조화 출력을 쓴다. `max_tokens` 같은 호출 파라미터는 `llm_config.TASK_PARAMS`에서만 정한다(`.claude/hooks/check_rules.py`가 편집 때마다 검사한다).
- 논문·공식 문서를 근거로 케이스를 만들 때는 문서 전문을 읽는다(검색 요약만으로 만들지 않는다). 읽은 범위, 못 읽은 부분, 해석한 부분을 문서마다 `eval/candidates.py`에 적고, 읽지 못한 문서는 케이스를 만들지 않는다. 심사 여부를 확인하지 못했으면 "미확인"이라고 쓴다.
- 프로세스를 멈출 때는 이름 패턴이 아니라 포트나 PID로 한다(패턴이 셸 자신과 겹쳐 세션이 종료된 적이 있다). 임시 스크립트는 저장소 밖(스크래치패드)에 둔다.
- 시스템 프롬프트에는 바뀌지 않는 내용만 두고, 이슈 본문과 도구 결과 같은 가변 내용은 유저 프롬프트 뒤쪽에 둔다(prefix cache).
- 시스템 프롬프트의 정본은 `prompts/{버전}/{과제}.py`의 `SYSTEM`이다. 평가한 버전의 파일은 고치지 않고 새 버전을 만들며, 버전마다 한 가지만 바꾼다. 평가하면 보고서를 만들고(`eval.report`) 아티팩트로 게시하며 `experiments.csv`에 누적한다.
- **새 기준의 프롬프트 버전은 과제 파일마다 따로 올린다(소유자, 2026-11-27).** 폴더를 통째로 새 버전으로 만들지 않는다. 고칠 과제만 `prompts/rules/{과제}_v{다음 번호}.py`를 추가하고(평가한 파일은 고치지 않는다), 한 번의 평가에서 여러 과제를 함께 올려도 된다. 과제 파일의 새 버전 하나에는 한 가지 변경만 담는다. 평가 실행(r0, r1, …)마다 어떤 버전 조합인지 기록한다.
- 원본 정답 파일(`golden_g1.jsonl`, `labels_g1.jsonl`)은 고치지 않는다. 정답 수정은 새 수정 파일 층으로 쌓고, 정답 버전이 다른 결과는 비교하지 않는다.
- 지금의 골든셋 200건은 검증셋이다. 이 수치를 처음 보는 데이터의 성능이라고 말하지 않는다(`docs/GUIDE.md` "데이터셋의 구분"). 골든셋 문장은 프롬프트에 복사하지 않는다.

- **새 판정 기준(v2)의 정본**은 `results/vscode/design/`의 `classification_v5/`, `symptom_v5/`(증상 멀티 라벨), `score_v5/` 지침이다(평가셋 초안은 v3로 달았다). 라벨링에 쓴 지침 버전은 고치지 않고 새 버전을 만든다. 점수는 항목에서 코드로 계산한다. 위의 골든셋 200건 규칙은 예전 기준의 기록에 적용한다.
- 새 기준의 데이터는 `data/vscode/v2/`(`README.md` 먼저 읽기). **프롬프트 개선은 검증셋(`validation_v6.jsonl`)과 경계 글(`boundary_v3.jsonl`, 따로 보고)의 오답만 보고** 한다. 평가셋(`test_*`) 문장은 프롬프트에 쓰지 않고, 프롬프트를 고치는 동안 열어 보지 않는다. 평가셋 초안은 소유자 검수 전에는 정답이 아니다.
- 글 작성과 정답 라벨에는 평가 대상 모델(Haiku)을 쓰지 않는다. 사람이 직접 라벨링하거나 검수하는 작업은 한글로 번역한 퀴즈(한 화면 한 문제, 보기는 모두 표시)로 만들고, 에이전트의 답은 사람이 답하기 전에 만들거나 보여 주지 않는다.

## 소유자와 일하는 방식 (PC가 바뀌어도 유지한다)
- **few-shot 예시는 모델이 예시의 답을 그대로 출력하지 않도록 작성한다(owner, 2026-11-27).** 평가 글과 다른 상황으로 새로 짓고(Haiku로 만들지 않는다), 있음/없음 조합을 섞고, 예시를 태그로 구분해 "예시의 문장과 판정을 옮기지 말고 <issue>만 근거"라고 적는다. 평가할 때 근거에 예시 문장이 나타나는지와 판정 조합이 예시 쪽으로 쏠리는지 코드로 확인한다.
- 평가할 때마다: 보고서 생성(새 기준은 `eval.rules_report`) → 비공개 아티팩트 게시 → 과제별 기준 문서에 반영 → 웹 `/results/rules` 확인. 아티팩트 주소와 갱신 규칙은 `docs/ARTIFACTS.md`에 있다.
- 판정 기준을 정할 때마다 "기준이 만들어진 과정" 문서에 근거와 결정을 더한다. 소유자는 LLM 과제 설계를 배우는 중이라 결과뿐 아니라 이유가 필요하다.
- 문서나 논문을 근거로 하라고 하면 전문을 읽는다. 검색 요약이나 에이전트의 짧은 요약으로 만들지 않는다.
- 사람이 라벨링하거나 검수하는 작업은 한글 번역 퀴즈(한 화면 한 문제, 정의된 보기를 모두 표시)로 만든다. 보기를 미리 좁히지 않는다.
- 데이터: 검증셋은 Claude 계열(평가 대상이 아닌 모델)이 만들고, 평가셋은 실제 글에 초안을 단 뒤 소유자가 전부 검수한다(앞 20건은 블라인드).
- 평가는 메모리를 많이 쓴다(동시 8개). 백그라운드 작업이 메모리 부족으로 종료되면 임의로 다시 시작하지 않고 알린다. 다시 실행하면 저장된 응답은 건너뛴다.

## 파일 구성

- `llm_config.py`: 모델·호출 설정의 단일 출처. `CallParams`와 `TASK_PARAMS`(과제별 max_tokens, effort, timeout, 재시도), 헤드리스 클라이언트, `client.call(system, user, schema, task)`(시스템/유저 분리, JSON Schema 구조화 출력, 캐시 토큰 기록)
- `service/prompts.py`: 기법 7개(R F D P C A M)의 프롬프트 조각과 `TaskSpec` 생성기. 서비스와 평가가 같은 명세를 쓴다
- `service/tasks.py`: 명세 하나로 이슈 하나를 처리(분류·점수·추출·합친 호출, P=1이면 2단계 연쇄)
- `service/context.py`: 컨텍스트 선별(양식 잔재 제거, 길이 예산), 배치(긴 자료 → 보조 내용 → 짧은 지시, 시스템 프롬프트는 고정해 prefix cache 유지)
- `service/tools.py`, `service/agent.py`: function calling 도구 3개(읽기 전용)와 도구 선택 루프(최대 3회, 인용 번호는 코드가 검증)
- `service/retrieval.py`: 유사 예시 검색(TF-IDF, 골든셋 제외 풀); `service/results.py`, `service/static/results.html`: 평가 결과 화면(`/results`)과 API
- `service/pipeline.py`: 과제 조합(separate / merged / gated)과 `TriageState`; `service/store.py`: 알려진 이슈와 문의 이력; `service/app.py`: FastAPI
- `service/chain.py`: 버전별 명세와 과제 간 체이닝(분류 → 추출 → 점수, **예전 기준**); `prompts/{버전}/`: 시스템 프롬프트 정본
- `service/triage_rules.py`(**새 기준** 실행기): 분류 → 코드가 유형을 보고 증상·결함 항목 또는 기능 요청 항목을 부른다. 프롬프트 파일이 `UPSTREAM`을 선언하면 그 앞 단계의 모델 출력(JSON)을 유저 프롬프트의 글 뒤에 넣고(과제 간 체이닝), 응답 파일 이름에 앞 단계 버전이 붙는다. 입력 가공(`prepare_body`, 수집 때와 같은 처리), 점수와 성능·안정성 태그 계산. 프롬프트는 `prompts/rules/{classify,symptom,score_defect,score_feature}_v{번호}.py`이고, 파일 하나의 `SYSTEM`과 `SCHEMA`(캐시되는 앞부분 전체)가 한 버전이다. 새 기준에는 `context.clean`을 쓰지 않는다(이미지를 지우고 3,200자에서 자른다).
- `service/api/`(인증·문의·게시판 API), `service/auth.py`(역할 user < team < fde < admin), `service/db/`+`migrations/`(PostgreSQL), `service/inquiry_service.py`(문의 처리), `service/notify.py`(Slack), `service/board_sync.py`(골든 문항 게시), `service/users_cli.py`(계정)
- `eval/rules_eval.py`(**새 기준** 평가: 정답 유형으로 갈라 잰 과제별 성능 + 전체 흐름, 검증셋 `validation_v6`; `run`/`boundary`/`repeat`/`report`, 직전 실행과 글별 비교), `eval/rules_report.py`(보고서), `eval/feature_repeat.py`(기능 점수의 반복 측정과 3번 다수결), `eval/test_once.py`(평가셋을 합계만 재는 도구, 글별 결과를 출력하지 않음), `eval/symptom_repeat.py`(증상 두 버전의 표본 3개 비교), `eval/chain_timing.py`(순차와 병렬 흐름의 실제 시간), `eval/fewshot_echo.py`(few-shot이 예시를 베끼는지 확인), `eval/lang_timing.py`(두 프롬프트의 속도·토큰을 번갈아 짝지어 재기), `eval/feature_new.py`(새 기능 요청 경계 글 `boundary_feature_v2`), `service/results_rules.py`와 `/results/rules` 화면. 결과는 `results/vscode/rules/`(`responses/{과제}_{버전}.json`, `runs/r{번호}/`의 `run.json`(프롬프트 조합)·`summary.json`·`analysis.json`, `experiments.csv`, `reports/`)
- `service/results_ladder.py`: 버전 비교·변경 내역 API. `frontend/`: React 화면(평가 결과는 FDE 이상)
- `eval/ladder.py`(버전별 평가, 주 평가 경로), `eval/report.py`(평가 보고서 HTML), `eval/data.py`(골든셋과 정답 버전), `eval/metrics.py`(지표); `eval/runner.py`·`eval/candidates.py`·`config/selected.json`은 이전의 조합 평가
- `results/vscode/ladder/`(응답, 요약, `experiments.csv`, `reports/`), `results/vscode/audit/`(정답 검증 근거)
- `data/vscode/`: pool(수집 풀), golden_g1(200건 원본), labels_g1(점수·추출 원본 정답), corrections_g2·g3(정답 수정). `tools/data_build/`: 수집·라벨링 도구. `tests/`: pytest
- `tools/data_build/v2/`: 검증셋 설계·검사·보정과 평가셋 후보 수집·선별. 판정 기준 설계 자료와 퀴즈·비교 코드는 `results/vscode/design/`, 근거는 `docs/LABEL_REDESIGN.md`
- 문서: `docs/GUIDE.md`(평가 규칙, 데이터셋 구분, 함정), `docs/PRACTICE_GUIDE.md`(실습 기법과 버전), `NOTES.md`(보류 실험·결정), `LEARNING_LOG.md`(몰랐던 점 기록). Bugzilla 이전 평가 기록은 `archive/bugzilla` 브랜치(수정하지 않음)

## Work state management

@docs/SPEC.md
@docs/STATE.md

Claude manages these files on its own initiative. The user does not need to ask for it each time.

- **SPEC.md** (imported above) holds the goal, the requirements and the definition of done. **STATE.md** (imported above) holds the current work state. Both are read automatically at the start of every session.
- **HISTORY.md** is the append-only work log. Never import it with `@`. Read it only when past context is needed.
- When starting work, resume from the "Next" section of `docs/STATE.md`. Do not re-derive what is already recorded there.
- At the end of every step, **overwrite** `docs/STATE.md` with the current state. Keep it under 30 lines, with exactly these sections: Now (what is being worked on), Next (what to do next), Blocked (what is stuck), How to run (commands to run and verify).
- If the goal or the definition of done changes, update `docs/SPEC.md` in the same step.
- When one task is finished, add an entry at the **very top** of `docs/HISTORY.md` with: date, what was done, decisions made, and what is next.
- If any of the three files is missing, create it and show the user what was added.
