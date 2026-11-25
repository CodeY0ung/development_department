"""분류 기법 분해 버전.

v1: 기존 llm_cls.py (기준 없음, 자연어)
v2: + Rubric (라벨 해당/제외 조건)
v3: + Few-shot (라벨당 3개)
v4: + CoT 멀티 스텝 + 최종 라벨 줄 형식
v5: + 빈값 규칙
v6: v5와 같은 내용을 마크다운 구조로 작성 (= llm_cls_v2.py의 구조)

v2~v5는 마크다운 기호를 제거한 평문, v6만 마크다운.
"""
import re

from common import text_call
from llm_cls import SYSTEM_PROMPT as V1_PROMPT

LABELS = ["결함", "개선 요청", "작업"]

ROLE = """# 역할

너는 버그 트래커에 올라온 문의를 3개 라벨 중 하나로 분류하는 분류기다.
입력된 문의의 의도가 어느 라벨에 해당하는지 아래 기준에 따라 판별하라."""

RUBRIC = """## 라벨 기준 (Rubric)

### 결함
- 해당 조건: 기능이 의도한 대로 동작하지 않는다고 알리는 글. 오류, 크래시, 잘못된 결과, 잘못된 표시, 느림, 회귀(이전에는 됐는데 안 됨) 등. 기대하는 동작이 이미 있고 그것과 어긋난다는 내용이다
- 제외 조건: 없는 기능이나 다른 동작을 새로 원하는 글이면 개선 요청, 개발자가 해야 할 내부 작업이면 작업

### 개선 요청
- 해당 조건: 새 기능, 새 옵션, 더 나은 동작을 원한다는 글. 현재 동작이 의도된 것이어도 바꾸거나 더하자는 제안이면 포함한다
- 제외 조건: 의도한 동작이 깨졌다는 글이면 결함, 내부 정비 작업이면 작업

### 작업
- 해당 조건: 개발자가 수행할 내부 작업. 리팩터링, 빌드·CI·테스트 정비, 의존성·라이브러리 업데이트, 문서 갱신, 코드·설정 정리나 삭제, 이전(마이그레이션), 텔레메트리 추가 등 사용자가 겪는 문제나 요구가 아닌 것
- 제외 조건: 사용자가 겪는 오류를 설명하면 결함, 사용자에게 보이는 새 기능을 원하면 개선 요청"""

FEWSHOT = """## 예시 (Few-shot, 라벨당 3개)

### 결함
- "저장 버튼을 누르면 입력한 내용이 전부 사라져요." → 결함
- "업데이트 후에 앱이 시작하자마자 꺼져요." → 결함
- "다크 모드에서 글자가 배경과 같은 색이라 안 보여요." → 결함

### 개선 요청
- "다운로드한 파일을 폴더별로 정리해 주는 옵션이 있으면 좋겠어요." → 개선 요청
- "탭을 우클릭했을 때 '다른 탭 모두 닫기' 메뉴를 추가해 주세요." → 개선 요청
- "검색 기록을 내보내는 기능을 지원해 주세요." → 개선 요청

### 작업
- "오래된 설정 값(prefs)을 코드에서 제거한다." → 작업
- "CI에서 테스트가 실행되지 않으니 워크플로를 수정한다." → 작업
- "빌드 도구를 새 버전으로 올리고 경고를 정리한다." → 작업"""

COT = """## 추론 절차 (CoT, 단계별로 진행)

1. 요지 요약: 문의가 무엇을 말하는지 한 문장으로 요약한다.
2. 기준 대조: 요약한 내용을 3개 라벨의 해당 조건과 제외 조건에 각각 대조한다.
3. 후보 선택: 가장 잘 맞는 라벨 하나를 고르고, 문의 속 근거 문장을 인용한다.
4. 근거 점검: 인용한 근거가 해당 라벨의 해당 조건을 명확히 충족하는지 확인한다."""

