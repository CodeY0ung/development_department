# 인수인계 문서 (다른 PC·새 세션에서 이어서 작업하기)

이 문서만 읽으면 새 세션이 지금까지의 맥락과 다음 할 일을 파악하도록 쓴 문서다.
읽는 순서: **HANDOFF.md → CLAUDE.md → NOTES.md → LEARNING_LOG.md**. (마지막 갱신은 문서 맨 아래 "갱신 기록" 참고)

---

## 1. 프로젝트 한 줄 요약
버그 제보를 **분류·점수·추출**하고 알려진 이슈와 연결하는 FastAPI 서비스를 만들면서, 과제(분류, 점수, 추출)마다 **어떤 프롬프트 엔지니어링 기법 조합이 가장 좋은지** 실제 데이터로 찾는다.
목적: FDE로 일할 때 도메인·기능별 시스템 프롬프트를 쓸 **나만의 기준**을 갖기 위함이다. AI가 골라 준 프롬프트를 그대로 따르면 의도와 다른 방향으로 갈 수 있기 때문이다.

## 2. 반드시 지킬 규칙
- **모델은 `claude-haiku-5-5`만** 쓴다. 호출은 모두 `llm_config.get_client()`로 하고(Claude Code 헤드리스 `claude -p`), **API 키는 쓰지 않는다.** 다른 파일에 모델명을 하드코딩하지 않는다. (CLAUDE.md)
- 평가·시험 데이터는 **실제 데이터만** 쓴다. 합성 데이터는 개발용 보강에만 쓸 수 있고 시험에는 쓰지 않는다.
- **골든셋 규칙**(NOTES.md 3-4): 개발용 데이터로 오답을 보고 고친다 → 골든셋(고치는 동안 안 본 데이터)에서 한 번 재서 진짜 성능을 본다. 시험 결과를 보고 고쳤다면 그 골든셋은 개발용으로 편입하고 새 골든셋을 만든다. 구간이 0을 크게 벗어나면 큰 개선, 애매하면 같은 프롬프트로 새 150건을 더 재서 합친다. 새 버전이 이전 버전과 구간으로 구분되지 않으면 멈춘다.
- **few-shot 예시를 개발용 문항에서 베끼지 않는다.** 점수만 오른다(분류 v6 90.9% → 예시 교체 v7 88.8%).
- 반복 개선은 **선정 조합 하나로만** 돌린다. 후보 5개 전체를 다시 부르는 명령을 섞지 않는다(시간 낭비로 지적받음).
- 커밋 메시지는 **한글**, git 사용자는 로컬 설정(wooyounglee). 사용자가 요청할 때만 커밋·푸시한다. 서브에이전트를 사용자 동의 없이 다시 띄우지 않는다.
- 비밀 정보(`.env`, 토큰, 키)는 커밋하지 않는다(.gitignore에 반영됨).

## 3. 두 개의 데이터 트랙

### 트랙 A. Bugzilla (완료 · 보관)
- 출처: Mozilla Bugzilla REST API. 분류 정답 = Bugzilla `type`(defect→결함, enhancement→개선 요청, task→작업). 점수·추출 정답은 직접 라벨링한 290건(`ablation/data_raw/labels_all_multi.jsonl`, 기준은 `LABELING_GUIDE.md`).
- 조합 평가: 분류 48, 점수 17, 추출 64 = 129개 조합, 스크리닝 60건 → 상위 5개를 홀드아웃에서 확인. 결과 `ablation/results/real_full/`, 화면 `/results`.
- 프롬프트 개선: 조각 단위 버전 관리. 분류 v1~v7, 점수·추출 v1~v4. 골든셋 G1(분류 `cls_test.jsonl`), G2(분류 `cls_test2.jsonl`, 점수·추출은 홀드아웃 홀수 98~103건 재사용).
- 골든셋 G2 결과(분류, 선정 조합 `R1E0F1M0Cnone`): v1 65.7%, v2 71.0%(v1 대비 +5.3%p 유의), v4 69.7%(구분 불가). 개발용은 v1 78.7% → v4 86.3%, v7 88.8%로 격차가 큼(개발용 과적합 신호).
- 이 트랙은 비교 기준으로 남겨 두고 더 개선하지 않는다.

