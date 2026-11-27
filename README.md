# VS Code 개발팀 이슈 트리아지 어시스턴트

VS Code 저장소에 올라온 GitHub 이슈를 분류·점수·추출하고, 알려진(해결된) 이슈와 연결해 한국어 답변 초안을 만드는 FastAPI 서비스와, 과제마다 어떤 프롬프트 기법 조합이 가장 좋은지 찾는 평가 코드입니다. Claude Haiku 5.5를 기본 모델로 쓰며 Claude Code 헤드리스 모드(`claude -p`)로 호출합니다(API 키 미사용).

- 기획: `PLAN.md`, 요구사항과 완료 기준: `docs/SPEC.md`, 현재 상태: `docs/STATE.md`, 작업 이력: `docs/HISTORY.md`
- Bugzilla 데이터로 했던 이전 평가 기록은 `archive/bugzilla` 브랜치에 그대로 있습니다(수정하지 않음). 워크트리로 열려면 `git worktree add ../development_department_bugzilla archive/bugzilla`.

## 다른 PC에서 이어서 하기
1. `git clone https://github.com/CodeY0ung/development_department.git && cd development_department`
2. **`git checkout refactor/vscode`**: 원격 `master`는 아직 예전 Bugzilla 프로젝트 상태입니다. 새 작업은 이 브랜치에 있습니다.
3. Claude Code를 로그인한 상태로 이 폴더에서 실행하면 `CLAUDE.md`가 `docs/SPEC.md`와 `docs/STATE.md`를 자동으로 읽습니다. "STATE.md의 Next부터 이어서 해 줘"라고 말하면 됩니다.
4. PC마다 따로 해야 하는 것(git에 없음):
   - `python -m pip install -r requirements.txt -r requirements-dev.txt` (Python 3.12에서 확인)
   - Claude Code 설치와 로그인. **평가는 `claude` 명령(헤드리스)을 부르므로 로그인이 필요하다.**
   - `.env`: `.env.example`을 복사해 `POSTGRES_PASSWORD`, `DATABASE_URL`, `JWT_SECRET`을 채우고, 로컬 개발이면 `DEV_LOGIN=1`
   - DB: `docker compose up -d db` → `python -m alembic upgrade head`. 계정은 DB에 있어 PC마다 다시 만든다. `dev-user@example.com`, `dev-team@example.com`, `dev-fde@example.com`, `dev-admin@example.com`을 화면에서 가입하면 개발용 빠른 로그인 버튼이 그 계정의 역할을 맞춘다
   - 화면: `cd frontend && npm install`. Node 22.11에서는 Vite 8이 뜨지 않아 `npm install --no-save --force @rolldown/binding-win32-x64-msvc@1.2.19`가 필요했다(Node 22.12 이상 권장)
   - 브라우저 조작이 필요하면 Playwright MCP 등록
5. **평가셋 검수를 이어서 하려면** `data/vscode/v2/review/quiz.html`을 열고 "저장한 파일 불러오기"에서 `data/vscode/v2/test_review.jsonl`을 고른다. 브라우저의 진행 기록은 PC를 옮겨 가지 않는다. 저장한 새 파일은 같은 위치에 덮어쓰고 커밋한다. 고르다 만(확인을 누르지 않은) 답은 저장되지 않는다.
   - 전체 검사(`python -m pytest tests -q`)는 `.env`와 실행 중인 DB가 필요하다. 그 전에는 `python -m pytest tests/test_rules_eval.py tests/test_triage_rules.py -q --noconftest`로 평가 코드만 확인할 수 있다
6. 평가 결과 화면: 서버와 React 클라이언트를 켜고, FDE 이상 계정으로 로그인해 "평가 결과"를 연다(`/results/rules`). 아티팩트 주소는 `docs/ARTIFACTS.md`.
7. Claude의 로컬 메모리(`~/.claude/projects/...`)는 git에 없다. 유지할 내용은 `CLAUDE.md`에 옮겨 두었다.

## 구조
파일별 설명은 `CLAUDE.md`의 "파일 구성"을 본다.
```
llm_config.py      모델·호출 설정
service/           FastAPI 서비스, 인증, DB, 과제 체이닝
prompts/           시스템 프롬프트(.py). 새 기준: rules/{과제}_v{번호}.py, 예전 기준: v0~v6
frontend/          React 화면
eval/              새 기준 평가(rules_eval, rules_report), 예전 평가(ladder, report, runner)
data/vscode/       v2/: 새 기준의 검증셋·경계 글·평가셋 초안(README 먼저). 그 밖은 예전 골든셋 200건
results/vscode/    평가 응답, CSV, 보고서, 정답 검증 근거
.claude/           하네스: hooks, skills(run-eval, triage-smoke), agents(label-auditor, eval-analyst)
```

## 실행
1. Claude Code 설치 후 로그인(`claude` 실행 → `/login`), `pip install -r requirements.txt`. `.env.example`을 참고해 `.env`를 만들고 PostgreSQL(pgvector)을 켠다.
2. API: `python -m uvicorn service.app:app --host 127.0.0.1 --port 8001`
3. 화면: `cd frontend && npm install && npx vite --host 127.0.0.1 --port 5173` → http://127.0.0.1:5173
4. 평가(새 기준): `python -m eval.rules_eval run r3 --use symptom=v1 --note "변경 내용"`, 경계 글 `python -m eval.rules_eval boundary r3`. 예전 기준은 `python -m eval.ladder run <버전>`

Docker: `.env`에 `CLAUDE_CODE_OAUTH_TOKEN=토큰`(호스트에서 `claude setup-token`)을 넣고 `docker compose up --build`. 화면은 http://127.0.0.1:5173 (`web` 서비스), API는 8001 포트다.
