"""문서별 추천 조합: 각 문서가 추천하는 방식을 하나의 케이스(조합)로 만들어 문서별로 비교한다.

여러 문서의 추천을 섞지 않는다. 문서 하나가 어떤 과제에 대해 말한 방식만 그 과제의 한 케이스로 옮긴다.
문서가 다루지 않는 과제에는 그 문서의 케이스를 만들지 않는다. 문서마다 평가 건수가 같도록 골든셋 200건 전체에서 잰다(선정이 아니라 비교이므로 스크리닝/홀드아웃 분리를 쓰지 않는다).
서로 다른 문서의 추천이 같은 조합으로 옮겨지면 같은 조합이므로 결과도 같다(그 사실도 비교 결과의 일부다).

옮기는 규칙: 요인 R(루브릭) F(few-shot) D(분해) P(연쇄) C(CoT) A(정보 부족 처리) M(0 평문/1 마크다운/2 XML 태그).
문서가 권하지 않은 요인은 끈다. 문서에 없는 해석은 `note`에 적었다. 근거는 2026-11-26 조사 때 읽은 범위이며(검색 요약, 일부 문서 원문), 논문 대부분은 원문 전체를 읽지 않았다.
"""

SOURCES = {
    "anthropic": {
        "title": "Anthropic 공식 프롬프팅 가이드 (Claude best practices + Haiku 5.5 페이지 + 평가 문서)",
        "url": "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices",
        "read": "공식 페이지를 에이전트가 부분 요약으로 읽음(일부는 요약 기반)",
    },
    "2611.13470": {
        "title": "An Empirical Study on Improving LLM-Based Issue Classification through Domain-Informed Analysis",
        "url": "https://arxiv.org/abs/2611.13470",
        "read": "검색 요약만(기준 프롬프트 = 정의 + 결정 규칙 + few-shot 7개)",
    },
    "2605.02033": {
        "title": "Conventional Commit Classification using LLMs and Prompt Engineering",
        "url": "https://arxiv.org/abs/2605.02033",
        "read": "검색 요약만(few-shot 최고, CoT 추가 이득 없음)",
    },
    "2505.08263": {
        "title": "LLM-Based Detection of Tangled Code Changes",
        "url": "https://arxiv.org/abs/2505.08263",
        "read": "검색 요약만(few-shot + CoT 혼합이 최고, CoT 단독은 더 나쁨)",
    },
    "nlbse": {
        "title": "NLBSE 이슈 분류 연구(Colavito 등, 의도 추출 + few-shot)",
        "url": "https://nlbse2024.github.io/tools/",
        "read": "검색 요약만, 워크숍 자료",
    },
    "2603.11780": {
        "title": "Large Language Models for Biomedical Article Classification",
        "url": "https://arxiv.org/abs/2603.11780",
        "read": "검색 요약만(관련 구절을 먼저 뽑는 2호출 변형)",
    },
    "2606.08625": {
        "title": "From Holistic Evaluation to Structured Criteria: Rubrics Across the Evolving LLM Landscape (+ CheckEval, ResearchRubrics)",
        "url": "https://arxiv.org/abs/2606.08625",
        "read": "검색 요약만(이진 체크리스트가 전체 점수보다 사람과 일치도 높음)",
    },
    "2510.19334": {
        "title": "Metadata Extraction Leveraging Large Language Models",
        "url": "https://arxiv.org/abs/2510.19334",
        "read": "검색 요약만(스키마 타입 제약 + CoT가 추론 필드에 도움)",
    },
    "2609.22249": {
        "title": "A Tutorial on Prompt Engineering: From Messy Thoughts to AI Workflows",
        "url": "https://arxiv.org/abs/2609.22249",
        "read": "초록만(가장 긴 프롬프트가 가장 강하지 않다, 필요한 맥락만)",
    },
}


def _f(**kw):
    base = {"R": 0, "F": 0, "D": 0, "P": 0, "C": 0, "A": 0, "M": 1}
    base.update(kw)
    return base


# 문서 -> 과제 -> 케이스. 같은 조합이 여러 문서에 나올 수 있다.
RECIPES = {
    "anthropic": {
        "classify": {"factors": _f(R=1, F=1, M=2), "note": "시스템에 역할, 기준을 명확히 설명, 다양한 예시, XML 태그로 구조화, 별도 CoT 문구 없음(thinking은 기본 켜짐), 기본 effort"},
        "score": {"factors": _f(R=1, F=1, M=2), "note": "평가 문서의 상세 루브릭 + 예시 + XML. 분해를 권하는 문장은 못 읽어 한 번에 점수를 매기는 방식으로 옮김"},
        "extract": {"factors": _f(R=1, F=1, M=2), "note": "기준 + 예시 + XML + 구조화 출력"},
    },
    "2611.13470": {
        "classify": {"factors": _f(R=1, F=1), "note": "정의 + 결정 규칙 + few-shot 기준 프롬프트"},
    },
    "2605.02033": {
        "classify": {"factors": _f(R=0, F=1), "note": "few-shot만, CoT 없음"},
    },
    "2505.08263": {
        "classify": {"factors": _f(R=1, F=1, C=1), "note": "few-shot + CoT 혼합"},
    },
    "nlbse": {
        "classify": {"factors": _f(R=1, F=1, P=1), "note": "의도·현상을 먼저 추출(1호출) 후 few-shot 분류(2호출)"},
    },
    "2603.11780": {
        "classify": {"factors": _f(R=1, P=1), "note": "관련 내용을 먼저 뽑고(1호출) 분류(2호출), few-shot 없음"},
    },
    "2606.08625": {
        "score": {"factors": _f(R=1, D=1), "note": "이진 체크리스트 + 코드로 점수 계산"},
    },
    "2510.19334": {
        "extract": {"factors": _f(R=1, C=1), "note": "스키마 제약 + CoT(reasoning 먼저), few-shot 없음"},
    },
    "2609.22249": {
        "classify": {"factors": _f(), "note": "가장 짧은 프롬프트(역할 + 라벨 이름만)"},
        "score": {"factors": _f(), "note": "가장 짧은 프롬프트"},
        "extract": {"factors": _f(), "note": "가장 짧은 프롬프트"},
    },
}


def recipe_cases(task):
    """과제별 (문서, 케이스) 목록."""
    return [(src, r[task]) for src, r in RECIPES.items() if task in r]
