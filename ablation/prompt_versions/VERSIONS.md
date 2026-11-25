# 프롬프트 조각 버전 기록

원본은 `ablation/prompt_versions/{과제}/{버전}/{조각}.txt` 스냅샷이다(불변). 이 파일은 `log.jsonl`에서 다시 만든다.

## cls

| 버전 | 부모 | 라운드 | 바뀐 조각 | 만든 시각 |
|---|---|---|---|---|
| v1 | - | 0 | (전체) | 2026-11-25T15:16:52 |
| v2 | v1 | 1 | COT_FULL, COT_SHORT, EMPTY, FEWSHOT, FINAL_EMPTY, FINAL_NO_EMPTY, NATURAL_FORMAT, RUBRIC | 2026-11-25T15:16:53 |
| v3 | v2 | 2 | FEWSHOT, RUBRIC | 2026-11-25T15:17:29 |
| v4 | v3 | 3 | FEWSHOT, RUBRIC | 2026-11-25T15:22:40 |
| v5 | v4 | 4 | FEWSHOT, RUBRIC | 2026-11-25T17:38:12 |
| v6 | v5 | 5 | FEWSHOT, RUBRIC | 2026-11-25T17:39:15 |
| v7 | v6 | 6 | FEWSHOT | 2026-11-25T17:40:12 |

### cls v1

- 부모: -, 라운드 0
- 변경 이유: 원래 프롬프트(기법 조각 그대로)

- [DEV] 2026-11-25T15:33:35 원래 프롬프트 후보 5개 (개발용 데이터)
  - R1E0F0M0Cfull: {'exact_set_acc': 0.8528, 'macro_f1': 0.8515, 'cost_idx': 7571, 'parse_fail': 0, 'n': 197}
  - R1E1F1M0Cfull: {'exact_set_acc': 0.8223, 'macro_f1': 0.8256, 'cost_idx': 8234, 'parse_fail': 1, 'n': 197}
  - R1E0F1M0Cfull: {'exact_set_acc': 0.8477, 'macro_f1': 0.8514, 'cost_idx': 7738, 'parse_fail': 3, 'n': 197}
  - R1E1F0M0Cshort: {'exact_set_acc': 0.8426, 'macro_f1': 0.851, 'cost_idx': 6246, 'parse_fail': 1, 'n': 197}
  - R1E0F1M0Cnone: {'exact_set_acc': 0.7868, 'macro_f1': 0.7909, 'cost_idx': 3768, 'parse_fail': 0, 'n': 197}

### cls v2

- 부모: v1, 라운드 1
- 변경 이유: 라운드 1: DEV 오답 분석 반영 (prompt_opt/CHANGELOG.md 참고)

- [DEV] 2026-11-25T15:34:13 후보 5개
  - R1E0F0M0Cfull: {'exact_set_acc': 0.8376, 'macro_f1': 0.8416, 'cost_idx': 8968, 'parse_fail': 1, 'n': 197}
  - R1E1F1M0Cfull: {'exact_set_acc': 0.8477, 'macro_f1': 0.8542, 'cost_idx': 8906, 'parse_fail': 2, 'n': 197}
  - R1E0F1M0Cfull: {'exact_set_acc': 0.8426, 'macro_f1': 0.85, 'cost_idx': 9174, 'parse_fail': 2, 'n': 197}
  - R1E1F0M0Cshort: {'exact_set_acc': 0.8426, 'macro_f1': 0.845, 'cost_idx': 7430, 'parse_fail': 0, 'n': 197}
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8376, 'macro_f1': 0.8504, 'cost_idx': 6093, 'parse_fail': 2, 'n': 197}
- [TEST] 2026-11-25T15:53:26 최종 시험(참고, 선택 버전 아님)
  - split: fresh2
  - n: 300
  - R1E0F0M0Cfull: {'acc': 0.69, 'primary': 0.69, 'diff_vs_v1': 0.3767, 'ci_lo': 0.3033, 'ci_hi': 0.4467, 'significant': 1, 'cost_idx': 8326}
  - R1E1F1M0Cfull: {'acc': 0.6967, 'primary': 0.6967, 'diff_vs_v1': 0.3967, 'ci_lo': 0.3267, 'ci_hi': 0.4667, 'significant': 1, 'cost_idx': 8740}
  - R1E0F1M0Cfull: {'acc': 0.7033, 'primary': 0.7033, 'diff_vs_v1': 0.3967, 'ci_lo': 0.3267, 'ci_hi': 0.4667, 'significant': 1, 'cost_idx': 8972}
  - R1E1F0M0Cshort: {'acc': 0.69, 'primary': 0.69, 'diff_vs_v1': 0.3933, 'ci_lo': 0.32, 'ci_hi': 0.4667, 'significant': 1, 'cost_idx': 7611}
  - R1E0F1M0Cnone: {'acc': 0.71, 'primary': 0.71, 'diff_vs_v1': 0.4, 'ci_lo': 0.33, 'ci_hi': 0.47, 'significant': 1, 'cost_idx': 6135}
