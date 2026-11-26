"""문서별 추천 조합: 각 문서를 전문으로 읽고, 그 문서가 실제로 한 프롬프트 설계를 한 케이스(조합)로 옮긴다.

2026-11-26 전문 읽기(문서마다 에이전트 하나가 전문을 읽고 원문 인용, 읽은 절, 못 읽은 부분을 보고)에 근거한다.
- 문서가 다루지 않는 과제에는 그 문서의 케이스를 만들지 않는다. 읽을 수 없었던 문서는 케이스를 만들지 않는다(NLBSE 논문 3편).
- 문서가 프롬프트 원문을 공개하지 않은 경우(그림에만 있거나 비공개)에는 문서가 서술한 설계를 우리 과제로 옮긴 해석이며, 그 사실을 note에 적는다.
- 같은 과제에서 모든 케이스를 골든셋 200건 전체에서 잰다(선정이 아니라 비교).
옮기는 규칙: 요인 R(기준표) F(예시) D(분해) P(연쇄) C(CoT) A(정보 부족 처리) M(0 평문/1 마크다운/2 XML 태그),
variant: shots5(라벨당 1개 5개) shots7(7개) shots10(라벨당 2개 섞은 10개) retr3(유사 예시 3개 검색) norule(우선순위 규칙 제거) ev(항목별 증거 인용).
"""

# 내가 본 범위를 구분해서 적는다.
SEEN_FULL = "전문 열람(원문 인용 확인)"
SEEN_NONE = "열지 못함"
_AX = "https://arxiv.org/abs/"
_AXH = "https://arxiv.org/html/"