EMPTY = """## 빈값 규칙

- 4번 근거 점검에서 근거가 명확하지 않으면 최종 라벨을 빈값으로 둔다.
- 예: "이거 이상해요."처럼 무엇을 원하는지 알 수 없는 문의는 빈값이다.
- 추측으로 라벨을 고르지 않는다. 애매하면 빈값을 선택한다."""

NATURAL_FORMAT = """## 출력 형식

- 포맷 없이 자연어로 한두 문장 답한다.
- 라벨 이름은 **굵게** 표시한다.
- 라벨은 하나만 고른다."""

EMPTY_STANDALONE = """## 빈값 규칙

- 문의에 근거가 명확하지 않으면 라벨을 고르지 않고 **빈값**이라고 굵게 답한다.
- 예: "이거 이상해요."처럼 무엇을 원하는지 알 수 없는 문의는 **빈값**이다.
- 추측으로 라벨을 고르지 않는다. 애매하면 **빈값**을 선택한다."""

FINAL_NO_EMPTY = """## 출력 형식

- 1~4단계의 추론을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 라벨: <라벨 이름>` 으로 끝낸다.
- 라벨 이름은 `결함`, `개선 요청`, `작업` 중 하나다."""

FINAL_EMPTY = """## 출력 형식

- 1~4단계의 추론을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 라벨: <라벨 이름 또는 빈값>` 으로 끝낸다.
- 라벨 이름은 `결함`, `개선 요청`, `작업` 중 정확히 하나다. 빈값이면 콜론 뒤를 비운다."""


def plain(md: str) -> str:
    """마크다운 기호만 제거한 평문. 내용은 그대로 둔다."""
    out = []
    for line in md.splitlines():
        s = line.strip()
        if re.fullmatch(r"-{3,}", s):
            continue
        s = re.sub(r"^#+\s*", "", s).replace("**", "").replace("`", "")
        out.append(s)
    return "\n".join(out)


def join(*parts: str) -> str:
    return "\n\n".join(parts)


PROMPTS = {
    "v1": V1_PROMPT,
    "v2": plain(join(ROLE, RUBRIC, NATURAL_FORMAT)),
    "v3": plain(join(ROLE, RUBRIC, FEWSHOT, NATURAL_FORMAT)),
    "v4": plain(join(ROLE, RUBRIC, FEWSHOT, COT, FINAL_NO_EMPTY)),
    "v5": plain(join(ROLE, RUBRIC, FEWSHOT, COT, EMPTY, FINAL_EMPTY)),
    "v6": join(ROLE, RUBRIC, FEWSHOT, COT, EMPTY, FINAL_EMPTY),
    "v7": plain(join(ROLE, RUBRIC, NATURAL_FORMAT, EMPTY_STANDALONE)),
}

FINAL_PARSED = {"v4", "v5", "v6"}


def parse_natural(text: str) -> str:
    m = re.search(r"\*\*(결함|개선 요청|작업)\*\*", text)
    if m:
        return m.group(1)
    hits = sorted((text.find(label), label) for label in LABELS if label in text)
    return hits[0][1] if hits else "?"


def parse_natural_empty(text: str) -> str:
    if "**빈값**" in text:
        return ""
    return parse_natural(text)


def parse_final(text: str) -> str:
    for line in reversed(text.strip().splitlines()):
        s = line.replace("*", "").replace("`", "").strip()
        if s.startswith("최종 라벨:"):
            value = s.split(":", 1)[1].strip()
            if value in ("", "빈값"):
                return ""
            return value if value in LABELS else "?"
    return "?"


def predict(version: str, inquiry: str) -> dict:
    text, out_tok, latency = text_call(PROMPTS[version], inquiry)
    if version in FINAL_PARSED:
        parser = parse_final
    elif version == "v7":
        parser = parse_natural_empty
    else:
        parser = parse_natural
    return {"pred": parser(text), "out_tok": out_tok, "latency": latency, "raw": text}