- [비고] 2026-11-25T16:49:01 정정: 직전 최종 시험의 'v1 대비 차이'는 v1 응답 재사용 버그로 무효(v1이 31%로 잘못 계산됨). 절대 정확도는 유효. v1 재측정 후 다시 기록
- [TEST] 2026-11-25T16:59:30 최종 시험(참고, 선택 버전 아님)
  - split: fresh2
  - n: 300
  - R1E0F0M0Cfull: {'acc': 0.69, 'primary': 0.69, 'diff_vs_v1': -0.0133, 'ci_lo': -0.0567, 'ci_hi': 0.03, 'significant': 0, 'cost_idx': 8326}
  - R1E1F1M0Cfull: {'acc': 0.6967, 'primary': 0.6967, 'diff_vs_v1': -0.02, 'ci_lo': -0.0667, 'ci_hi': 0.0233, 'significant': 0, 'cost_idx': 8740}
  - R1E0F1M0Cfull: {'acc': 0.7033, 'primary': 0.7033, 'diff_vs_v1': 0.0067, 'ci_lo': -0.04, 'ci_hi': 0.0533, 'significant': 0, 'cost_idx': 8972}
  - R1E1F0M0Cshort: {'acc': 0.69, 'primary': 0.69, 'diff_vs_v1': -0.0133, 'ci_lo': -0.0567, 'ci_hi': 0.0267, 'significant': 0, 'cost_idx': 7611}
  - R1E0F1M0Cnone: {'acc': 0.71, 'primary': 0.71, 'diff_vs_v1': 0.0533, 'ci_lo': 0.0067, 'ci_hi': 0.1, 'significant': 1, 'cost_idx': 6135}

### cls v3

- 부모: v2, 라운드 2
- 변경 이유: DEV 오답 분석(선정 조합 36건): 작업->개선 요청 14건이 가장 많다(텔레메트리·문구·스펙 따르는 하위 구현 티켓·공용 컴포넌트 교체). 접근성 오류를 개선 요청으로 읽은 4건은 v2 루브릭이 '접근성 개선'을 개선 요청에 넣은 탓. v2 Few-shot이 루브릭과 모순되는 점 정리. 제목 신호(Port bug, wpt-sync, spike, Land strings)는 본문이 오류처럼 보여도 작업.

- [DEV] 2026-11-25T15:18:15 선정 조합만
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8477, 'macro_f1': 0.8497, 'cost_idx': 6009, 'parse_fail': 2, 'n': 197}

### cls v4

- 부모: v3, 라운드 3
- 변경 이유: DEV: v3의 개선 요청->작업 오답 17건. '스펙 따르는 하위 구현 티켓 = 작업' 규칙이 너무 넓었다. 스펙 링크 유무가 아니라 '사용자에게 보이는 변화인가'로 가르도록 수정하고, 보이지 않는 준비 작업만 작업으로 남김. Few-shot의 스펙 컴포넌트 예시를 보이는 기능 예시로 바꾸고 보이지 않는 스캐폴딩 예시를 추가.