SOURCES = {
    "anthropic": {
        "name": "Anthropic 공식 문서: Claude 프롬프팅 모범 사례 · Haiku 5.5 안내 · 구조화 출력 · 평가 설계",
        "short": "Anthropic 공식 문서", "kind": "공식 문서",
        "url": "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices",
        "links": [
            {"label": "Claude 프롬프팅 모범 사례", "url": "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices", "seen": SEEN_FULL},
            {"label": "Claude Haiku 5.5 프롬프팅", "url": "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5", "seen": SEEN_FULL},
            {"label": "구조화 출력(JSON Schema)", "url": "https://platform.claude.com/docs/en/build-with-claude/structured-outputs", "seen": "앞부분만 원문 열람, 스키마 한계·필드 순서 절은 요약으로만 확인"},
            {"label": "성공 기준과 평가 설계", "url": "https://platform.claude.com/docs/en/test-and-evaluate/develop-tests", "seen": "앞부분만 원문 열람, 채점 방법·표본 수 절은 요약으로만 확인"},
        ],
        "read": "모범 사례 페이지와 Haiku 5.5 페이지는 처음부터 끝까지. 구조화 출력과 평가 설계 페이지는 각각 뒤쪽 약 3만~6만 자를 요약으로만 확인",
        "found": [
            "예시는 3~5개, 서로 다르게(경계 사례 포함), <example>, <examples> 태그로 감싸라고 권한다",
            "역할은 시스템 프롬프트에 한 문장이라도 두라고 권한다. 분류용 역할 가이드는 없다",
            "긴 문서(2만 토큰 이상 입력 기준)는 질문 위쪽에 두고 질문은 끝에 두라고 한다. 이슈는 이보다 훨씬 짧다",
            "분류는 \"유효한 라벨을 담은 enum 필드의 도구 또는 구조화 출력\"을 쓰라고 한다",
            "손으로 쓴 단계별 계획보다 일반 지시(예: 'think thoroughly')가 낫다고 한다. 하지 말라는 말보다 할 일을 말하라고 한다",
            "Haiku 5.5는 thinking이 기본으로 켜져 있고 effort 기본값은 medium이며, 프롬프트로 thinking을 끌 수 없다. 응답에 내부 추론을 재현하라고 요구하면 reasoning_extraction 거절이 날 수 있다",
            "평가 기준은 구체적이고 측정 가능해야 하고(예: F1 0.85 이상), 가능하면 자동 채점, 양을 우선하라고 한다",
        ],
        "mapped": "시스템에 역할과 기준 설명(R1), 예시 5개(라벨당 1개)를 <examples><example> 태그에 넣고(F, shots5), 전체를 XML 태그 구역으로(M2), 별도 CoT 문구 없음, 구조화 출력, 기본 effort. 점수·추출은 같은 구성(점수는 한 번에 점수, 추출은 예시 5개)",
        "not_replicated": ["effort 비교(low/medium/high)", "문서 인용을 먼저 뽑게 하는 방식", "점수 채점 방법(요약으로만 확인한 절)"],
        "trust": "모델 제작사의 공식 문서(가장 신뢰하는 층). 핵심 두 페이지는 전문 열람",
    },
    "2611.13470": {
        "name": "논문(arXiv 2611.13470): LLM 기반 이슈 분류를 도메인 정보로 개선한 실증 연구(npm 이슈 3분류)",
        "short": "이슈 분류 연구 (2611.13470)", "kind": "논문", "url": _AX + "2611.13470",
        "links": [{"label": "arXiv 2611.13470 (HTML 전문)", "url": _AXH + "2611.13470", "seen": SEEN_FULL + ", 그림 2개와 부록 없음"}],
        "read": "본문 전체(서론~결론, 표 I~V, 참고문헌). 그림은 이미지라 못 읽음",
        "found": [
            "과제: npm 이슈 428건을 Intrinsic Bug / Extrinsic Bug / Not a Bug로 3분류. 모델 6개, 프롬프트 3종, 3회 반복",
            "기준 프롬프트(v0)는 \"정의, 결정 규칙, few-shot 7개\"로 서술되지만 프롬프트 원문과 예시는 논문에 없다(복제 패키지에만 있음)",
            "최고 프롬프트(v1)는 기준 프롬프트에서 규칙 하나('upstream 라이브러리 규칙')를 뺀 것이다. 규칙을 더하거나 관점을 바꾼 v2는 대체로 낮았다",
            "저자 결론: 프롬프트만 고치는 개선은 한계에 닿고, 도메인 규칙을 더하면 오히려 나빠질 수 있다",
            "정확도(다수결): v0 0.706~0.783, v1 0.752~0.815. 6개 중 4개 모델에서 v0→v1이 유의",
            "단계 분리(타당성 → 기원 → 재확인) 파이프라인은 일부 모델에서만 이득이었다",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "기준표(정의와 결정 규칙)와 7개 예시를 쓰되(shots7), 우리 기준표에서 우선순위 규칙 하나를 뺀 것(norule). \"규칙 하나를 뺀 쪽이 최고\"라는 서술을 우리 기준표에 옮긴 해석이다(프롬프트 원문 비공개)",
        "not_replicated": ["단계 분리 파이프라인", "유지·제거한 규칙의 실제 내용", "관리자 댓글을 따로 넣는 입력 구성"],
        "trust": "arXiv 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음",
    },
    "2605.02033": {
        "name": "논문(arXiv 2605.02033): LLM과 프롬프트 엔지니어링으로 Conventional Commit 분류(코드 diff)",
        "short": "커밋 분류 (2605.02033)", "kind": "논문", "url": _AX + "2605.02033",
        "links": [{"label": "arXiv 2605.02033 (HTML 전문)", "url": _AXH + "2605.02033", "seen": SEEN_FULL + ", 그림 3개(프롬프트 예시 포함) 없음"}],
        "read": "본문 전체와 참고문헌. 프롬프트 예시가 있는 그림 3은 이미지라 못 읽음",
        "found": [
            "과제: InfluxDB 커밋 3,200건의 diff를 Conventional Commit 유형으로 분류. 소형 모델(Mistral-7B, LLaMA-3-8B, DeepSeek-R1-32B)",
            "zero-shot은 \"클래스 개요와 지침\", few-shot은 \"각 클래스의 대표 예시\"(개수 미공개, 명확하고 모호하지 않은 것을 골랐다고 함), CoT는 \"짧은 단계별 설명 후 최종 라벨\"",
            "정확도 평균: zero-shot 0.431, few-shot 0.531, CoT 0.468. 모델마다 달라 LLaMA는 few-shot 0.401, CoT 0.323",
            "저자 결론: few-shot이 가장 정확하고 CoT는 추가 이득이 없다. 구조화된 라벨은 다단계 추론보다 패턴 인식에 가깝다",
            "한계: 단일 데이터셋, 입력이 diff라 이슈와 다름, 절대 정확도가 낮음(최고 0.615)",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "클래스 설명과 지침(R1) + 대표 예시(F, 개수 미공개라 라벨당 1개 5개로 가정, shots5), CoT 없음. 논문의 zero-shot 팔(R1 F0)과 CoT 팔(R1 C1)은 다른 케이스(튜토리얼, MSR 2024)와 겹쳐 따로 만들지 않음",
        "not_replicated": ["diff 입력", "예시 선정 기준('명확하고 모호하지 않은 것')의 실제 문구"],
        "trust": "arXiv 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 과제가 이슈 분류가 아님",
    },
    "2505.08263": {
        "name": "논문(arXiv 2505.08263): 버그 데이터셋에 섞인 코드 변경(tangled changes)을 LLM으로 탐지",
        "short": "섞인 변경 탐지 (2505.08263)", "kind": "논문", "url": _AX + "2505.08263",
        "links": [{"label": "arXiv 2505.08263 (HTML 전문)", "url": _AXH + "2505.08263", "seen": SEEN_FULL + ", 그림 4개(프롬프트 전문 포함)와 참고문헌 끝부분 없음"}],
        "read": "1~6절 전체. 프롬프트 전문이 있는 그림 1은 이미지라 못 읽음",
        "found": [
            "과제: 메서드 단위 diff를 Buggy / NotBuggy로 이진 분류(자바 49개 프로젝트 1,764건). 모델 gpt-4o-mini, gpt-4o, gpt-5, gemini-2.0-flash, gpt-oss",
            "프롬프트는 페르소나, 과제, 행동 지침, 출력 형식 4부분. few-shot은 \"클래스당 예시 하나\"로 고정 예시를 재사용",
            "diff만 줄 때 F1 0.767, 커밋 메시지를 함께 주면 0.879. 맥락을 더하는 것이 가장 큰 이득이었다",
            "CoT 단독은 대체로 성능이 떨어졌고, CoT+few-shot이 가장 균형 잡힌 결과(gpt-4o 0.883)였다. few-shot만의 최고는 gpt-5 0.884",
            "한계: 수동 라벨의 주관성, 자바만, 이진 과제",
            "venue/심사 여부: 문서에 적혀 있지 않음(템플릿 자리표시자만 있음)",
        ],
        "mapped": "기준표(행동 지침 역할) + 클래스당 예시 1개(shots5) + CoT(reasoning 먼저). 과제가 코드 변경의 이진 분류라 이슈 5분류로 옮긴 것은 해석이다",
        "not_replicated": ["diff와 메시지 입력 구성", "페르소나 문구(프롬프트 전문이 그림에만 있음)", "임베딩 + MLP 분류기"],
        "trust": "arXiv 프리프린트. venue가 템플릿 자리표시자라 심사 여부 불명. 과제가 이슈 분류가 아님",
    },
    "2603.11780": {
        "name": "논문(arXiv 2603.11780): 생의학 논문 분류에 LLM 활용, 예시 선택 방식과 프롬프트 기법 비교",
        "short": "생의학 분류 (2603.11780)", "kind": "논문", "url": _AX + "2603.11780",
        "links": [{"label": "arXiv 2603.11780 (HTML 전문)", "url": _AXH + "2603.11780", "seen": SEEN_FULL + ", 부록 표 24의 일부와 부록 D·E 없음"}],
        "read": "본문과 참고문헌, 부록 A~C(표 12~23 전체)",
        "found": [
            "과제: PubMed 초록이 체계적 문헌고찰에 포함될지 이진 분류(15개 주제). 소형 로컬 모델 4종, GPT-4.1 mini·nano",
            "유사도로 고른 예시 3개(AUPRC 0.468~0.476)가 무작위로 고른 3개(0.357)와 예시 없음(0.363)보다 크게 좋았다. 클래스 균형 선택은 0.384로 나빴다",
            "예시 수: 0개 0.363, 1개 0.428, 2개 0.452, 3개 0.468, 4개 0.466",
            "CoT 한 번 호출(0.252)과 두 번 호출(관련 구절 추출 후 분류, 0.241), ToT(0.235), 청킹(0.246)은 3-shot(0.476)보다 낮았다. 저자는 비용 대비 정당화되지 않는다고 함",
            "출력 방식: JSON(0.236)이 Token-Word(0.362)보다 낮았다",
            "한계: 이진 분류, 짧은 초록, 로컬 양자화 소형 모델, 프롬프트를 모델별로 튜닝하지 않음. 소형 LLM은 단순 분류기를 못 이김",
            "venue/심사 여부: 본문에 적혀 있지 않음",
        ],
        "mapped": "시스템에는 라벨 정의만(R0, 우리 짧은 정의) 두고, 이슈마다 TF-IDF 코사인 유사도로 풀에서 고른 유사 예시 3개를 유저 프롬프트에 넣음(retr3, 라벨 균형 없음). 논문은 문장 임베딩을 썼고 우리는 임베딩 없이 TF-IDF를 써서 다르다. 검색 풀은 골든셋을 뺀 966건",
        "not_replicated": ["문장 임베딩(MiniLM 등) 기반 검색", "토큰 확률 출력", "2호출 CoT, ToT, 청킹(논문에서 효과 없음)"],
        "trust": "arXiv 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 과제가 논문 분류라 이슈 분류와 다름",
    },
    "msr2024": {
        "name": "논문(MSR 2024, 심사 확인됨): Leveraging GPT-like LLMs to Automate Issue Labeling(Colavito 등)",
        "short": "이슈 라벨링 (MSR 2024)", "kind": "학회 논문", "url": "https://doi.org/10.1145/3643991.3644903",
        "links": [
            {"label": "MSR 2024 프로그램 페이지(채택 확인)", "url": "https://2024.msrconf.org/details/msr-2024-technical-papers/8/Leveraging-GPT-like-LLMs-to-Automate-Issue-Labeling", "seen": "확인용으로 열람"},
            {"label": "저자 공개 프리프린트 PDF(\"Accepted at MSR 2024\")", "url": "https://collab.di.uniba.it/nicole/wp-content/uploads/sites/6/2024/01/ColavitoEtAl_GPT_and_issue_labeling__MSR_2024.pdf", "seen": SEEN_FULL + ", 일부 표가 깨져 수치 일부 불확실"},
            {"label": "DOI 10.1145/3643991.3644903", "url": "https://doi.org/10.1145/3643991.3644903", "seen": "ACM 인쇄본은 열지 않음"},
        ],
        "read": "저자 공개 프리프린트의 초록, 1~6절(방법, 결과, 논의, 위협 요인, 결론). 참고문헌 끝부분과 깨진 표의 일부 수치는 못 읽음",
        "found": [
            "과제: GitHub 이슈를 bug / feature / question / documentation 중 하나로 라벨링(400건 중 테스트 187건). 모델 gpt-3.5-turbo 계열 3종",
            "프롬프트 템플릿: 입력 형식, 작업 설명, 라벨별 설명, (선택) 예시, 입력 이슈, 출력 형식 지시",
            "제로샷 + 라벨 설명이 F1-micro 0.8155(16k 모델)로 충분했다. 1~2샷은 라벨 설명이 있을 때 좋아졌고, few-shot과의 유의한 차이는 없었다",
            "제로샷 출력은 JSON {라벨, 이유}(저자는 CoT라고 부름, 이유는 채점하지 않음), few-shot 출력은 \"Label:\" 한 줄",
            "저자 결론: 제로샷으로 충분하고, 라벨 설명을 두는 것이 안전하다. 예시를 더해도 이득이 없었다",
            "한계: OpenAI 모델만, 데이터가 작음, 온도 0 고정, few-shot에는 CoT 없음",
            "심사: MSR 2024 프로그램 페이지에 채택 논문으로 올라 있고, 저자 프리프린트 머리말에 \"Accepted at MSR 2024\", DOI 10.1145/3643991.3644903",
        ],
        "mapped": "작업 설명 + 라벨별 정의(R1), 예시 없음(F0), 출력에 라벨과 이유(C1, reasoning 필드). 이슈 5분류로 옮김(성능·접근성·보안 라벨은 논문에 없어 우리 정의를 씀)",
        "not_replicated": ["gpt-3.5 모델과 온도 0", "ChatGPT가 만들어 사람이 검수한 라벨 설명 문구", "무작위 예시 선택과 컨텍스트 길이 맞춤"],
        "trust": "학회 논문. MSR 2024 채택을 프로그램 페이지와 프리프린트 머리말로 확인. 읽은 것은 저자 공개 프리프린트",
    },
    "2511.07685": {
        "name": "논문(arXiv 2511.07685): ResearchRubrics, 딥 리서치 에이전트 평가용 프롬프트와 루브릭 벤치마크",
        "short": "ResearchRubrics (2511.07685)", "kind": "논문", "url": _AX + "2511.07685",
        "links": [{"label": "arXiv 2511.07685 (HTML 전문)", "url": _AXH + "2511.07685", "seen": SEEN_FULL + ", 그림과 이미지 표 일부 없음"}],
        "read": "본문 전체와 부록 A~E(부록 E의 채점 프롬프트는 원문 인용)",
        "found": [
            "삼진(충족 1.0 / 부분 충족 0.5 / 미충족 0) 채점과 이진(부분 충족을 합침) 채점을 비교. 판정 모델은 GPT-5, Claude-Sonnet-4.5, Gemini-2.5-Pro, 전문가 9명이 303개 응답에 라벨",
            "이진 채점이 사람과의 일치도가 약 20%p 높다고 저자가 주장(macro-F1 이진 0.72~0.76, 삼진 0.53~0.57)",
            "채점 프롬프트: 시스템 프롬프트에 3단 척도, JSON(verdict, score, confidence, reasoning, evidence_quotes, missing_elements), \"문서에 명시적으로 있는 것만 근거로 평가\"",
            "기준에 구체적인 예시를 넣으면 일치도가 좋아지고, LLM이 기준을 다시 써 주면 15~20점 떨어졌다",
            "한계: 판정 모델이 최전선 모델이고 소형 모델이 아님, 사람끼리의 일치도 수치 없음, 응답 303건",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "5개 항목 이진 판정 + 항목마다 증거 인용(D1 + ev), 기준표(R1), 점수는 충족 개수로 코드 계산. 논문의 채점 프롬프트 전체가 아니라 verdict와 evidence_quotes만 옮김",
        "not_replicated": ["삼진(부분 충족) 팔", "가중치(-5~5)", "confidence, missing_elements 필드", "3개 판정 모델"],
        "trust": "arXiv 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 판정 모델이 최전선 모델이라 소형 모델에는 직접 해당하지 않을 수 있음",
    },
    "2606.08625": {
        "name": "논문(arXiv 2606.08625): 전체 평가에서 구조화된 기준(루브릭)으로, LLM 평가 서베이",
        "short": "루브릭 서베이 (2606.08625)", "kind": "서베이 논문", "url": _AX + "2606.08625",
        "links": [{"label": "arXiv 2606.08625 (HTML 전문)", "url": _AXH + "2606.08625", "seen": SEEN_FULL + ", 참고문헌 끝부분 약 1.8만 자는 요약으로만"}],
        "read": "본문 전체. 서베이이고 자체 실험은 없다",
        "found": [
            "자체 실험이 없고 인용한 연구의 결과를 정리한다. CheckEval은 이 서베이에 인용되어 있지 않다(전문에서 확인)",
            "\"독립적으로 검증 가능한 체크리스트 항목으로 분해하면 스칼라 보상 모델보다 낫다\"는 문장을 다른 연구를 인용해 서술",
            "\"완성도가 높은 과제에서는 상세 루브릭을 쥔 전체(holistic) 판정이 원자(atomic) 판정보다 낫다\"는 Zhang(2026) 결과를 인용",
            "이진 루브릭은 \"좋음과 우수 사이 경계의 해상도를 잃는다\"고 경고. 루브릭 효과는 모델의 최소 추론 능력을 요구한다고 인용",
            "판정자의 순서·위치·자기 선호 편향, 루브릭 문구에 따른 판정 변동을 경고",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "케이스를 만들지 않았다. 실험이 없는 서베이이고, 분해(체크리스트)의 이득은 인용만 있어 근거로 쓸 수 없다. 같은 방향의 직접 실험은 2511.07685를 케이스로 썼다. 서베이의 경고(완성도 과제에서 holistic이 나을 수 있음)는 점수의 '기준표 + 전체 점수' 케이스(튜토리얼)와 비교된다",
        "not_replicated": ["서베이 전체(실험 없음)"],
        "trust": "arXiv 서베이 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 자체 실험 없음",
    },
    "2510.19334": {
        "name": "논문(arXiv 2510.19334): LLM을 이용한 메타데이터 추출(계약서)",
        "short": "메타데이터 추출 (2510.19334)", "kind": "논문", "url": _AX + "2510.19334",
        "links": [{"label": "arXiv 2510.19334 (HTML 전문)", "url": _AXH + "2510.19334", "seen": SEEN_FULL + ", 그림 4(CoT 수치) 없음"}],
        "read": "본문 전체와 참고문헌. CoT 결과 수치가 있는 그림 4는 이미지라 못 읽음",
        "found": [
            "과제: 계약서(CUAD 등)에서 계약명, 당사자, 날짜 같은 필드를 추출. OCR, 청크 선택, LLM 채점기 포함",
            "zero-shot과 few-shot의 비교 실험은 없다. CoT는 날짜 계산, 조건부 조항, 교차 참조 같은 추론이 필요한 필드에 도움이 되고 토큰과 지연이 늘어난다고 서술(수치는 그림 4에만 있고 못 읽음)",
            "프롬프트 전문은 없다. 출력은 타입이 있는 필드의 도구 스키마(extract_metadata)",
            "JSON 도구를 쓰면 점수가 모델마다 다르게 바뀌었다(Claude +0.09, GPT-4o +0.02, Gemini 0)",
            "한계: 한계 절이 없음, 채점기가 에이전트 자신의 출력을 채점함",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "타입 스키마(항상 적용) + CoT(reasoning 먼저, R1). 문서가 CoT를 어떻게 쓰는지 구체적으로 보이지 않아 \"CoT가 추론이 필요한 필드에 도움\"이라는 서술을 옮긴 약한 근거의 케이스다",
        "not_replicated": ["OCR과 청크 선택", "LLM 채점기와 재시도", "CoT 수치(그림에만 있음)"],
        "trust": "arXiv 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 과제가 계약서 추출이고 CoT 근거가 그림에만 있어 약함",
    },
    "2609.22249": {
        "name": "논문(arXiv 2609.22249): 프롬프트 엔지니어링 튜토리얼, 작업 정의와 필요한 맥락만 넣기",
        "short": "프롬프트 튜토리얼 (2609.22249)", "kind": "튜토리얼 논문", "url": _AX + "2609.22249",
        "links": [{"label": "arXiv 2609.22249 (HTML 전문)", "url": _AXH + "2609.22249v1", "seen": SEEN_FULL + ", 참고문헌 일부(32~53번) 없음"}],
        "read": "본문 전체. 튜토리얼이고 \"벤치마크 연구가 아니다\"라고 스스로 밝힌다",
        "found": [
            "7가지 설계 동작: 작업 이름 붙이기, 공통 맥락 만들기, 관점 고르기, 목표 정의, 모든 요소가 제 역할을 하게 하기, 비평·검증 추가, 운영 루프 지정",
            "역할은 관점·기준·책임을 정할 때만 의미가 있고, 아니면 \"장식\"이다. 지시는 긍정문으로 하고 금지는 경계에만 쓴다",
            "프롬프트는 짧게 유지하고(Occam), 엣지 케이스 규칙은 실제 실패가 나온 뒤에 더한다. 답에 필요한 맥락만 넣는다",
            "기계가 읽는 출력은 타입이 있는 이름 필드로 하고, 답 필드 앞에 추론 필드를 두거나 두 번째 패스로 형식화",
            "자체 증거는 없고 다른 연구를 인용: CoT 이득은 주로 수학·기호 과제, 페르소나 162개가 정확도를 올리지 못함, 형식 제한이 추론을 낮출 수 있음",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "목표를 정의하는 짧은 기준표(R1)만 쓰고 예시·분해·CoT는 쓰지 않음(점수는 전체 점수, 추출은 정보 부족 규칙 없이). \"필요한 맥락만, 짧게\"를 옮긴 해석이다. 이 문서가 '가장 짧은 프롬프트'를 추천한다고 한 이전 설명은 틀렸다",
        "not_replicated": ["역할 문구(관점·기준·책임)의 구체 예", "비평·검증 단계", "운영 루프"],
        "trust": "arXiv 튜토리얼 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음. 실험 근거가 없음",
    },
    "2406.06608": {
        "name": "논문(arXiv 2406.06608): The Prompt Report, 프롬프팅 기법 체계적 서베이",
        "short": "The Prompt Report (2406.06608)", "kind": "서베이 논문", "url": _AX + "2406.06608",
        "links": [{"label": "arXiv 2406.06608 v6 (HTML)", "url": _AXH + "2406.06608", "seen": "본문은 절 단위로 읽음, 부록 A와 그림(표 6.1 정확도 등)은 요약 또는 못 읽음"}],
        "read": "서론~결론의 본문 절(few-shot 설계, CoT, 분해와 연쇄, 분류 사례, 출력 형식, 권장 사항). 부록 A와 이미지 그림은 못 읽음",
        "found": [
            "few-shot 설계 결정: 개수(20개 이상에서는 이득이 줄 수 있음), 순서(정확도가 50% 미만~90% 이상으로 갈림), 라벨 분포(한 클래스가 많으면 편향), 라벨 품질(연구마다 엇갈림), 형식, 유사도(대체로 유사 예시가 이로움)",
            "분류와 QA에서는 일반적인(과제 비특화) 지침이 과제 특화 지침보다 나았다는 연구를 인용",
            "자체 MMLU 실험: zero-shot CoT는 zero-shot보다 크게 떨어졌고, few-shot CoT가 가장 좋았다(그림에만 수치)",
            "분류 사례(자살 관련 글 221건): zero-shot 0.40, 10-shot AutoDiCoT 0.53(수동 최고), 20-shot 0.49. 같은 설정 재실행에서 F1이 0.04 흔들림",
            "출력을 구조화하면 성능이 떨어질 수 있다는 연구(Tam)와 오히려 좋아질 수 있다는 반박(Kurt)을 함께 소개",
            "권장: \"단순한 방법부터 시작하고, 방법 성능 주장에 회의적으로 남아라\". 포맷과 예시 순서에 대한 민감도를 시험하라",
            "venue/심사 여부: 문서에 적혀 있지 않음",
        ],
        "mapped": "기준표(R1) + 라벨당 2개를 섞은 10개 예시(shots10, 라벨 균형과 순서 섞기를 반영), 일반적인 지침, CoT 없음. 문서에 정해진 최적 조합은 없어 few-shot 설계 권고를 합친 해석이다",
        "not_replicated": ["AutoDiCoT", "부록의 프롬프트 엔지니어링 기록", "유사도 기반 예시 선택(2603.11780 케이스에서 다룸)"],
        "trust": "arXiv 서베이 프리프린트. 문서에 venue·심사 여부가 적혀 있지 않음",
    },
    "nlbse": {
        "name": "NLBSE'24 이슈 리포트 분류 대회 자료(페이지와 저장소)",
        "short": "NLBSE 대회 자료", "kind": "워크숍 자료", "url": "https://nlbse2024.github.io/tools/",
        "links": [
            {"label": "NLBSE'24 툴 대회 안내", "url": "https://nlbse2024.github.io/tools/", "seen": SEEN_FULL},
            {"label": "대회 저장소(nlbse2024/issue-report-classification)", "url": "https://github.com/nlbse2024/issue-report-classification", "seen": SEEN_FULL + ", 노트북과 데이터 파일은 열지 않음"},
            {"label": "Large Language Models for Issue Report Classification (CEUR)", "url": "https://ceur-ws.org/Vol-3762/500.pdf", "seen": SEEN_NONE + ": PDF가 바이트로만 와서 본문을 읽지 못함"},
            {"label": "Few-Shot Issue Report Classification with Adapters (ACM)", "url": "https://dl.acm.org/doi/10.1145/3643787.3648039", "seen": SEEN_NONE + ": 403(접근 거부)"},
            {"label": "Few-Shot Learning for Issue Report Classification (Colavito 등)", "url": "https://www.semanticscholar.org/paper/Few-Shot-Learning-for-Issue-Report-Classification-Colavito-Lanubile/8fe2ae8b5786b46490942c735fa7a06003b94c74", "seen": SEEN_NONE + ": 403(접근 거부)"},
        ],
        "read": "대회 안내 페이지와 저장소 페이지만. 관련 논문 3편은 전문을 읽지 못함",
        "found": [
            "과제: 이슈를 bug / feature / question으로 분류, 5개 저장소(react, tensorflow, vscode, bitcoin, opencv) 약 3,000건. 저장소별 분류기 5개를 학습",
            "기준선은 SetFit(소량 예시로 미세조정)이고 교차 저장소 F1 평균 0.8270. question이 가장 약한 라벨",
            "이 문서에는 LLM 프롬프트 설계에 대한 내용이 없다",
        ],
        "mapped": "케이스를 만들지 않았다. 프롬프트 설계를 다룬 논문 3편을 읽지 못했다. 앞서 만든 '의도 추출 후 few-shot 분류' 케이스는 읽지 않은 검색 요약에서 가져온 것이라 삭제했다",
        "not_replicated": ["논문 3편의 프롬프트 설계 전부"],
        "trust": "워크숍 자료. 대회 페이지에는 \"제출 논문은 워크숍 논문집에 실린다\"고만 적혀 있고 \"심사\"라는 말은 없다",
    },
    "control": {
        "name": "기법 없음 대조군(우리가 정한 가장 짧은 프롬프트, 문서 아님)",
        "short": "기법 없음 대조군", "kind": "대조군", "url": "",
        "links": [],
        "read": "문서가 아니다. 모든 문서 케이스와 짝지어 비교하는 기준선",
        "found": ["역할과 라벨 이름(또는 항목 이름)만 있고, 기준표·예시·분해·CoT가 없다"],
        "mapped": "R0 F0 D0 P0 C0 A0 (마크다운)",
        "not_replicated": [],
        "trust": "해당 없음",
    },
}


def _f(**kw):
    base = {"R": 0, "F": 0, "D": 0, "P": 0, "C": 0, "A": 0, "M": 1}
    base.update(kw)
    return base


# 문서 -> 과제 -> 케이스. variant는 SOURCES의 mapped에 설명했다.
RECIPES = {
    "anthropic": {
        "classify": {"factors": _f(R=1, F=1, M=2), "variant": "shots5", "note": "역할+기준 설명, 예시 5개(라벨당 1개)를 <example> 태그에, 전체 XML 구조, CoT 문구 없음, 기본 effort"},
        "score": {"factors": _f(R=1, F=1, M=2), "variant": "shots5", "note": "기준 설명 + 예시 5개 + XML 구조, 한 번에 점수(분해를 권하는 문장은 못 읽음)"},
        "extract": {"factors": _f(R=1, F=1, M=2), "variant": "shots5", "note": "기준 설명 + 예시 5개 + XML 구조 + 구조화 출력"},
    },
    "2611.13470": {
        "classify": {"factors": _f(R=1, F=1), "variant": "shots7+norule", "note": "기준 프롬프트(정의·결정 규칙·예시 7개)에서 규칙 하나(우선순위 규칙)를 뺌. 프롬프트 원문 비공개라 해석"},
    },
    "2605.02033": {
        "classify": {"factors": _f(R=1, F=1), "variant": "shots5", "note": "클래스 설명·지침 + 대표 예시(개수 미공개라 5개로 가정), CoT 없음"},
    },
    "2505.08263": {
        "classify": {"factors": _f(R=1, F=1, C=1), "variant": "shots5", "note": "행동 지침 + 클래스당 예시 1개 + CoT(이유를 출력). 프롬프트 전문이 그림에만 있어 해석"},
    },
    "2603.11780": {
        "classify": {"factors": _f(R=0, F=1), "variant": "retr3", "note": "짧은 라벨 정의 + 유사한 과거 이슈 3개를 예시로 검색(TF-IDF, 풀에서 골든셋 제외). 문장 임베딩 대신 TF-IDF"},
    },
    "msr2024": {
        "classify": {"factors": _f(R=1, C=1), "note": "작업 설명 + 라벨별 정의, 예시 없음, 출력에 라벨과 이유(JSON)"},
    },
    "2406.06608": {
        "classify": {"factors": _f(R=1, F=1), "variant": "shots10", "note": "기준표 + 라벨당 2개를 섞은 10개 예시(라벨 균형, 순서 섞기), 일반 지침, CoT 없음"},
    },
    "2511.07685": {
        "score": {"factors": _f(R=1, D=1), "variant": "ev", "note": "항목별 이진 판정 + 증거 인용(\"명시된 것만 근거\"), 점수는 충족 개수로 계산"},
    },
    "2510.19334": {
        "extract": {"factors": _f(R=1, C=1), "note": "타입 스키마 + CoT(reasoning 먼저). CoT 수치는 그림에만 있어 근거가 약함"},
    },
    "2609.22249": {
        "classify": {"factors": _f(R=1), "note": "목표를 정의하는 짧은 기준표만, 예시·분해·CoT 없음"},
        "score": {"factors": _f(R=1), "note": "짧은 기준표 + 한 번에 점수, 예시·분해·CoT 없음"},
        "extract": {"factors": _f(R=1), "note": "짧은 기준표만, 예시·CoT·정보 부족 규칙 없음"},
    },
    "control": {
        "classify": {"factors": _f(), "note": "역할과 라벨 이름만(기법 없음)"},
        "score": {"factors": _f(), "note": "역할과 항목 이름만(기법 없음)"},
        "extract": {"factors": _f(), "note": "역할과 항목 이름만(기법 없음)"},
    },
}

# 2026-11-26 Playwright(Chrome)로 전문을 다시 읽은 결과. 읽은 범위와 못 읽은 부분을 그대로 적는다.
RECOMMENDED_NOT_USED = [
    "TOSEM 2026 Koyuncu \"Exploring Fine-Grained Bug Report Categorization with LLMs and Prompt Engineering\"(DOI 10.1145/3736408, ACM DL 전문 접근 가능): "
    "읽은 범위=초록, 1~2절, 3.3 프롬프트 설계(템플릿과 프롬프트 유형 표 3·4), 4.3 RQ3 결과 전체, 6절 일부, 8 결론. 못 읽음=Figure(그림) 본문, 부록. "
    "심사 여부: ACM TOSEM으로 표기되어 있어 심사 논문으로 확인함. 결과: 프롬프트 유형(CoT, APE, LTM, PS, ToT, MAD, SELF, ITER, SIMP)을 6개 오픈 모델에서 비교, 효과는 모델마다 다름. "
    "CoT 등이 일부 모델에서 중앙값을 올렸고(Finding 12), Haiku가 아닌 모델이라 직접 적용 근거는 약함. 케이스 미작성(사용자 판단 대기).",
    "ICPC 2025 Heo and Lee \"A Study on Applying Large Language Models to Issue Classification\"(DOI 10.1109/ICPC66645.2025.00022, IEEE Xplore): "
    "읽은 범위=초록, 결론(전문 일부). 결론에 따르면 주제는 미세조정(GPT-3.5 Turbo, GPT-4o, Llama 3.1 8B 미세조정)이고, 프롬프트 최적화와 N-shot은 '향후 연구'로 남아 있음. "
    "프롬프트 기법 조합에 대한 근거 없음. 케이스 미작성. 심사 여부: IEEE ICPC 2025 Conference로 확인함.",
    "Aracena 등 \"Applying Large Language Models API to Issue Classification Problem\"(arXiv 2401.04637, ICPC 2025 논문이 재현한 원 연구): "
    "읽은 범위=전문(HTML, 1~5절, 결과 표 1). 내용은 OpenAI 미세조정(fine-tuning) 기반 분류이고, CoT·루브릭 등 프롬프트 기법 실험은 없음. "
    "심사 여부: arXiv 프리프린트. 케이스 미작성.",
    "NLBSE 논문(Colavito 등 few-shot 연구, 어댑터 few-shot, CEUR LLM 이슈 분류): ACM·Semantic Scholar는 403으로 접근 거부, arXiv 검색에는 없음. 읽지 못함. 케이스 미작성.",
    "Pecher 등 \"Revisiting Prompt Sensitivity in LLMs for Text Classification: The Role of Prompt Underspecification\"(arXiv 2602.04297, HTML): "
    "읽은 범위=초록, 1~6절, 한계, 표 1~3(텍스트 추출), 부록 A. 못 읽음=그림 1·2, 부록 B 일부, 참고문헌. 심사 여부 미확인. "
    "결과: 지시 없는 최소 프롬프트는 성능이 낮고 흔들림이 큼. 과제·라벨을 적은 지시형은 대체로 낫지만 그것만으로는 부족하고 일부(AG News 로짓 평가 등)에서는 더 나쁨. "
    "가장 일관된 개선은 예시(클래스당 2개)와 instruction-tuned 모델의 결합. 대상은 LLaMA 3B~13B, 일반 분류 3종(SST2, AG News, MMLU), 조건당 프롬프트 10개. "
    "해석(이 프로젝트 판단): 대조군에는 과제와 라벨 지시가 필요하고, 조건당 문구 1개로는 기법 효과와 문구 편차를 구분하기 어렵다. 레시피 케이스 아님.",
    "Gupta 등 \"An Empirical Study on Improving LLM-Based Issue Classification through Domain-Informed Analysis\"(arXiv 2611.13470, HTML): "
    "읽은 범위=초록, I~VIII절, 표 I~V(텍스트 추출). 못 읽음=그림 1·2, 참고문헌, 프롬프트 전문(본문에 없음). 심사 여부 미확인. "
    "대상: npm 이슈 428건 3분류(내재 버그, 외재 버그, 버그 아님), 모델 6개(Haiku 없음), 입력에 댓글 포함, 설정당 3회 실행 다수결, McNemar+BH 보정. "
    "결과: 프롬프트 최고 정확도 0.815, 도메인 규칙 하나를 뺀 변형이 6개 중 5개 모델에서 최고. 파이프라인 최고 0.827. "
    "주의(이 프로젝트 판단): +1.2%p는 서로 다른 모델끼리의 비교(Gemini-3-Flash 파이프라인 대 Gemini-2.5-Pro 기준선, 같은 2.5-Pro는 0.815로 동일). "
    "분해만 한 구성 A는 macro F1이 3개 모델에서 하락, 1개 거의 동일, 2개 상승. 최종 구성은 다른 judge 모델의 재검사를 포함. "
    "추가 규칙은 같은 428건의 오답 분석에서 나왔고, 독립 검증 30건에는 기준선 수치가 없음. 파이프라인 대 기준선의 유의성 검정은 본문에서 확인하지 못함. 정정: 이 문서의 분류 케이스(shots7+norule)는 이미 RECIPES에 있다. 이번 재열람으로 새 케이스는 추가하지 않음.",
    "ICSE, FSE에서 성능·접근성·보안 라벨을 LLM 프롬프트로 분류한 논문: 찾지 못함.",
    "DAIR.AI Prompt Engineering Guide, DSPy 문서, HELM, lm-evaluation-harness, 실무 블로그: 아직 읽지 않음.",
]


def recipe_cases(task):
    """과제별 (문서, 케이스) 목록. 대조군은 항상 마지막."""
    items = [(src, r[task]) for src, r in RECIPES.items() if task in r and src != "control"]
    return items + [("control", RECIPES["control"][task])]
