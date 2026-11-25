# 인수인계 문서 (다른 PC·새 세션에서 이어서 작업하기)

이 문서만 읽으면 새 세션이 지금까지의 맥락과 **다음 할 일**을 파악하도록 쓴 문서다.
읽는 순서: **HANDOFF.md → CLAUDE.md → NOTES.md → LEARNING_LOG.md**. (마지막 갱신은 맨 아래 "갱신 기록")

---

## 0. 새 PC에서 5분 안에 이어가기
1. `git clone`(또는 `git pull`) 후 README의 "다른 PC에서 시작하기"대로 환경을 만든다(Docker 또는 Claude Code 로그인 + `pip install -r requirements.txt`). 인증은 로그인된 Claude Code 계정(Docker는 `CLAUDE_CODE_OAUTH_TOKEN`), **API 키는 쓰지 않는다.**
2. 새 세션에 이렇게 말한다: *"HANDOFF.md를 읽고 '9. 다음 할 일'의 1번부터 이어서 진행해 줘."*
3. 중단된 평가 재개 명령: `EVAL_WORKERS=32 python vscode/run_vscode.py all` (이미 저장된 응답은 재사용되므로 남은 부분만 돈다. 저장 위치 `ablation/results/vscode_full/`, git에 포함돼 있다.)

## 1. 프로젝트 한 줄 요약
버그 제보를 **분류·점수·추출**하고 알려진 이슈와 연결하는 FastAPI 서비스를 만들면서, 과제(분류, 점수, 추출)마다 **어떤 프롬프트 엔지니어링 기법 조합이 가장 좋은지** 실제 데이터로 찾는다.
목적: FDE로 일할 때 도메인·기능별 시스템 프롬프트를 쓸 **나만의 기준**을 갖기 위함이다. AI가 골라 준 프롬프트를 그대로 따르면 의도와 다른 방향으로 갈 수 있기 때문이다.

## 2. 반드시 지킬 규칙
- **모델은 `claude-haiku-5-5`만** 쓴다. 호출은 모두 `llm_config.get_client()`(Claude Code 헤드리스 `claude -p`)로 하고 **API 키는 쓰지 않는다.** 다른 파일에 모델명을 하드코딩하지 않는다. (CLAUDE.md)
- 평가·시험 데이터는 **실제 데이터**가 원칙이다. 합성은 개발용 보강에만 쓴다(단, VS Code 골든셋의 보안 22건은 사용자 승인으로 합성이며 `synthetic: true`로 표시돼 있다. 지표는 합성 포함/실제만 두 가지로 보고한다).
- **골든셋 규칙**(NOTES.md 3-4): 개발용 데이터로 오답을 보고 고친다 → 골든셋(고치는 동안 안 본 데이터)에서 한 번 재서 진짜 성능을 본다. 시험 결과를 보고 고쳤다면 그 골든셋은 개발용으로 편입하고 새 골든셋(사이클당 150건 정도)을 만든다. 구간이 0을 크게 벗어나면 큰 개선, 애매하면 같은 프롬프트로 새 150건을 더 재서 합친다. 새 버전이 이전 버전과 구간으로 구분되지 않으면 멈춘다.
- **few-shot 예시를 개발용 문항에서 베끼지 않는다.** 점수만 오른다(분류 v6 90.9% → 예시 교체 v7 88.8%).
- 반복 개선은 **선정 조합 하나로만** 돌린다. 후보 5개 전체를 다시 부르는 명령을 섞지 않는다(시간 낭비로 지적받음).
- 커밋 메시지는 **한글**, 작업 단위로 나눠 커밋, git 사용자는 로컬 설정(wooyounglee). 사용자가 요청할 때만 커밋·푸시한다. 서브에이전트를 사용자 동의 없이 다시 띄우지 않는다.
- 비밀 정보(`.env`, 토큰, 키)는 커밋하지 않는다(.gitignore에 반영됨).

## 3. 두 개의 데이터 트랙

