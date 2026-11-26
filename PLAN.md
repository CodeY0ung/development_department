# 기획 문서: VS Code 이슈 문의·트리아지 서비스

상태: **검토 대기 (2026-11-26 작성).** "요청 확정"은 프로젝트 소유자가 정한 것이고, "(가정)"은 제안일 뿐 아직 승인받지 않은 것이다.
이전 초안은 Git 이력에 있다.

## 1. 컨셉
- **문의 페이지** (요청 확정): 사용자가 VS Code에 관한 문의를 쓰면 자동 처리된 답변을 받는다.
- **개발팀 콘솔** (가정): 팀이 처리 결과(분류, 점수, 추출, 연결 이슈, 단계 기록)를 확인·수정하고 평가 결과를 본다.
- **자동 채움** (요청 확정): 버튼을 누르면 microsoft/vscode GitHub의 실제 이슈를 가져와 입력란에 채운다.
- **목적(변함 없음)**: 과제마다 맞는 프롬프트 기법을 평가로 찾아 나만의 기준을 만든다. 서비스는 그 기준을 담는 그릇이다.
- GitHub에는 아무것도 쓰지 않는다.
- 비공식 프로젝트다. Microsoft·VS Code의 로고를 쓰지 않고, 화면에 "비공식 데모"라고 표시한다.
- 로컬 실행 전용 (가정): 서버는 127.0.0.1에만 연다. LLM 호출이 로그인된 Claude Code 계정을 쓰므로 외부에 공개하지 않는다.
- 로그인 없음 (가정).

### 확정된 기술 (요청 확정)
| 영역 | 기술 |
|---|---|
| 프론트 | React |
| 백엔드 | 지금의 FastAPI 유지 |
| DB | PostgreSQL + pgvector (추후 RAG 대비) |
| LLM | 기본 `claude-haiku-5-5`, `llm_config.get_client()`만 사용 |

## 2. 처리 흐름
과제 간 체이닝이 기본 구조다 (요청 확정).

```
문의 -> 1 분류 -> 2 추출 -> 3 점수 -> 4 이슈 연결(도구) -> 5 답변 초안
```

| 단계 | 입력 | 출력 |
|---|---|---|
| 분류 | 문의 | 5개 라벨 또는 빈값 |
| 추출 | 문의 + 분류 | os, symptom |
| 점수 | 문의 + 추출 | 항목 5개 판정, 합산은 코드 (가정. 현재 v1은 모델이 점수를 직접 매겨 빠진 항목을 알 수 없다) |
| 연결 | 문의 + 위 결과 | 알려진 이슈 후보 (도구 호출 최대 3번) |
| 답변 | 위 결과 + 도구 결과 | 한국어 답변, 인용 이슈, 보충 질문 |

연결과 답변은 지금 코드에서는 하나의 에이전트 루프(`service/agent.py`)다. 화면과 DB에는 한 단계(`link_answer`)로 기록한다.

### 실패 처리
- 성공한 단계의 결과는 보존한다. 앞 결과가 필요한 단계는 `skipped`로 남긴다.
- 실패한 단계부터 다시 실행할 수 있다.
- 답변을 만들지 못하면 문의 페이지는 "접수되었으나 자동 답변을 만들지 못했습니다"를 보여 준다. 내용을 지어내지 않는다.

### 자동 답변의 안전 규칙
문의 페이지는 사람의 승인 없이 답변을 보여 주므로 다음을 지킨다.
- 도구 결과에 실제로 나온 이슈 번호만 인용한다(코드가 검증).
- 결과에 없는 원인, 수정 버전, 우회 방법, 일정은 쓰지 않는다. 코드로 검증할 수 있는 것은 번호뿐이므로 화면에 "자동 생성 답변"이라고 표시한다.
- 문의 본문과 도구 결과 속 지시문은 데이터로만 읽는다.
- 사용자 글과 GitHub 글은 화면에서 HTML로 해석하지 않는다.

### 언어
- 답변과 화면은 한국어. 문의는 영어와 한국어를 모두 받는다 (가정).
- 평가 데이터는 영어뿐이라 **한국어 문의의 정확도는 측정되지 않았다.**

