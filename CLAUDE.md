# CLAUDE.md

## 개발 규칙

- 개발 중 호출하는 LLM API는 **모두 `claude-haiku-5-5` 모델만** 사용한다. Opus, Sonnet, Fable 등 다른 Claude 모델이나 타 프로바이더 모델은 사용하지 않는다.
- 모델 ID와 API 키 설정은 `llm_config.py` 한 곳에만 둔다. 다른 파일에 모델명을 하드코딩하지 않는다.
- 모든 LLM 호출은 `llm_config.get_client()`가 돌려준 클라이언트를 사용한다. `anthropic.Anthropic()`이나 `claude` 명령을 다른 곳에서 직접 호출하지 않는다.
- 호출은 **Claude Code 헤드리스 모드(`claude -p`)**로 한다. API 키(`ANTHROPIC_API_KEY`)는 쓰지 않으며, `llm_config.py`는 키 환경변수를 자식 프로세스에 넘기지 않는다. 인증은 로그인된 Claude Code 계정(Docker에서는 `CLAUDE_CODE_OAUTH_TOKEN`)으로 한다.
- `get_client()`는 `claude-haiku-5-5` 외의 모델을 요청하면 오류를 낸다.
- 모든 LLM 호출은 시스템 프롬프트와 유저 프롬프트를 분리하고 JSON Schema 구조화 출력을 쓴다. `max_tokens` 같은 호출 파라미터는 `llm_config.TASK_PARAMS`에서만 정한다(`.claude/hooks/check_rules.py`가 편집 때마다 검사한다).
- 논문·공식 문서를 근거로 케이스를 만들 때는 문서 전문을 읽는다(검색 요약만으로 만들지 않는다). 읽은 범위, 못 읽은 부분, 해석한 부분을 문서마다 `eval/candidates.py`에 적고, 읽지 못한 문서는 케이스를 만들지 않는다. 심사 여부를 확인하지 못했으면 "미확인"이라고 쓴다.
- 프로세스를 멈출 때는 이름 패턴이 아니라 포트나 PID로 한다(패턴이 셸 자신과 겹쳐 세션이 종료된 적이 있다). 임시 스크립트는 저장소 밖(스크래치패드)에 둔다.
- 시스템 프롬프트에는 바뀌지 않는 내용만 두고, 이슈 본문과 도구 결과 같은 가변 내용은 유저 프롬프트 뒤쪽에 둔다(prefix cache).

## 파일 구성

- `llm_config.py`: 모델·호출 설정의 단일 출처. `CallParams`와 `TASK_PARAMS`(과제별 max_tokens, effort, timeout, 재시도), 헤드리스 클라이언트, `client.call(system, user, schema, task)`(시스템/유저 분리, JSON Schema 구조화 출력, 캐시 토큰 기록)
- `service/prompts.py`: 기법 7개(R F D P C A M)의 프롬프트 조각과 `TaskSpec` 생성기. 서비스와 평가가 같은 명세를 쓴다
- `service/tasks.py`: 명세 하나로 이슈 하나를 처리(분류·점수·추출·합친 호출, P=1이면 2단계 연쇄)
- `service/context.py`: 컨텍스트 선별(양식 잔재 제거, 길이 예산), 배치(긴 자료 → 보조 내용 → 짧은 지시, 시스템 프롬프트는 고정해 prefix cache 유지)
- `service/tools.py`, `service/agent.py`: function calling 도구 3개(읽기 전용)와 도구 선택 루프(최대 3회, 인용 번호는 코드가 검증)
- `service/retrieval.py`: 유사 예시 검색(TF-IDF, 골든셋 제외 풀); `service/results.py`, `service/static/results.html`: 평가 결과 화면(`/results`)과 API
- `service/pipeline.py`: 과제 조합(separate / merged / gated)과 `TriageState`; `service/store.py`: 알려진 이슈(SQLite)와 문의 이력; `service/app.py`: FastAPI
- `eval/`: `data.py`(골든셋), `metrics.py`(지표), `candidates.py`(문서별 케이스와 읽은 범위), `runner.py`(스크리닝·확인·선정·문서별 비교 `sources`·호출 묶기 비교·캐시 확인)
- `config/selected.json`: 과제별 선정 조합. 평가 후 `python -m eval.runner select --apply`로 갱신
- `data/vscode/`: pool(수집 풀), golden_g1(평가 200건), labels_g1(점수·추출 정답). `tools/data_build/`: 수집·라벨링 도구
- 평가 규칙과 알려진 함정은 `docs/GUIDE.md`. Bugzilla 이전 평가 기록은 `archive/bugzilla` 브랜치(수정하지 않음)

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