### 트랙 A. Bugzilla (완료 · 보관, 더 개선하지 않음)
- 출처: Mozilla Bugzilla REST API. 분류 정답 = `type`(defect→결함, enhancement→개선 요청, task→작업). 점수·추출 정답은 직접 라벨링한 290건(`ablation/data_raw/labels_all_multi.jsonl`, 기준 `LABELING_GUIDE.md`).
- 조합 평가: 분류 48, 점수 17, 추출 64 = 129개 조합, 스크리닝 60건 → 상위 5개를 홀드아웃 확인. 결과 `ablation/results/real_full/`, 화면 `/results`.
- 프롬프트 개선: 분류 v1~v7, 점수·추출 v1~v4. 골든셋 G1·G2(분류), 점수·추출은 홀드아웃 홀수 98~103건 재사용.
- 골든셋 G2 결과(분류 선정 조합 `R1E0F1M0Cnone`): v1 65.7%, v2 71.0%(v1 대비 +5.3%p 유의), v4 69.7%(구분 불가). 개발용은 v1 78.7% → v4 86.3%, v7 88.8%로 격차가 큼(개발용 과적합 신호).
- Bugzilla 조합 평가에서 본 요인 효과(평균): 근거 인용(EVID, EV)은 성능을 낮추고 비용만 늘렸고 선정되지 않음. 인젝션 방어(SEC)는 +0.049 QWK로 선정 조합에 포함됨. 마크다운은 효과 ±0.006~0.05로 작음.

### 트랙 B. VS Code 이슈 (진행 중) ← **지금 작업하는 곳**
- 출처: `https://github.com/microsoft/vscode/issues` (GitHub API, 토큰 없이 시간당 60회 한도에 맞춰 대기).
- **새 구조의 원칙**(사용자 확정):
  1. 분류·점수·추출이 **같은 골든셋 200건**으로 평가한다.
  2. **v0** = 기법을 전혀 쓰지 않은 날것의 프롬프트. "기법 전엔 이만큼 낮다"를 보여 주는 참고 수치일 뿐 기준이 아니다.
  3. **v1** = 기법별 조각의 첫 상태. 기법을 넣고 뺀 **모든 경우의 수**를 평가한 데이터가 실제 기준이다.
  4. 평가 방식: **스크리닝 60건**(클래스당 12건)으로 조합 전체를 훑어 과제별 **상위 5개**를 뽑고, **나머지 140건(홀드아웃)** 에서 최고 조합을 정한다.
  5. 그다음 첫 골든셋을 **개발용 데이터로 쓰면서** 상위 5개 조합의 시스템 프롬프트만 계속 버전업(v2, v3, …)한다. 목표는 평가 지표와 혼동 행렬이 매끄러워질 때까지 올리는 것.
  6. Bugzilla에서 다듬은 조각(v2~v7)은 가져오지 않는다. VS Code는 **v1부터 새로** 쌓고 버전 기록은 **별도 이름 공간**(`prompt_versions_vscode`, 아직 안 만듦)에 둔다.
- **이번 조합 설계(확정)**: Bugzilla 때와 **같은 기법**을 쓰되 **분류의 CoT는 압축 하나만** 비교한다. 조합 수는 분류 32(R, E, F, M, CoT압축 on/off) + 점수 17(체크리스트 기준선 1 + SEC, FEW, EVID, MD) + 추출 64(R, A, F, EV, C, M) = **113**. 구현은 `vscode/run_vscode.py`의 `limit_cot()`.
  - 미결정: 근거 인용(EVID, EV)을 빼면 73개로 줄어든다(Bugzilla에서 선택받지 못했고 성능을 낮췄음). 사용자가 "빼도 될 것 같다"고 했다가 "Bugzilla와 같은 기법"이라고 했으므로 **일단 포함**해 두었다. 확인이 필요하다.
  - 보류: **Decomposition(하위 질문 분해)과 Prompt Chaining(호출 이어 붙이기)** 은 이번에 제외했다(분류·추출에 구현이 없고 넣으면 조합이 크게 늘어남: 추론 구조를 한 요인으로 묶으면 144개, 전부 켜고 끄면 288개). 나중에 추가할 때 참고.
- 분류 클래스 5개와 정답 규칙(이슈 라벨, 위가 우선):

  | 클래스 | 이슈 라벨 |
  |---|---|
  | 보안 | `security` |
  | 성능·안정성 | `perf` 또는 `freeze-slow-crash-leak` |
  | 접근성 | `accessibility` |
  | 결함 | `bug` |
  | 개선 요청 | `feature-request` |

  `bug`+`feature-request`가 함께 붙은 이슈, `*duplicate`·`invalid`, PR, 본문 100자 미만은 제외.