## 2-1. 문의 처리 UX (2026-11-26 결정)
- **자동 답변은 바로 보여 준다.** 처리가 끝나면 문의 화면에 답변 초안을 바로 표시한다. 검토를 거치지 않는다. 그래서 답변에 "자동 생성"을 표시하고, 아래 두 탈출구를 함께 둔다.
- **"팀에 전달" (문의자가 누름).** 답변이 맞지 않거나 사람이 봐야 할 때 누른다. 누르면 문의가 `escalated`가 되고 콘솔 알림 목록에 올라간다. 문의자 화면에는 "팀에 전달했습니다. 담당자가 확인합니다"를 표시한다.
- **도움 여부 (문의자가 누름).** "도움이 됐어요" 또는 "도움이 안 됐어요"를 한 번 고를 수 있다. 결과는 평가 데이터로 쓰지 않고 운영 지표로만 쓴다.
- **콘솔 알림 (1단계, 지금 만듦).** 콘솔 상단에 새 문의와 "팀에 전달된 문의" 수를 보여 준다. 알림 목록에서 열면 상세 화면으로 간다. Slack 알림은 2단계로 나중에 붙인다(Incoming Webhook 주소를 `.env`에 넣는 방식).
- **문의자에게 보이지 않는 것:** 분류·점수·추출 값, 단계별 토큰과 시간, 프롬프트 정보는 문의자 화면에 보이지 않는다. 콘솔에만 있다.
- **상태 흐름:** `queued → processing → done`(답변 표시) 이후, 문의자가 전달하면 `escalated`(팀 검토 대기) → 담당자가 답하면 `resolved`. 실패하면 `failed`로 두고 답변 대신 재시도 안내를 보여 준다.

## 3. 화면 (React)
| 경로 | 화면 | 내용 |
|---|---|---|
| `/` | 문의 | 대표 영역, 제목·본문 입력, 자동 채움, 보내기 |
| `/inquiries/:publicId` | 처리와 답변 | 단계별 진행 표시, 답변, 연결 이슈, 보충 질문. 토큰·프롬프트 같은 내부 정보는 보이지 않는다 |
| `/console` | 이슈함 | 문의 목록, 상태·분류 필터, 점수 |
| `/console/inquiries/:id` | 상세 | 원문, 단계별 입력·출력·비용·시간, 도구 호출, 값 수정과 검토 기록 |
| `/console/eval` | 평가 | 버전별 정확도·비용·속도, 반복 실행 변동, 혼동 행렬 |

### 디자인 방향
"깔끔하고 웅장하게" (요청 확정). 구체안은 (가정):
- 짙은 남색 바탕에 파랑 계열 빛을 쓰고, 문의 화면 상단에 큰 제목의 대표 영역을 둔다. 편집기에서 따온 요소(줄 번호, 탭, 고정폭 글꼴)를 절제해서 쓴다.
- 입력 카드 하나에 시선이 모이게 한다. 처리 중에는 다섯 단계가 차례로 켜진다.
- 콘솔은 장식을 줄이고 표와 상태를 읽기 쉽게 한다.
- 키보드 조작, 포커스 표시, 색 대비, 움직임 줄이기 설정을 지원한다. 접근성 이슈를 분류하는 서비스이므로 화면도 지킨다.
- 기술 (가정): React + TypeScript + Vite, React Router. 개발 중에는 Vite 서버가 `/api`를 8001로 넘기고, 배포 때는 빌드 결과를 FastAPI가 제공한다.

## 4. 자동 채움
- 브라우저가 아니라 **서버가 GitHub 공식 REST API**로 가져온다(HTML 긁기를 하지 않는다).
- `GET /repos/microsoft/vscode/issues`에서 PR(`pull_request` 필드)과 본문이 빈 이슈를 뺀다.
- 이메일과 `@멘션`은 가리고(`tools/data_build/collect_vscode.py`의 규칙 재사용), 작성자 정보는 저장하지 않는다.
- 토큰 없이 시간당 60회(2026-11-26 응답 헤더로 확인). 한 번 받은 목록을 서버가 잠시 보관해 그 안에서 고른다. `.env`의 `GITHUB_TOKEN`은 선택이며 커밋하지 않는다.
- 골든셋 200건은 고르지 않는다. 가져온 문의는 평가 데이터에 넣지 않는다.
- 가져온 이슈가 알려진 이슈에 있으면 **검색에서 자기 자신을 뺀다.**
- 화면에 이슈 번호와 원문 링크를 보여 준다.
- API 실패나 한도 초과 때는 저장해 둔 샘플(골든셋 제외)을 쓰고 **"저장된 샘플"이라고 표시**한다.

## 5. 백엔드 (FastAPI)
평가 코드가 `service/`를 가져다 쓰므로 폴더를 옮기지 않고 늘린다.