### 트랙 B. VS Code 이슈 (진행 중) ← **지금 작업하는 곳**
- 출처: `https://github.com/microsoft/vscode/issues` (GitHub API, 토큰 없이 시간당 60회 한도에 맞춰 대기).
- **새 구조의 원칙**(사용자 확정):
  1. 분류·점수·추출이 **같은 골든셋**으로 평가한다.
  2. **v0** = 프롬프트 엔지니어링 기법을 전혀 쓰지 않은 날것의 시스템 프롬프트. "기법 전엔 이만큼 낮다"를 보여 주는 참고 수치일 뿐 기준이 아니다.
  3. **v1** = 기법별 조각의 첫 상태. 기법을 넣고 뺀 **모든 경우의 수**(분류 48, 점수 17, 추출 64)를 평가한 데이터가 실제 기준이다.
  4. 평가 방식: **스크리닝 60건**으로 조합 전체를 훑어 과제별 **상위 5개**를 뽑고, **나머지(홀드아웃)** 에서 최고 조합을 정한다.
  5. 그다음 첫 골든셋을 **개발용 데이터로 쓰면서** 상위 5개 조합의 시스템 프롬프트만 계속 버전업(v2, v3, …)한다. 목표는 평가 지표와 혼동 행렬이 매끄러워질 때까지 올리는 것.
  6. Bugzilla에서 다듬은 조각(v2~v7)은 가져오지 않는다. VS Code는 **v1부터 새로** 쌓는다. 버전 기록은 **별도 이름 공간**(`prompt_versions_vscode`, 아직 안 만듦)에 둔다.
- 분류 클래스 5개와 정답 규칙(이슈 라벨, 위가 우선):

  | 클래스 | 이슈 라벨 |
  |---|---|
  | 보안 | `security` |
  | 성능·안정성 | `perf` 또는 `freeze-slow-crash-leak` |
  | 접근성 | `accessibility` |
  | 결함 | `bug` |
  | 개선 요청 | `feature-request` |

  `bug`+`feature-request`가 함께 붙은 이슈, `*duplicate`·`invalid`, PR, 본문 100자 미만은 제외.
- 골든셋 G1(`vscode/data/golden_g1.jsonl`, 178건): 결함 40, 개선 요청 40, 성능·안정성 40, 접근성 40, **보안 18**.
  - 제외한 것: Copilot 등 AI가 작성한 글, 팀이 쓴 취약점 공지(CVE 안내문, 문장 자체가 보안임을 드러냄), 릴리스 검증용 "Testing #…" 글. 이 때문에 보안은 공지가 아닌 이슈가 적어 18건뿐(균등 깨짐, 보안 지표는 신뢰도 낮음).
  - 양식 머리글 제거: HTML 주석(`bug_report_template` 같은 정답 누수 문구 포함)과 "Steps to reproduce" 같은 제목만 있는 줄을 걷어냈다. **본문의 사실(버전, OS 값, 재현 단계, 오류 문구)은 지우지 않았고** 정답(OS, 증상)은 원문 기준이다.
  - 본문 길이 상한 3,200자(평균 약 1,080자로 Bugzilla 평균 약 620자보다 길다).
  - 한계: 정답이 라벨에서 정해지므로 라벨이 틀리면 정답도 틀린다. 클래스마다 본문 길이가 달라 길이로 추측할 수 있다. 최근 이슈는 팀·에이전트가 쓴 글이 많아 "사용자 문의"와 결이 다르다.
- 점수·추출 라벨(`vscode/data/labels_g1.jsonl`): 개선 요청 40건은 제외한 **138건** 대상. 필드는 `idx, id, cls, bits(env steps expected timing error asset 6자리, asset은 항상 0), os, symptom, note`.
  - 판정 기준은 `ablation/data_raw/LABELING_GUIDE.md`(error는 오류 문구·코드·로그가 직접 적힌 경우만, expected는 기대/실제 대비가 드러나야, 사용자가 겪는 증상이 없으면 symptom=없음, `Darwin`=macOS로 표기하고 note에 적음, Ubuntu 등 배포판=Linux).
  - **진행 상황은 아래 6장 참고.**

## 4. 폴더 지도
```
CLAUDE.md, NOTES.md, LEARNING_LOG.md, HANDOFF.md   문서 (규칙 / 보류 실험·방법론 / 질문 학습 기록 / 이 문서)
app.py, index.html, eval_api.py, results.html      서비스와 평가 결과 화면 (포트 8001)
llm_config.py                                      모델·호출 설정 단일 지점 (헤드리스)
llm_cls.py llm_scoring.py llm_extract.py ...       서비스용 과제 코드 / issue_store.py llm_answer.py 문의 DB·답변
ablation/                                          평가 코드
  real_full.py grid.py real_eval.py                조합 평가(스크리닝→홀드아웃), 예측·지표
  data_raw/                                        Bugzilla 수집 데이터·라벨·LABELING_GUIDE.md
  results/real_full/                               조합 평가 결과(JSON, csv/)
  results/prompt_opt/                              개선 라운드 평가 결과(CSV, 응답 저장소 store/)
  prompt_opt/                                      개선 라운드 코드(rr.py, final_test.py, lib.py, defs/*_vN.py, 골든셋 등록부 data/golden_sets.json)
  prompt_versions/                                 조각 불변 스냅샷(v1~), log.jsonl(추가 전용), VERSIONS.md(생성), analysis.json(화면용)
vscode/                                            VS Code 트랙: collect_vscode.py, build_golden.py, add_labels.py, show_batch.py, data/, data_raw/
```

