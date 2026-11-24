# 버그 제보 분류·점수·추출 평가 서비스

FastAPI 서비스 + 프롬프트 기법 조합 평가 결과 뷰어 (Claude Haiku 5.5 전용).

## 다른 PC에서 시작하기 (Docker)

1. Docker Desktop 설치
2. `git clone <저장소 주소> && cd development_department`
3. 프로젝트 루트에 `.env` 파일을 만들고 `ANTHROPIC_API_KEY=키` 한 줄 입력 (.env는 git에 올라가지 않음)
4. `docker compose up --build`
5. 브라우저: http://localhost:8001 (서비스), http://localhost:8001/results (평가 결과)

평가 스크립트 실행 예: `docker compose exec app python ablation/real_full.py`

## Docker 없이
`pip install -r requirements.txt` → `uvicorn app:app --port 8001`