- **골든셋 G1 = 200건**(`vscode/data/golden_g1.jsonl`): 결함 40, 개선 요청 40, 성능·안정성 40, 접근성 40, 보안 40(**실제 18 + 합성 22**).
  - 제외한 것: AI가 작성한 글, 팀이 쓴 취약점 공지(CVE 안내문), 릴리스 검증용 "Testing #…" 글.
  - 양식 머리글 제거: HTML 주석(`bug_report_template` 같은 정답 누수 문구 포함)과 제목만 있는 줄을 걷어냈다. **본문의 사실(버전, OS 값, 재현 단계, 오류 문구)은 지우지 않았다.**
  - 합성 보안 22건(`vscode/synthetic_security.py`): 실제 보안 이슈의 문체·길이를 따라 모델이 작성. 실제보다 정돈되어 분류가 쉬울 수 있다. 실제 보안 18건 중에도 8건은 "수정은 release 브랜치에 포함됨"으로 끝나는 팀 작성 설명문 형식이다.
  - 본문 길이 상한 3,200자(평균 약 1,080자, Bugzilla 평균 약 620자보다 길다 → 입력 토큰 증가).
  - 한계: 정답이 라벨에서 정해지므로 라벨이 틀리면 정답도 틀린다. 클래스마다 본문 길이가 달라(접근성 약 690자, 성능·안정성 약 1,470자) 길이로 추측할 수 있다. 최근 이슈는 팀·에이전트가 쓴 글이 많아 "사용자 문의"와 결이 다르다.
- **점수·추출 라벨**(`vscode/data/labels_g1.jsonl`): 200건 전부 완료(개선 요청 40건 포함, 대부분 미충족/없음). 필드 `idx, id, cls, bits(env steps expected timing error asset 6자리, asset은 항상 0), os, symptom, note`.
  - 판정 기준은 `ablation/data_raw/LABELING_GUIDE.md`. error는 오류 문구·코드·로그가 직접 적힌 경우만, expected는 기대/실제 대비가 드러나야, 사용자가 겪는 증상이 없으면 symptom=없음, `Darwin`=macOS로 쓰고 note에 표기, Ubuntu·Fedora 등 배포판=Linux, OS가 둘 이상 병기되면 없음.
  - 분포: 충족 개수 0개 77건, 1개 30건, 2개 33건, 3개 42건, 4개 15건, 5개 3건. OS 없음 120, Windows 37, macOS 30, Linux 13. 증상 기타 100, 없음 64, 화면오류 23, 크래시 8, 응답없음 5. (연결문제 0건)
  - 한 사람(모델)이 라벨링했고 독립 확인이 없다.

## 4. 폴더 지도
```
CLAUDE.md, NOTES.md, LEARNING_LOG.md, HANDOFF.md   문서 (규칙 / 보류 실험·방법론 / 질문 학습 기록 / 이 문서)
app.py, index.html, eval_api.py, results.html      서비스와 평가 결과 화면 (포트 8001)
llm_config.py                                      모델·호출 설정 단일 지점 (헤드리스)
llm_cls.py llm_scoring.py llm_extract.py ...       서비스용 과제 코드 / issue_store.py llm_answer.py 문의 DB·답변
ablation/                                          평가 코드
  real_full.py grid.py real_eval.py                조합 평가(스크리닝→홀드아웃), 예측·지표 (Bugzilla용, 수정하지 않음)
  cls_vscode.py                                    VS Code용 5개 클래스 분류 조각 v1 + v0 프롬프트
  data_raw/                                        Bugzilla 수집 데이터·라벨·LABELING_GUIDE.md
  results/real_full/                               Bugzilla 조합 평가 결과
  results/vscode_full/                             VS Code 조합 평가 결과(진행 중, 응답 저장소 포함, csv/v0_summary.csv)
  results/prompt_opt/                              Bugzilla 개선 라운드 결과(CSV, store/)
  prompt_opt/                                      Bugzilla 개선 라운드 코드(rr.py, final_test.py, lib.py, defs/*_vN.py, data/golden_sets.json)
  prompt_versions/                                 Bugzilla 조각 스냅샷(v1~), log.jsonl(추가 전용), VERSIONS.md, analysis.json
vscode/                                            VS Code 트랙
  collect_vscode.py build_golden.py                수집 / 골든셋 생성
  synthetic_security.py add_synthetic.py           합성 보안 22건 / 골든셋에 덧붙이기
  add_labels.py show_batch.py                      점수·추출 라벨링 도구
  run_vscode.py                                    평가 실행기(v0, screen, confirm, all)
  data/ (golden_g1.jsonl, labels_g1.jsonl, label_targets.json), data_raw/vscode_pool.jsonl(수집 풀 1,144건)
```

