"""분류 기법 누적 계열 (비용 순 정렬).

순서 기준: 출력 토큰을 늘리지 않는 것 -> 입력만 늘리는 것 -> 출력을 늘리는 것 순.
각 버전은 앞 버전의 내용을 모두 포함한다(출력 형식 섹션만 예외적으로 교체).

v1: 기존 llm_cls.py (기준 없음, 자연어)                       [기준선]
v2: + Rubric + 빈값 규칙 (자연어, 굵게 표시)                   [입력 소폭 증가, 출력 변화 없음]
v3: + Few-shot (라벨당 3개)                                    [입력 증가, 출력 변화 없음]
v4: + 마크다운 구조 (내용 동일)                                 [입력 변화만, 출력 변화 없음]
v5: + CoT 4단계 + 최종 라벨 줄 형식                            [출력 증가 - 가장 비쌈]
v6: v5에서 CoT만 3단계로 압축                                  [출력 증가를 줄인 CoT]

v2~v5는 평문, v4부터 마크다운. (v4 이후는 마크다운 구조 유지)
"""
import re

from cls_versions import (  # 구성 요소 재사용
    EMPTY_STANDALONE,
    FEWSHOT,
    FINAL_EMPTY,
    NATURAL_FORMAT,
    ROLE,
    RUBRIC,
    join,
    parse_final,
    parse_natural_empty,
    plain,
)
from cls_versions import COT as COT_FULL  # noqa: F401  (참고용)
from common import text_call
from llm_cls import SYSTEM_PROMPT as V1_PROMPT

COT_SHORT = """## 추론 절차 (간단 CoT)

1. 증상 요약: 문의의 문제를 한 문장으로 적는다.
2. 후보와 근거: 가장 맞는 라벨과 근거 문장을 적는다.
3. 근거 확인: 근거가 명확하지 않으면 빈값을 택한다."""

COT_FULL_MD = """## 추론 절차 (CoT, 단계별로 진행)

1. 증상 요약: 문의에서 무엇이 어떻게 문제인지 한 문장으로 요약한다.
2. 기준 대조: 요약한 증상을 4개 라벨의 해당 조건과 제외 조건에 각각 대조한다.
3. 후보 선택: 가장 잘 맞는 라벨 하나를 고르고, 문의 속 근거 문장을 인용한다.
4. 근거 점검: 인용한 근거가 해당 라벨의 해당 조건을 명확히 충족하는지 확인한다."""

PROMPTS = {
    "v1": V1_PROMPT,
    "v2": plain(join(ROLE, RUBRIC, EMPTY_STANDALONE, NATURAL_FORMAT)),
    "v3": plain(join(ROLE, RUBRIC, FEWSHOT, EMPTY_STANDALONE, NATURAL_FORMAT)),
    "v4": join(ROLE, RUBRIC, FEWSHOT, EMPTY_STANDALONE, NATURAL_FORMAT),
    "v5": join(ROLE, RUBRIC, FEWSHOT, EMPTY_STANDALONE, COT_FULL_MD, FINAL_EMPTY),
    "v6": join(ROLE, RUBRIC, FEWSHOT, EMPTY_STANDALONE, COT_SHORT, FINAL_EMPTY),
}

FINAL_PARSED = {"v5", "v6"}


def parse_natural_any(text: str) -> str:
    return parse_natural_empty(text)


def predict(version: str, inquiry: str) -> dict:
    text, in_tok, out_tok, latency = text_call(PROMPTS[version], inquiry)
    parser = parse_final if version in FINAL_PARSED else parse_natural_any
    return {"pred": parser(text), "in_tok": in_tok, "out_tok": out_tok,
            "latency": latency, "raw": text}
