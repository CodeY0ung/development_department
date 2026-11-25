# CLAUDE.md

## 개발 규칙

- 개발 중 호출하는 LLM API는 **모두 `claude-haiku-5-5` 모델만** 사용한다. Opus, Sonnet, Fable 등 다른 Claude 모델이나 타 프로바이더 모델은 사용하지 않는다.
- 모델 ID와 API 키 설정은 `llm_config.py` 한 곳에만 둔다. 다른 파일에 모델명을 하드코딩하지 않는다.
- 모든 LLM 호출은 `llm_config.get_client()`가 돌려준 클라이언트를 사용한다. `anthropic.Anthropic()`이나 `claude` 명령을 다른 곳에서 직접 호출하지 않는다.
- 호출은 **Claude Code 헤드리스 모드(`claude -p`)**로 한다. API 키(`ANTHROPIC_API_KEY`)는 쓰지 않으며, `llm_config.py`는 키 환경변수를 자식 프로세스에 넘기지 않는다. 인증은 로그인된 Claude Code 계정(Docker에서는 `CLAUDE_CODE_OAUTH_TOKEN`)으로 한다.
- `get_client()`는 `claude-haiku-5-5` 외의 모델을 요청하면 오류를 낸다.

## 파일 구성

- `llm_cls.py`: 버그 제보 문의를 4개 라벨 중 하나로 분류 (자연어 응답)
- `llm_scoring.py`: AI 문의의 정보 완성도를 0~2점으로 판정 (자연어 응답)
- `llm_extract.py`: 문의에서 asset_id·OS·증상을 추출해 클래스로 라벨링 (자연어 응답)
- `llm_answer.py`: 문의에 대한 답변 초안 생성 (알려진 이슈 검색은 코드, 답변 작성은 LLM)
- `issue_store.py`: 알려진 이슈(더미 데이터)와 문의 이력을 담는 SQLite 저장소 (`data/known_issues.json` → `data/service.db`)