- [DEV] 2026-11-25T15:23:27 선정 조합만
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8629, 'macro_f1': 0.862, 'cost_idx': 5650, 'parse_fail': 0, 'n': 197}
- [DEV] 2026-11-25T15:29:07 후보 5개
  - R1E0F0M0Cfull: {'exact_set_acc': 0.8934, 'macro_f1': 0.8947, 'cost_idx': 8600, 'parse_fail': 0, 'n': 197}
  - R1E1F1M0Cfull: {'exact_set_acc': 0.8832, 'macro_f1': 0.8839, 'cost_idx': 9181, 'parse_fail': 0, 'n': 197}
  - R1E0F1M0Cfull: {'exact_set_acc': 0.8782, 'macro_f1': 0.8784, 'cost_idx': 9287, 'parse_fail': 1, 'n': 197}
  - R1E1F0M0Cshort: {'exact_set_acc': 0.8832, 'macro_f1': 0.8828, 'cost_idx': 7340, 'parse_fail': 0, 'n': 197}
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8629, 'macro_f1': 0.862, 'cost_idx': 5650, 'parse_fail': 0, 'n': 197}
- [TEST] 2026-11-25T15:53:26 최종 시험(한 번 측정). 선택 버전: v4
  - split: fresh2
  - n: 300
  - R1E0F0M0Cfull: {'acc': 0.7133, 'primary': 0.7133, 'diff_vs_v1': 0.4, 'ci_lo': 0.3267, 'ci_hi': 0.47, 'significant': 1, 'cost_idx': 9149}
  - R1E1F1M0Cfull: {'acc': 0.71, 'primary': 0.71, 'diff_vs_v1': 0.41, 'ci_lo': 0.3367, 'ci_hi': 0.4833, 'significant': 1, 'cost_idx': 10037}
  - R1E0F1M0Cfull: {'acc': 0.7133, 'primary': 0.7133, 'diff_vs_v1': 0.4067, 'ci_lo': 0.3367, 'ci_hi': 0.4767, 'significant': 1, 'cost_idx': 10172}
  - R1E1F0M0Cshort: {'acc': 0.7067, 'primary': 0.7067, 'diff_vs_v1': 0.41, 'ci_lo': 0.3433, 'ci_hi': 0.4767, 'significant': 1, 'cost_idx': 7677}
  - R1E0F1M0Cnone: {'acc': 0.6967, 'primary': 0.6967, 'diff_vs_v1': 0.3867, 'ci_lo': 0.3133, 'ci_hi': 0.46, 'significant': 1, 'cost_idx': 5597}
- [비고] 2026-11-25T16:49:01 정정: 직전 최종 시험의 'v1 대비 차이'는 v1 응답 재사용 버그로 무효(v1이 31%로 잘못 계산됨). 절대 정확도는 유효. v1 재측정 후 다시 기록
- [TEST] 2026-11-25T16:59:30 최종 시험(한 번 측정). 선택 버전: v4
  - split: fresh2
  - n: 300
  - R1E0F0M0Cfull: {'acc': 0.7133, 'primary': 0.7133, 'diff_vs_v1': 0.01, 'ci_lo': -0.03, 'ci_hi': 0.05, 'significant': 0, 'cost_idx': 9149}
  - R1E1F1M0Cfull: {'acc': 0.71, 'primary': 0.71, 'diff_vs_v1': -0.0067, 'ci_lo': -0.0467, 'ci_hi': 0.0333, 'significant': 0, 'cost_idx': 10037}
  - R1E0F1M0Cfull: {'acc': 0.7133, 'primary': 0.7133, 'diff_vs_v1': 0.0167, 'ci_lo': -0.0233, 'ci_hi': 0.06, 'significant': 0, 'cost_idx': 10172}
  - R1E1F0M0Cshort: {'acc': 0.7067, 'primary': 0.7067, 'diff_vs_v1': 0.0033, 'ci_lo': -0.04, 'ci_hi': 0.0467, 'significant': 0, 'cost_idx': 7677}
  - R1E0F1M0Cnone: {'acc': 0.6967, 'primary': 0.6967, 'diff_vs_v1': 0.04, 'ci_lo': -0.0067, 'ci_hi': 0.0867, 'significant': 0, 'cost_idx': 5597}

### cls v5

- 부모: v4, 라운드 4
- 변경 이유: DEV: v4 오답 27건이 흩어져 있어 큰 규칙 변경은 피하고, 가장 일관된 작업->결함 6건 묶음만 수정. 개발 환경·빌드 도구·내부 코드 정비는 문제처럼 적혀 있어도 사용자가 겪는 증상이 없으면 작업이라는 문장과 예시 하나를 추가.