## 5. 자주 쓰는 명령
- 서버: `python -m uvicorn app:app --host 127.0.0.1 --port 8001` → `http://127.0.0.1:8001/results`.
- **VS Code 평가**: `EVAL_WORKERS=32 python vscode/run_vscode.py <v0|screen|confirm|all>`
  - `v0`: 날것 프롬프트를 200건에서 잼(완료). `screen`: 조합 전체를 스크리닝 60건으로 평가하고 상위 5개를 `finalists.json`에 저장. `confirm`: 상위 5개를 홀드아웃 140건에서 확인. `all`: screen + confirm.
  - 원리: 기존 평가 모듈은 Bugzilla·3개 라벨에 묶여 있어서 실행 시점에 `activate()`가 라벨, 경로, 로더, 분류 조각을 바꿔 끼운다(기존 파일은 안 건드림).
- 동시 호출 수: `EVAL_WORKERS`(기본 24). **측정상 32 근처에서 처리량이 정체**(16개 3.25건/초, 32개 4.42건/초). 올려도 이득 없음.
- Bugzilla 개선 라운드: `python ablation/prompt_opt/rr.py mk|dev|errs <cls|scoring|extract> <vN>`, `final_test.py <task>`, `build_version_analysis.py [--test]`.
- 라벨링: `python vscode/show_batch.py 12 900`(남은 건수·12건 출력), 저장은 `sys.path.insert(0, "vscode"); from add_labels import add; add([(idx, "bits", "os", "symptom", "메모")])`.

## 6. 현재 진행 상태 (이 문서를 쓴 시점)
- 트랙 A: 완료, 커밋·푸시됨.
- 트랙 B:
  - 골든셋 G1 200건과 점수·추출 라벨 200건: **완료**.
  - **v0(기법 없음) 참고 평가: 완료**(200건 전체, `ablation/results/vscode_full/csv/v0_summary.csv`):
    - 분류: 정확도(exact set) **33.0%**, macro-F1 60.0%, 비용지수 4,138. 날것은 "라벨 하나만 고르라"는 지시가 없어 한 답에 라벨을 여러 개 굵게 써서 정확도가 형식 탓에도 낮다(참고용으로만 본다).
    - 점수(기준선, 직접 채점): 완전일치 29.0%, QWK 0.172, 비용지수 6,737.
    - 추출(기법 없는 조합 `R0A0F0EV0C0M0`): OS 94.5%, 증상 65.5%, 동시 정확도 62.5%, 증상 macro-F1 57.5%, 비용지수 4,231.
  - **조합 전체 평가(스크리닝 60건)**: **중단된 상태.** 분류는 조합 32개 중 24개까지 응답이 저장됐고(이전 실행에서 저장된 CoT 전체 조합 파일 일부도 폴더에 남아 있음, 무시해도 됨), 점수 17개와 추출 64개는 시작 전. 남은 호출은 약 7,000건, 처리량 4.4건/초 기준 약 30~40분(CoT 조합이 많아 더 걸릴 수 있음).
  - 평가 요약 파일(`screen_idx.json`: 스크리닝 60건 번호 고정, 클래스당 12건, seed 20261126)은 이미 만들어져 있어서 **다시 뽑지 않는다**(바꾸면 저장된 응답과 어긋남).