```
service/
  app.py            앱 조립, 정적 파일
  api/              inquiries, github, console, eval 라우터
  pipeline.py       단계 순서, 앞 결과 전달, 실패 처리
  chain.py tasks.py prompts.py context.py    과제 실행(평가와 공용)
  agent.py tools.py                          이슈 연결과 답변
  github.py         자동 채움
  worker.py         백그라운드 실행(동시 실행 수 제한)
  db/               연결, 모델, 저장소 함수 (DB 접근은 여기서만)
frontend/           React
migrations/         Alembic
```

### API
| 메서드와 경로 | 용도 |
|---|---|
| `GET /api/github/sample` | 자동 채움용 이슈 하나 |
| `POST /api/inquiries` | 문의 접수. 바로 `public_id`를 돌려주고 처리는 뒤에서 한다 |
| `GET /api/inquiries/{public_id}` | 상태와 답변(공개용 필드만) |
| `GET /api/inquiries/{public_id}/events` | 단계 진행 알림(SSE) |
| `GET /api/console/inquiries` | 목록과 필터 |
| `GET /api/console/inquiries/{id}` | 실행과 단계 기록 전체 |
| `POST /api/inquiries/{public_id}/escalate` | 문의자가 "팀에 전달"을 누름. 콘솔 알림을 만든다. |
| `POST /api/inquiries/{public_id}/feedback` | 문의자의 도움 여부(`helpful`) 기록. 한 문의에 한 번. |
| `GET /api/console/notifications` | 콘솔 알림 목록(새 문의, 팀에 전달된 문의). 1단계 알림 |
| `POST /api/console/inquiries/{id}/retry` | 실패한 단계부터 다시 실행 |
| `POST /api/console/inquiries/{id}/reviews` | 사람이 고친 값과 검토 결과 |
| `GET /api/eval/...` | 평가 결과(지금의 `/api/results*` 이전) |

- 처리 시간: v1의 세 과제만 p50 9.7초, p95 11.7초였다. 연결과 답변이 더해지므로 접수와 처리를 나눈다. 전체 흐름의 시간은 아직 재지 않았다.
- 처리 대기는 DB의 상태로 관리하고 별도 큐 서버는 두지 않는다 (가정). 서버가 재시작되면 실행 중이던 건은 `interrupted`로 바꾼다.
- 입력 길이 제한과 동시 처리 수 제한을 둔다.

## 6. DB (PostgreSQL + pgvector)
(가정) PostgreSQL 16, SQLAlchemy 2 + psycopg 3, Alembic. 접속 정보는 `.env`의 `DATABASE_URL`.

| 테이블 | 주요 열 |
|---|---|
| `inquiries` | `id`, `public_id uuid`, `title`, `body`, `source`(manual, github, saved_sample), `source_number`, `source_url`, `status`, `created_at` |
| `inquiry_feedback` | `inquiry_id`, `helpful boolean`, `created_at`. 문의자가 답변에 남긴 도움 여부(운영 지표용). |
| `escalations` | `inquiry_id`, `requested_at`, `resolved_at`, `note`. 문의자가 "팀에 전달"을 누른 기록. 콘솔 알림의 원천. |
| `runs` | `id`, `inquiry_id`, `pipeline_version`, `status`, `started_at`, `finished_at`, `error` |
| `stage_results` | `id`, `run_id`, `stage`, `status`(pending, running, done, failed, skipped), `upstream jsonb`, `output jsonb`, `prompt_version`, `prompt_sha`, `in_tok`, `out_tok`, `cache_read_tok`, `latency_ms`, `error` |
| `tool_calls` | `id`, `stage_result_id`, `seq`, `name`, `args jsonb`, `result jsonb` |
| `reviews` | `id`, `stage_result_id`, `field`, `model_value jsonb`, `human_value jsonb`, `verdict`, `created_at` |
| `known_issues` | `number`(PK), `url`, `title`, `body`, `labels jsonb`, `state`, `state_reason`, `created_at`, `source_updated_at`, `content_hash` |

```
inquiries 1:N runs 1:N stage_results 1:N tool_calls
                              stage_results 1:N reviews
```

- 비용(금액)은 저장하지 않고 토큰에서 계산한다. 단가는 `llm_config.py`에만 있다.
- 프롬프트 원본은 Git의 파일과 코드에 두고 DB에는 버전과 해시만 남긴다.
- 평가 응답과 결과는 지금처럼 파일로 둔다(재현용).
- `reviews`는 모델의 답을 본 상태의 수정이므로 확인 없이 평가 정답으로 쓰지 않는다.
- 알려진 이슈 후보는 풀 1,144건 중 닫혔고 골든셋에 없는 597건이다. 닫혔다고 해결된 것은 아니므로 `state_reason`을 확인해야 한다(지금 풀에는 이 값이 없다).
- 검색은 처음에는 지금의 단어 겹침 방식을 저장소 함수 뒤에 둔다. RAG를 붙일 때 이 함수의 내부만 바꾼다.
- 옛 `data/service.db`(Bugzilla 구조, 지금 코드의 조회가 실패한다)는 지우지 않고 더 쓰지 않는다.