- [DEV] 2026-11-25T17:38:58 선정 조합만
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8782, 'macro_f1': 0.8791, 'cost_idx': 5870, 'parse_fail': 1, 'n': 197}

### cls v6

- 부모: v5, 라운드 5
- 변경 이유: DEV: v5 오답 중 개선 요청->작업 10건, 그중 4건이 개발자용 API·함수·pref 추가. 새 함수·pref·API·설정을 추가하는 글은 대상이 개발자여도 개선 요청이라는 문장 한 줄과 예시 하나를 추가. 내부 정비(작업)와의 경계를 '새로 쓸 수 있는 것이 생기는가'로 둠.

- [DEV] 2026-11-25T17:40:00 선정 조합만
  - R1E0F1M0Cnone: {'exact_set_acc': 0.9086, 'macro_f1': 0.9116, 'cost_idx': 6103, 'parse_fail': 0, 'n': 197}

### cls v7

- 부모: v6, 라운드 6
- 변경 이유: 정정: v5(npm 예시)와 v6(트리 뷰 예시)의 few-shot이 DEV 문항 #280, #224와 거의 같아 DEV 점수가 부풀려졌다. 두 예시를 DEV와 겹치지 않는 일반 예시로 교체하고 규칙 문장은 v6 그대로 유지해 규칙의 효과만 측정.

- [DEV] 2026-11-25T17:40:59 선정 조합만
  - R1E0F1M0Cnone: {'exact_set_acc': 0.8883, 'macro_f1': 0.8923, 'cost_idx': 5952, 'parse_fail': 1, 'n': 197}

## scoring

| 버전 | 부모 | 라운드 | 바뀐 조각 | 만든 시각 |
|---|---|---|---|---|
| v1 | - | 0 | (전체) | 2026-11-25T15:16:53 |
| v2 | v1 | 1 | CHECKLIST, FEWSHOT, RULE_BASE | 2026-11-25T15:16:53 |
| v3 | v2 | 2 | CHECKLIST, FEWSHOT, RULE_BASE | 2026-11-25T15:21:01 |
| v4 | v2 | 3 | CHECKLIST | 2026-11-25T15:22:41 |

### scoring v1

- 부모: -, 라운드 0
- 변경 이유: 원래 프롬프트(기법 조각 그대로)

- [DEV] 2026-11-25T15:33:35 원래 프롬프트 후보 5개 (개발용 데이터)
  - CL1SEC1FEW1EVID0M1: {'qwk': 0.8335, 'exact': 0.8294, 'item_acc(5항목)': 0.9224, 'cost_idx': 6444, 'parse_fail': 0, 'n': 170}
  - CL1SEC1FEW0EVID0M1: {'qwk': 0.7919, 'exact': 0.7882, 'item_acc(5항목)': 0.9153, 'cost_idx': 5772, 'parse_fail': 0, 'n': 170}
  - CL1SEC0FEW0EVID0M1: {'qwk': 0.7899, 'exact': 0.8059, 'item_acc(5항목)': 0.9165, 'cost_idx': 6342, 'parse_fail': 0, 'n': 170}
  - CL1SEC0FEW0EVID0M0: {'qwk': 0.8177, 'exact': 0.8059, 'item_acc(5항목)': 0.9271, 'cost_idx': 6421, 'parse_fail': 0, 'n': 170}
  - CL1SEC1FEW0EVID0M0: {'qwk': 0.8213, 'exact': 0.8176, 'item_acc(5항목)': 0.9247, 'cost_idx': 5698, 'parse_fail': 0, 'n': 170}

### scoring v2

- 부모: v1, 라운드 1
- 변경 이유: 라운드 1: DEV 오답 분석 반영 (prompt_opt/CHANGELOG.md 참고)

- [DEV] 2026-11-25T15:21:46 선정 조합만
  - CL1SEC1FEW0EVID0M0: {'qwk': 0.8499, 'exact': 0.8471, 'item_acc(5항목)': 0.9294, 'cost_idx': 5590, 'parse_fail': 0, 'n': 170}
