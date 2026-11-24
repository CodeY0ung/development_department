# CLAUDE.md

## 개발 규칙

- 개발 중 호출하는 LLM API는 **모두 `claude-haiku-5-5` 모델만** 사용한다. Opus, Sonnet, Fable 등 다른 Claude 모델이나 타 프로바이더 모델은 사용하지 않는다.
- 모델 ID와 API 키 설정은 `llm_config.py` 한 곳에만 둔다. 다른 파일에 모델명을 하드코딩하지 않는다.
- 모든 LLM 호출은 `llm_config.get_client()`가 돌려준 클라이언트를 사용한다. `anthropic.Anthropic()`을 직접 만들지 않는다.
- API 키는 프로젝트 루트의 `.env`(`ANTHROPIC_API_KEY`)에서만 읽는다. 시스템 환경변수에 다른 키가 있어도 `.env`가 우선하며, 코드에 직접 넣지 않는다.
- `get_client()`는 `claude-haiku-5-5` 외의 모델을 요청하면 오류를 낸다.

## 파일 구성

- `llm_cls.py`: 버그 제보 문의를 4개 라벨 중 하나로 분류 (자연어 응답)
- `llm_scoring.py`: AI 문의의 정보 완성도를 0~2점으로 판정 (자연어 응답)
- `llm_extract.py`: 문의에서 asset_id·OS·증상을 추출해 클래스로 라벨링 (자연어 응답)