## 7. 알려진 함정 (같은 실수를 반복하지 않기)
1. 저장된 응답을 재사용할 때 **새 시험 데이터(번호만 같은 다른 문항)** 에 기준선 응답이 섞이지 않게 한다(분류 G2에서 v1이 31%로 잘못 나온 사고).
2. 라벨 정의가 한쪽으로 크게 옮겨지면 오답이 반대쪽으로 쏠린다(진자 효과). 큰 규칙 변경 대신 가장 일관된 오답 묶음 하나만 고친다.
3. 규칙은 항상 라벨링 가이드와 대조한다(추출 v2의 OS 규칙이 가이드와 달라 OS 정확도가 95.4% → 78.9%).
4. 본문 일부만 읽고 라벨링하면 뒷부분의 Expected/환경 정보를 놓친다. 잘린 부분을 확인한다.
5. 정답 누수: 양식 주석(`bug_report_template`)이나 공지 형식이 정답을 드러내지 않는지 확인한다.
6. 개발용 점수는 오답을 보고 맞춘 값이라 골든셋에서 줄어든다. 개선 판단은 골든셋의 짝지은 신뢰구간으로 한다.
7. 호출 수 = 조합 수 × 문항 수. 조합을 늘리면(예: 분해·체이닝) 호출이 급증한다. 동시 호출은 32에서 정체.

## 8. 보류 중인 실험·아이디어
`NOTES.md` 1장(호출 방식 실험: 지속 프로세스로 최대 약 30% 추정, 교차 검증, XML 태그 비교, 라벨 일치도 등)과 4-3장(안 해 본 프롬프트 기법)을 본다.

## 9. 다음 할 일 (우선순위 순)
1. **조합 평가 재개**: `EVAL_WORKERS=32 python vscode/run_vscode.py all` (저장된 응답은 재사용). 끝나면 `ablation/results/vscode_full/csv/*_screen_summary.csv`, `finalists.json`, `finalists_screen_vs_holdout.csv`가 생긴다. 먼저 **근거 인용(EVID, EV) 포함 여부**를 사용자에게 확인한다(빼면 73개).
2. **과제별 최고 조합 선정**: `real_full.confirm`은 홀드아웃 확인까지만 한다. Bugzilla에서 쓴 선정 규칙(`ablation/eval_select.py`: 최고와의 짝지은 신뢰구간이 0을 포함하는 조합 중 가장 싼 것)을 VS Code 결과에 연결한다. eval_select는 Bugzilla 의심 건·경로에 묶여 있으니 `run_vscode.py`의 `activate()` 방식으로 경로를 바꿔 끼운다.
3. **결과 화면에 VS Code 데이터셋 추가**: `eval_api.py`는 `ablation/results/real_full/csv`를 읽는다. 데이터셋 선택(Bugzilla / VS Code) 탭을 만들고, 분류 혼동 행렬(`ablation/confusion_tools.py`)을 5개 클래스로 확장한다. 지표는 합성 포함과 실제만(`synthetic` 메타) 두 가지로 보여 준다. v0 참고 수치도 표시한다.
4. **개선 루프 시작**: 과제별 상위 5개 조합의 시스템 프롬프트만 버전업. 개발용 = G1 전체. 버전 기록은 새 이름 공간 `ablation/prompt_versions_vscode/`에 만든다(`ablation/prompt_opt/rr.py`, `versions.py`는 Bugzilla 경로·조각명에 묶여 있어 VS Code용으로 연결 필요). 조각은 v1 = `cls_vscode.py` + 기존 점수·추출 조각의 첫 상태. **예시를 골든셋 문항에서 베끼지 않는다.**
5. **새 골든셋 G2**: 개선 라운드를 시험하려면 필요(약 150건, 클래스당 30). `vscode/data_raw/vscode_pool.jsonl` 풀에서 G1에 안 쓴 건을 쓰되 `collect_vscode.py`의 페이지를 늘려 더 모은다. 보안은 공지 형식이 대부분이라 부족할 수 있다. 등록부는 `ablation/prompt_opt/data/golden_sets.json` 형식을 따른다.
6. **문서 갱신**: 결과가 나오면 `NOTES.md`(결정 기록), `LEARNING_LOG.md`, 이 문서의 6장을 갱신한다.
7. (선택) Decomposition·Chaining 추가, 호출 방식 실험 — `NOTES.md` 참고.

---

## 갱신 기록
- 2026-11-25 최초 작성(라벨링 82/138 시점).
- 2026-11-26 전면 갱신: 골든셋 200건(합성 보안 22 포함), 라벨링 200건 완료, v0 참고 평가 완료, 조합 설계 확정(Bugzilla와 같은 기법, 분류 CoT 압축만, 113개), 조합 평가 중단 상태와 재개 방법, 다음 할 일 정리.