- [DEV] 2026-11-25T15:34:14 후보 5개
  - CL1SEC1FEW1EVID0M1: {'qwk': 0.8381, 'exact': 0.8353, 'item_acc(5항목)': 0.9306, 'cost_idx': 6540, 'parse_fail': 0, 'n': 170}
  - CL1SEC1FEW0EVID0M1: {'qwk': 0.8061, 'exact': 0.7882, 'item_acc(5항목)': 0.9212, 'cost_idx': 5832, 'parse_fail': 0, 'n': 170}
  - CL1SEC0FEW0EVID0M1: {'qwk': 0.8287, 'exact': 0.8176, 'item_acc(5항목)': 0.9271, 'cost_idx': 5640, 'parse_fail': 0, 'n': 170}
  - CL1SEC0FEW0EVID0M0: {'qwk': 0.8161, 'exact': 0.8, 'item_acc(5항목)': 0.9224, 'cost_idx': 5620, 'parse_fail': 0, 'n': 170}
  - CL1SEC1FEW0EVID0M0: {'qwk': 0.8499, 'exact': 0.8471, 'item_acc(5항목)': 0.9294, 'cost_idx': 5590, 'parse_fail': 0, 'n': 170}
- [TEST] 2026-11-25T17:00:07 최종 시험(한 번 측정). 선택 버전: v2
  - split: test
  - n: 103
  - CL1SEC1FEW1EVID0M1: {'acc': 0.835, 'primary': 0.8386, 'diff_vs_v1': 0.0, 'ci_lo': -0.0874, 'ci_hi': 0.0874, 'significant': 0, 'cost_idx': 6320}
  - CL1SEC1FEW0EVID0M1: {'acc': 0.8447, 'primary': 0.8363, 'diff_vs_v1': -0.0097, 'ci_lo': -0.0874, 'ci_hi': 0.068, 'significant': 0, 'cost_idx': 5620}
  - CL1SEC0FEW0EVID0M1: {'acc': 0.8544, 'primary': 0.8499, 'diff_vs_v1': 0.0194, 'ci_lo': -0.0583, 'ci_hi': 0.0971, 'significant': 0, 'cost_idx': 5769}
  - CL1SEC0FEW0EVID0M0: {'acc': 0.8252, 'primary': 0.833, 'diff_vs_v1': -0.0097, 'ci_lo': -0.0874, 'ci_hi': 0.068, 'significant': 0, 'cost_idx': 5749}
  - CL1SEC1FEW0EVID0M0: {'acc': 0.8447, 'primary': 0.8647, 'diff_vs_v1': 0.0194, 'ci_lo': -0.0583, 'ci_hi': 0.0971, 'significant': 0, 'cost_idx': 5768}

### scoring v3

- 부모: v2, 라운드 2
- 변경 이유: DEV: v2가 과교정되어 충족 항목을 미충족으로 보는 오류가 많다(steps 15, expected 13, env 8). v2의 '애매하면 미충족'을 없애고 라벨링 가이드 기준(steps 두 단계 이상, expected 문맥상 둘 다 드러남, env 하나라도 구체적)에 맞춰 긍정 경계 사례를 보강. 변화만·수정 요청만 쓴 경우는 expected가 아니라는 v2 규칙은 유지.

- [DEV] 2026-11-25T15:21:45 선정 조합만
  - CL1SEC1FEW0EVID0M0: {'qwk': 0.7901, 'exact': 0.7765, 'item_acc(5항목)': 0.9247, 'cost_idx': 5989, 'parse_fail': 0, 'n': 170}

### scoring v4

- 부모: v2, 라운드 3
- 변경 이유: v3 완화가 DEV에서 v2보다 낮았다(QWK 0.790 대 0.850). v2를 부모로 되돌아가 가이드가 분명히 정한 env(User Agent 줄 인정)와 steps(두 단계 이상 순서 서술 인정)만 반영. expected와 판정 규칙은 v2 그대로 유지.

- [DEV] 2026-11-25T15:24:47 선정 조합만
  - CL1SEC1FEW0EVID0M0: {'qwk': 0.784, 'exact': 0.7765, 'item_acc(5항목)': 0.9188, 'cost_idx': 5676, 'parse_fail': 0, 'n': 170}

