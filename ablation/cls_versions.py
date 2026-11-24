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

LABELS = ["기능 오류", "성능 저하", "UI/표시", "기타"]

ROLE = """# 역할

너는 버그 제보 문의를 4개 라벨 중 하나로 분류하는 분류기다.
입력된 문의가 어느 라벨에 해당하는지 아래 기준에 따라 판별하라."""

RUBRIC = """## 라벨 기준 (Rubric)

### 기능 오류
- 해당 조건: 기능이 동작하지 않거나, 크래시·에러·잘못된 결과를 내는 문제. 스크린리더·키보드 접근이 동작하지 않는 접근성 문제도 포함한다
- 제외 조건: 느림이 핵심이면 성능 저하, 화면 모양이 핵심이면 UI/표시

### 성능 저하
- 해당 조건: 응답·로딩·반영이 느리거나, 과도한 CPU·배터리·메모리 사용이 핵심인 문제
- 제외 조건: 결과가 틀리거나 동작하지 않으면 기능 오류

### UI/표시
- 해당 조건: 글자·버튼·레이아웃·아이콘·색 등 보이는 모습이 깨지거나 잘못 보이는 문제
- 제외 조건: 화면은 정상인데 기능이 틀리면 기능 오류

### 기타
- 해당 조건: 버그가 아닌 문의(사용법, 계정·결제, 기능 제안 등)이거나, 개발 작업·테스트·빌드·정리 요청처럼 사용자가 겪는 증상이 아닌 것. 위 세 라벨에 속하지 않는 경우도 포함한다
- 제외 조건: 동작 오류나 화면 문제를 설명하고 있으면 기타가 아니다"""

FEWSHOT = """## 예시 (Few-shot, 라벨당 3개)

### 기능 오류
- "저장 버튼을 누르면 입력한 내용이 전부 사라져요." → 기능 오류
- "계산기에서 12+3을 누르면 15가 나와요." → 기능 오류
- "다운로드한 파일이 항상 0바이트로 저장돼요." → 기능 오류

### 성능 저하
- "목록 화면을 여는 데 10초 넘게 걸려요." → 성능 저하
- "스크롤만 해도 기기가 뜨거워지고 배터리가 빨리 닳아요." → 성능 저하
- "메시지를 보내면 상대방 화면에 반영되기까지 1분쯤 걸려요." → 성능 저하

### UI/표시
- "글자 크기를 키우면 버튼 글자가 잘려서 보여요." → UI/표시
- "가로 모드로 돌리면 하단 메뉴가 화면 밖으로 밀려나요." → UI/표시
- "라이트 모드에서 아이콘이 배경과 거의 같은 색이라 안 보여요." → UI/표시

### 기타
- "회원 탈퇴는 어디에서 할 수 있나요?" → 기타
- "다크 모드 기능을 추가해 주시면 좋겠어요." → 기타
- "결제 영수증을 이메일로 다시 받고 싶어요." → 기타"""

COT = """## 추론 절차 (CoT, 단계별로 진행)

1. 증상 요약: 문의에서 무엇이 어떻게 문제인지 한 문장으로 요약한다.
2. 기준 대조: 요약한 증상을 4개 라벨의 해당 조건과 제외 조건에 각각 대조한다.
3. 후보 선택: 가장 잘 맞는 라벨 하나를 고르고, 문의 속 근거 문장을 인용한다.
4. 근거 점검: 인용한 근거가 해당 라벨의 해당 조건을 명확히 충족하는지 확인한다."""

EMPTY = """## 빈값 규칙

- 4번 근거 점검에서 근거가 명확하지 않으면 최종 라벨을 빈값으로 둔다.
- 예: "앱이 이상해요."처럼 증상을 특정할 수 없는 문의는 빈값이다.
- 추측으로 라벨을 고르지 않는다. 애매하면 빈값을 선택한다."""

NATURAL_FORMAT = """## 출력 형식

- 포맷 없이 자연어로 한두 문장 답한다.
- 라벨 이름은 **굵게** 표시한다.
- 라벨은 원칙적으로 하나만 고른다. 서로 다른 두 가지 문제가 본문에 각각 분명히 있을 때만 둘째 라벨을 덧붙인다."""

EMPTY_STANDALONE = """## 빈값 규칙

- 문의에 근거가 명확하지 않으면 라벨을 고르지 않고 **빈값**이라고 굵게 답한다.
- 예: "앱이 이상해요."처럼 증상을 특정할 수 없는 문의는 **빈값**이다.
- 추측으로 라벨을 고르지 않는다. 애매하면 **빈값**을 선택한다."""

FINAL_NO_EMPTY = """## 출력 형식

- 1~4단계의 추론을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 라벨: <라벨 이름>` 으로 끝낸다.
- 라벨 이름은 `기능 오류`, `성능 저하`, `UI/표시`, `기타` 중 하나다."""

FINAL_EMPTY = """## 출력 형식

- 1~4단계의 추론을 자연어로 작성한다.
- 마지막 줄은 반드시 `최종 라벨: <라벨 이름 또는 빈값>` 으로 끝낸다.
- 라벨 이름은 `기능 오류`, `성능 저하`, `UI/표시`, `기타` 중 정확히 하나다. 빈값이면 콜론 뒤를 비운다."""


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
    m = re.search(r"\*\*(기능 오류|성능 저하|UI/표시|기타)\*\*", text)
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
