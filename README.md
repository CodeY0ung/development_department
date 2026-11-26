# VS Code 개발팀 이슈 트리아지 어시스턴트

VS Code 저장소에 올라온 GitHub 이슈를 분류·점수·추출하고, 알려진(해결된) 이슈와 연결해 한국어 답변 초안을 만드는 FastAPI 서비스와, 과제마다 어떤 프롬프트 기법 조합이 가장 좋은지 찾는 평가 코드입니다. Claude Haiku 5.5 전용이며 Claude Code 헤드리스 모드(`claude -p`)로 호출합니다(API 키 미사용).

- 기획: `PLAN.md`, 요구사항과 완료 기준: `docs/SPEC.md`, 현재 상태: `docs/STATE.md`, 작업 이력: `docs/HISTORY.md`
- Bugzilla 데이터로 했던 이전 평가 기록은 `archive/bugzilla` 브랜치에 그대로 있습니다(수정하지 않음). 워크트리로 열려면 `git worktree add ../development_department_bugzilla archive/bugzilla`.

## 다른 PC에서 이어서 하기
1. `git clone https://github.com/CodeY0ung/development_department.git && cd development_department`
2. **`git checkout refactor/vscode`**: 원격 `master`는 아직 예전 Bugzilla 프로젝트 상태입니다. 새 작업은 이 브랜치에 있습니다.
3. Claude Code를 로그인한 상태로 이 폴더에서 실행하면 `CLAUDE.md`가 `docs/SPEC.md`와 `docs/STATE.md`를 자동으로 읽습니다. "STATE.md의 Next부터 이어서 해 줘"라고 말하면 됩니다.
4. PC마다 따로 해야 하는 것(git에 없음): `pip install -r requirements.txt`, Claude Code 로그인, 브라우저 조작이 필요하면 Playwright MCP 등록(`docs/STATE.md`의 How to run 참고).
5. 결과 화면: 서버를 켜고 http://127.0.0.1:8001/results (분류·점수·추출·참고 문서 탭, 혼동 행렬).

## 구조
```
llm_config.py      모델·호출 설정의 단일 출처 (CallParams, TASK_PARAMS, 헤드리스 클라이언트, 구조화 출력)
service/           서비스: prompts(기법 조합 명세와 변형) tasks(과제 실행) context(컨텍스트 선별·배치) retrieval(유사 예시 검색) tools·agent(function calling) results(결과 화면 API) static/results.html
                   pipeline(과제 조합, 상태) store(SQLite 알려진 이슈) app(FastAPI) static/
eval/              평가: data(골든셋) metrics(지표) candidates(문서별 케이스와 읽은 범위) runner(스크리닝·확인·선정·문서별 비교 sources·호출 묶기 비교·캐시 확인)
config/selected.json   과제별 선정 조합(평가 후 갱신)
data/vscode/       pool(수집 풀), golden_g1(평가 200건), labels_g1(점수·추출 정답)
results/vscode/    평가 응답과 CSV (v0 참고 수치, v1 조합 평가)
tools/data_build/  데이터 수집·골든셋 생성·라벨링 도구
.claude/           하네스: hooks(규칙 검사), skills(run-eval, triage-smoke), agents(label-auditor, eval-analyst)
```

## 실행
1. Claude Code 설치 후 로그인(`claude` 실행 → `/login`), `pip install -r requirements.txt`
2. 서비스: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001` → http://127.0.0.1:8001
3. 평가: `EVAL_WORKERS=32 python -m eval.runner <screen|confirm|select|all|compose|cache_probe|smoke>` (자세한 설명은 `eval/runner.py` 머리글)

Docker: `.env`에 `CLAUDE_CODE_OAUTH_TOKEN=토큰`(호스트에서 `claude setup-token`)을 넣고 `docker compose up --build`.