## extract

| 버전 | 부모 | 라운드 | 바뀐 조각 | 만든 시각 |
|---|---|---|---|---|
| v1 | - | 0 | (전체) | 2026-11-25T15:16:53 |
| v2 | v1 | 1 | ABSENT, COT, FIELDS_SECTION, RUBRIC | 2026-11-25T15:16:53 |
| v3 | v2 | 2 | ABSENT, FIELDS_SECTION, RUBRIC | 2026-11-25T15:19:53 |
| v4 | v3 | 3 | RUBRIC | 2026-11-25T15:22:41 |

### extract v1

- 부모: -, 라운드 0
- 변경 이유: 원래 프롬프트(기법 조각 그대로)

- [DEV] 2026-11-25T15:33:36 원래 프롬프트 후보 5개 (개발용 데이터)
  - R1A1F0EV1C1M1: {'acc_os_and_symptom': 0.7829, 'acc_os': 0.9543, 'acc_symptom': 0.8171, 'macro_f1_symptom': 0.7231, 'cost_idx': 14226, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C1M1: {'acc_os_and_symptom': 0.8057, 'acc_os': 0.9543, 'acc_symptom': 0.84, 'macro_f1_symptom': 0.7754, 'cost_idx': 5798, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C1M0: {'acc_os_and_symptom': 0.7829, 'acc_os': 0.9486, 'acc_symptom': 0.8229, 'macro_f1_symptom': 0.7833, 'cost_idx': 5694, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C0M1: {'acc_os_and_symptom': 0.76, 'acc_os': 0.9657, 'acc_symptom': 0.7886, 'macro_f1_symptom': 0.6482, 'cost_idx': 4844, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C0M0: {'acc_os_and_symptom': 0.7714, 'acc_os': 0.9543, 'acc_symptom': 0.8, 'macro_f1_symptom': 0.6669, 'cost_idx': 4340, 'parse_fail': 0, 'n': 175}

### extract v2

- 부모: v1, 라운드 1
- 변경 이유: 라운드 1: DEV 오답 분석 반영 (prompt_opt/CHANGELOG.md 참고)

- [DEV] 2026-11-25T15:19:09 선정 조합만
  - R1A1F0EV0C0M0: {'acc_os_and_symptom': 0.6743, 'acc_os': 0.7886, 'acc_symptom': 0.8629, 'macro_f1_symptom': 0.7539, 'cost_idx': 4384, 'parse_fail': 0, 'n': 175}
- [TEST] 2026-11-25T15:55:35 최종 시험(참고, 선택 버전 아님)
  - split: test
  - n: 98
  - R1A1F0EV1C1M1: {'acc': 0.6122, 'primary': 0.6122, 'diff_vs_v1': -0.0714, 'ci_lo': -0.1735, 'ci_hi': 0.0408, 'significant': 0, 'cost_idx': 11383}
  - R1A1F0EV0C1M1: {'acc': 0.6429, 'primary': 0.6429, 'diff_vs_v1': -0.0306, 'ci_lo': -0.1429, 'ci_hi': 0.0816, 'significant': 0, 'cost_idx': 5932}
  - R1A1F0EV0C1M0: {'acc': 0.5918, 'primary': 0.5918, 'diff_vs_v1': -0.051, 'ci_lo': -0.1531, 'ci_hi': 0.051, 'significant': 0, 'cost_idx': 6110}
  - R1A1F0EV0C0M1: {'acc': 0.6531, 'primary': 0.6531, 'diff_vs_v1': -0.0204, 'ci_lo': -0.1327, 'ci_hi': 0.0918, 'significant': 0, 'cost_idx': 4406}
  - R1A1F0EV0C0M0: {'acc': 0.6224, 'primary': 0.6224, 'diff_vs_v1': -0.0102, 'ci_lo': -0.1224, 'ci_hi': 0.102, 'significant': 0, 'cost_idx': 4432}

### extract v3

- 부모: v2, 라운드 2
- 변경 이유: DEV: v2의 OS 정확도 95.4% -> 78.9% 하락 확인. 원인은 User Agent 줄과 제품명(Firefox for Android)의 OS를 인정하지 않은 v2 규칙이 라벨링 가이드와 어긋난 것. OS 규칙을 가이드에 맞게 되돌리되 앱·패키지 이름만으로 짐작하는 것은 계속 금지. 증상은 화면오류 정의를 넓히고 증상 없는 개발 작업은 없음으로 유지.

- [DEV] 2026-11-25T15:20:30 선정 조합만
  - R1A1F0EV0C0M0: {'acc_os_and_symptom': 0.8057, 'acc_os': 0.96, 'acc_symptom': 0.8229, 'macro_f1_symptom': 0.7975, 'cost_idx': 4671, 'parse_fail': 0, 'n': 175}
- [DEV] 2026-11-25T15:32:03 후보 5개
  - R1A1F0EV1C1M1: {'acc_os_and_symptom': 0.7714, 'acc_os': 0.9714, 'acc_symptom': 0.7886, 'macro_f1_symptom': 0.7552, 'cost_idx': 11734, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C1M1: {'acc_os_and_symptom': 0.8229, 'acc_os': 0.9829, 'acc_symptom': 0.8343, 'macro_f1_symptom': 0.7732, 'cost_idx': 6010, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C1M0: {'acc_os_and_symptom': 0.8343, 'acc_os': 0.9771, 'acc_symptom': 0.8457, 'macro_f1_symptom': 0.8232, 'cost_idx': 6174, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C0M1: {'acc_os_and_symptom': 0.8229, 'acc_os': 0.9714, 'acc_symptom': 0.8343, 'macro_f1_symptom': 0.7827, 'cost_idx': 4554, 'parse_fail': 0, 'n': 175}
  - R1A1F0EV0C0M0: {'acc_os_and_symptom': 0.8057, 'acc_os': 0.96, 'acc_symptom': 0.8229, 'macro_f1_symptom': 0.7975, 'cost_idx': 4671, 'parse_fail': 0, 'n': 175}
- [TEST] 2026-11-25T15:55:35 최종 시험(한 번 측정). 선택 버전: v3
  - split: test
  - n: 98
  - R1A1F0EV1C1M1: {'acc': 0.6122, 'primary': 0.6122, 'diff_vs_v1': -0.0714, 'ci_lo': -0.1633, 'ci_hi': 0.0204, 'significant': 0, 'cost_idx': 10879}
  - R1A1F0EV0C1M1: {'acc': 0.6735, 'primary': 0.6735, 'diff_vs_v1': 0.0, 'ci_lo': -0.0816, 'ci_hi': 0.0816, 'significant': 0, 'cost_idx': 6006}
  - R1A1F0EV0C1M0: {'acc': 0.6837, 'primary': 0.6837, 'diff_vs_v1': 0.0408, 'ci_lo': -0.051, 'ci_hi': 0.1224, 'significant': 0, 'cost_idx': 6250}
  - R1A1F0EV0C0M1: {'acc': 0.6633, 'primary': 0.6633, 'diff_vs_v1': -0.0102, 'ci_lo': -0.0918, 'ci_hi': 0.0816, 'significant': 0, 'cost_idx': 4522}
  - R1A1F0EV0C0M0: {'acc': 0.6939, 'primary': 0.6939, 'diff_vs_v1': 0.0612, 'ci_lo': -0.0306, 'ci_hi': 0.1633, 'significant': 0, 'cost_idx': 4719}

### extract v4

- 부모: v3, 라운드 3
- 변경 이유: DEV: v3 증상 오답 중 기타->화면오류 18건(v2는 화면오류->기타 8건). 화면오류 정의를 넓힌 v3가 동작·값 문제까지 끌어들임. 화면오류는 '보이는 모양 자체'의 문제로 한정하고, 클릭·포커스·호버·목록 누락·잘못된 값 같은 동작 문제는 기타임을 부정 사례로 명시.

- [DEV] 2026-11-25T15:24:06 선정 조합만
  - R1A1F0EV0C0M0: {'acc_os_and_symptom': 0.7943, 'acc_os': 0.9657, 'acc_symptom': 0.8171, 'macro_f1_symptom': 0.7689, 'cost_idx': 4700, 'parse_fail': 0, 'n': 175}
