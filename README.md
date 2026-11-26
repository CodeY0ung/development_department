# VS Code 개발팀 이슈 트리아지 어시스턴트

VS Code 저장소에 올라온 GitHub 이슈를 분류·점수·추출하고, 알려진(해결된) 이슈와 연결해 한국어 답변 초안을 만드는 FastAPI 서비스와, 과제마다 어떤 프롬프트 기법 조합이 가장 좋은지 찾는 평가 코드입니다. Claude Haiku 5.5를 기본 모델로 쓰며 Claude Code 헤드리스 모드(`claude -p`)로 호출합니다(API 키 미사용).

- 기획: `PLAN.md`, 요구사항과 완료 기준: `docs/SPEC.md`, 현재 상태: `docs/STATE.md`, 작업 이력: `docs/HISTORY.md`
- Bugzilla 데이터로 했던 이전 평가 기록은 `archive/bugzilla` 브랜치에 그대로 있습니다(수정하지 않음). 워크트리로 열려면 `git worktree add ../development_department_bugzilla archive/bugzilla`.

## 다른 PC에서 이어서 하기
1. `git clone https://github.com/CodeY0ung/development_department.git && cd development_department`
2. **`git checkout refactor/vscode`**: 원격 `master`는 아직 예전 Bugzilla 프로젝트 상태입니다. 새 작업은 이 브랜치에 있습니다.
3. Claude Code를 로그인한 상태로 이 폴더에서 실행하면 `CLAUDE.md`가 `docs/SPEC.md`와 `docs/STATE.md`를 자동으로 읽습니다. "STATE.md의 Next부터 이어서 해 줘"라고 말하면 됩니다.
4. PC마다 따로 해야 하는 것(git에 없음): `pip install -r requirements.txt`, Claude Code 로그인, 브라우저 조작이 필요하면 Playwright MCP 등록(`docs/STATE.md`의 How to run 참고).
5. 평가 결과 화면: 서버와 React 클라이언트를 켜고, FDE 이상 계정으로 로그인해 "평가 결과"를 연다.

## 구조
파일별 설명은 `CLAUDE.md`의 "파일 구성"을 본다.
```
llm_config.py      모델·호출 설정
service/           FastAPI 서비스, 인증, DB, 과제 체이닝
prompts/           버전·과제별 시스템 프롬프트(.py)
frontend/          React 화면
eval/              버전별 평가(ladder), 보고서(report), 이전 조합 평가(runner)
data/vscode/       수집 풀, 골든셋 200건(현재는 검증셋), 정답 수정 파일
results/vscode/    평가 응답, CSV, 보고서, 정답 검증 근거
.claude/           하네스: hooks, skills(run-eval, triage-smoke), agents(label-auditor, eval-analyst)
```

## 실행
1. Claude Code 설치 후 로그인(`claude` 실행 → `/login`), `pip install -r requirements.txt`. `.env.example`을 참고해 `.env`를 만들고 PostgreSQL(pgvector)을 켠다.
2. API: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`
3. 화면: `cd frontend && npm install && npx vite --host 127.0.0.1 --port 5173` → http://127.0.0.1:5173
4. 평가: `python -m eval.ladder run <버전> --note "변경 내용"`, 보고서 `python -m eval.report <버전>`

Docker: `.env`에 `CLAUDE_CODE_OAUTH_TOKEN=토큰`(호스트에서 `claude setup-token`)을 넣고 `docker compose up --build`.