## 5. 자주 쓰는 명령
- 서버: `python -m uvicorn app:app --host 127.0.0.1 --port 8001` → `http://127.0.0.1:8001/results` (탭: 분류·점수·추출·프롬프트 개선). `?task=versions&vt=cls&vv=v4`로 바로 열기.
- 새 PC(Docker): README의 "다른 PC에서 시작하기" 참고(`claude setup-token` → `.env`에 `CLAUDE_CODE_OAUTH_TOKEN`, `docker compose up --build`). Docker 없이는 Claude Code 로그인 후 `pip install -r requirements.txt`.
- 동시 호출 수: 환경변수 `EVAL_WORKERS`(기본 24). **측정상 32 근처에서 처리량이 정체**(16개 3.25건/초, 32개 4.42건/초). 올려도 이득 없음.
- Bugzilla 개선 라운드(트랙 A): `python ablation/prompt_opt/rr.py mk|dev|errs <cls|scoring|extract> <vN>`, 최종 시험 `final_test.py <task>`, 화면용 분석 `build_version_analysis.py [--test]`.
- VS Code 수집: `python vscode/collect_vscode.py`(원본 캐시 `vscode/data_raw/raw/`는 git 제외, 풀은 `vscode_pool.jsonl`), 골든셋 `python vscode/build_golden.py`.
- VS Code 라벨링 이어서 하기:
  - 남은 대상 보기: `python vscode/show_batch.py 12 900` (남은 건수, 12건, 본문 900자까지; 잘린 뒷부분은 요약으로 같이 출력되니 필요하면 길이를 늘려 확인)
  - 저장: `from add_labels import add; add([(idx, "bits6자리", "os", "symptom", "메모"), ...])` (`sys.path.insert(0, "vscode")`)
  - 대상 목록: `vscode/data/label_targets.json`(개선 요청 제외)

## 6. 현재 진행 상태 (이 문서를 쓴 시점)
- 트랙 A: 완료. 커밋·푸시됨.
- 트랙 B:
  - 골든셋 G1 178건 생성 완료.
  - 점수·추출 라벨링: **138건 중 82건 완료**, 56건 남음(이번 세션에서 이어서 진행 예정).
  - **다음 단계(아직 안 함)**: 라벨링 완료 → VS Code 데이터용 평가 코드 연결(분류 5개 클래스 라벨, 새 로더, 결과 이름 공간) → **v0 참고 평가** → **조합 전체 평가(스크리닝 60 → 상위 5 → 홀드아웃)** → 상위 조합 버전업.
  - 평가 코드(`real_eval.py`, `grid.py`, `real_full.py`)는 현재 Bugzilla 데이터와 3개 라벨(결함·개선 요청·작업)에 묶여 있다. VS Code용으로 **데이터 경로, 라벨 집합(5개), 시스템 프롬프트의 클래스 정의·예시, 결과 폴더**를 분리해야 한다(환경변수 또는 데이터셋 인자 방식을 권장).

## 7. 알려진 함정 (같은 실수를 반복하지 않기)
1. 저장된 응답을 재사용할 때 **새 시험 데이터(번호만 같은 다른 문항)** 에 기준선 응답이 섞이지 않게 한다(분류 G2에서 v1이 31%로 잘못 나온 사고).
2. 라벨 정의가 한쪽으로 크게 옮겨지면 오답이 반대쪽으로 쏠린다(진자 효과). 큰 규칙 변경 대신 가장 일관된 오답 묶음 하나만 고친다.
3. 규칙은 항상 라벨링 가이드와 대조한다(추출 v2의 OS 규칙이 가이드와 달라 OS 정확도가 95.4% → 78.9%).
4. 본문 일부만 읽고 라벨링하면 뒷부분의 Expected/환경 정보를 놓친다. 잘린 부분을 확인한다.
5. 정답 누수: 양식 주석(`bug_report_template`)이나 공지 형식이 정답을 드러내지 않는지 확인한다.
6. 개발용 점수는 오답을 보고 맞춘 값이라 골든셋에서 줄어든다. 개선 판단은 골든셋의 짝지은 신뢰구간으로 한다.

## 8. 보류 중인 실험·아이디어
`NOTES.md` 1장(호출 방식 실험: 지속 프로세스로 최대 약 30% 추정, 교차 검증, XML 태그 비교, 라벨 일치도 등)과 4-3장(안 해 본 프롬프트 기법)을 본다.

---

## 갱신 기록
- 2026-11-25 최초 작성. 트랙 B 라벨링 82/138 시점.