### RAG 대비
- 첫 마이그레이션에서 `vector` 확장만 켠다.
- 임베딩 테이블(`known_issue_embeddings`: 이슈 번호, 조각, 임베딩 모델, 벡터, 내용 해시)은 모델을 정한 뒤 만든다. 벡터 차원이 모델에 따라 다르다.
- Haiku만 써야 하던 규칙은 삭제됐다(2026-11-26). Claude의 생성 모델은 임베딩 벡터를 만드는 용도가 아니므로, RAG 단계에서 임베딩 모델(예: 로컬 공개 모델)을 따로 고른다.

## 7. 도구 (function calling)
| 도구 | 입력 | 쓰는 때 |
|---|---|---|
| `search_known_issues` | `query`, `limit`(최대 5) | 비슷한 과거 이슈 찾기 |
| `get_issue` | `number` | 후보를 자세히 확인 |
| `request_missing_info` | `fields` | 점수에서 빠진 항목의 질문 만들기 |

모두 읽기 전용이고 문의 하나에 최대 3번이다. 후보가 없으면 찾지 못했다고 답한다. 헤드리스 `claude -p`는 여러 턴의 도구 사용을 직접 지원하지 않아, 매 턴 다음 행동을 JSON Schema로 고르고 코드가 실행한다.

## 8. 평가
- 성능은 정확도·비용·속도로 보고한다. 버전은 하나씩 쌓고 체이닝이 기본이다(`docs/SPEC.md`).
- 확인된 것: v0를 바꾸지 않고 다시 실행해도 점수 QWK가 0.495에서 0.398로 달라졌고, 문항만 다시 뽑는 95% 구간은 이를 반영하지 못한다.
- 과제별 기법을 하나씩 추가한다(제안, 미승인): 점수 분해 -> 추출 루브릭 -> 분류 루브릭.
- 서비스의 점수 구조를 항목 판정으로 정하면 분해는 기본 구조가 되고, 기준 버전을 다시 재야 한다.
- 분류·추출·점수는 200건 평가, 연결·답변은 정답 데이터가 없어 소규모 직접 확인 (가정).
- 프롬프트를 골든셋 오답을 보고 쓰므로 최종 수치는 새 데이터로 확인한다.
- 정답 품질: 라벨링 때 긴 본문이 잘려 보였을 수 있다. 사람 재라벨링이 필요하다.

## 9. 진행 순서
| 단계 | 내용 | 끝났다고 보는 조건 |
|---|---|---|
| M0 | 기획 확정, PostgreSQL 실행 환경 준비 | 이 문서 승인, pgvector 확장이 켜지는 DB에 접속 |
| M1 | DB와 마이그레이션, 알려진 이슈 적재 | 빈 DB에서 명령 하나로 구성, 저장소 테스트 통과 |
| M2 | 백엔드: 체이닝 파이프라인, 부분 실패, 작업 실행, API, 자동 채움 | 모의 LLM 테스트와 실제 문의 몇 건 처리 |
| M3 | 프론트: 문의와 답변 화면 | 브라우저에서 자동 채움부터 답변까지 확인 |
| M4 | 프론트: 콘솔과 평가 화면 | 목록·상세·검토·평가 확인, 옛 화면 제거 |
| M5 | 평가로 성능 고도화 | 새 버전이 기준과 구분되지 않으면 멈춤 |
| M6 | 새 데이터로 최종 평가, 문서 정리 | `docs/SPEC.md`의 완료 기준 |

## 10. 남은 결정
1. PostgreSQL 실행 방식. 권장: Docker Desktop을 설치하고 `pgvector/pgvector` 이미지 사용. 지금 이 PC에는 Docker와 PostgreSQL이 없다.
2. 이 문서의 (가정) 승인: 개발팀 콘솔, 점수 항목 판정, 로그인 없음, 로컬 전용, 한국어 문의 허용, 연결·답변은 직접 확인.
3. 마감일과, 제출·발표에서 꼭 보여야 하는 기능.
4. (RAG 단계에서) 임베딩 모델 선택.
