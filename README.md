# 버그 제보 분류·점수·추출 평가 서비스

FastAPI 서비스 + 프롬프트 기법 조합 평가 결과 뷰어. Claude Haiku 5.5 전용이며 Claude Code 헤드리스 모드(`claude -p`)로 호출합니다(API 키 미사용).

## 다른 PC에서 시작하기 (Docker)

1. Docker Desktop 설치
2. `git clone <저장소 주소> && cd development_department`
3. 호스트에서 `claude setup-token`을 실행해 장기 토큰을 만들고, 프로젝트 루트의 `.env`에 `CLAUDE_CODE_OAUTH_TOKEN=토큰` 한 줄을 넣는다 (.env는 git에 올라가지 않음)
4. `docker compose up --build`
5. 브라우저: http://localhost:8001 (서비스), http://localhost:8001/results (평가 결과)

평가 스크립트 실행 예: `docker compose exec app python ablation/real_full.py`

## Docker 없이
Claude Code를 설치하고 로그인한 뒤(`claude` 실행 → `/login`) `pip install -r requirements.txt` → `uvicorn app:app --port 8001`
