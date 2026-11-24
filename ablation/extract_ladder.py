"""추출 기법 누적 계열 (비용 순 정렬).

순서 기준: 출력을 줄이는 구조화 출력 -> 입력만 늘리는 기준/규칙 -> 출력을 늘리는 근거 인용·추론 -> 형식.

e1: 기존 llm_extract.py (자연어 응답, 키워드 휴리스틱으로 파싱)          [기준선]
e2: + 구조화 출력 (submit_extract 도구, enum 강제)                       [출력 감소, 파싱 안정]
e3: + 항목 기준 (증상 클래스 해당/제외, OS 매핑 규칙)                    [입력 증가]
e4: + 없음 규칙 (명시되지 않으면 추측하지 않음)                           [입력 소폭 증가]
e5: + Few-shot (6개)                                                    [입력 증가]
e6: + 항목별 근거 인용 + 원문 검증 (value/evidence 구조)                  [출력 증가]
e7: + 추론 단계 (reasoning 필드에 단서를 먼저 적음)                       [출력 증가]
e8: e7과 같은 내용을 마크다운 구조로                                      [형식만 변경]

e2~e7은 평문, e8만 마크다운.
"""
import re

from common import text_call, tool_call
from cls_versions import join, plain
from llm_extract import SYSTEM_PROMPT as E1_PROMPT

FIELDS = ["asset_id", "os", "symptom"]
OS_ENUM = ["Windows", "macOS", "Linux", "Android", "iOS", "기타", "없음"]
SYMPTOM_ENUM = ["크래시", "응답없음", "화면오류", "연결문제", "기타", "없음"]

ROLE = """# 역할

너는 버그 제보 문의에서 asset_id, os, symptom을 추출하는 추출기다.
추출 결과는 submit_extract 도구로 제출한다."""

FIELDS_SECTION = """## 추출 항목

- asset_id: 자산 번호 (AST-숫자 형식). 없으면 없음.
- os: Windows / macOS / Linux / Android / iOS / 기타 / 없음
- symptom: 크래시 / 응답없음 / 화면오류 / 연결문제 / 기타 / 없음"""

RUBRIC = """## 항목 기준

### symptom
- 크래시: 앱이 꺼지거나 강제 종료되거나 튕김. 제외: 멈춘 채 반응이 없으면 응답없음
- 응답없음: 멈춤, 무한 로딩, 버튼이 반응하지 않음. 제외: 종료되면 크래시
- 화면오류: 화면이 깨지거나 흰 화면, 글자 겹침·잘림. 제외: 화면은 정상인데 연결이 안 되면 연결문제
- 연결문제: 서버·네트워크 연결 실패, 타임아웃, 동기화 실패
- 기타: 위 증상에 해당하지 않음 (예: 느림)

### os
- iPhone, iPad, iPadOS는 iOS다.
- Ubuntu, Fedora 등 배포판은 Linux다.
- ChromeOS는 기타다."""

ABSENT = """## 없음 규칙

- 문의에 명시되지 않은 항목은 추측하지 않고 없음으로 둔다.
- asset_id는 AST-숫자 형식이 문장에 있을 때만 채운다."""

FEWSHOT = """## 예시 (Few-shot)

- "Windows 11 PC에서 첨부 파일을 저장하면 앱이 꺼져요. AST-1001" → asset_id AST-1001, os Windows, symptom 크래시
- "Linux 데스크탑에서 로그인 후 서버에 붙지 못해요." → asset_id 없음, os Linux, symptom 연결문제
- "macOS 15에서 글꼴이 작게 보여요. AST-1002" → asset_id AST-1002, os macOS, symptom 화면오류
- "Android 기기에서 화면이 얼어붙고 복구가 안 돼요." → asset_id 없음, os Android, symptom 응답없음
- "iOS 17 기기에서 앱 첫 화면이 흰색으로만 보여요." → asset_id 없음, os iOS, symptom 화면오류
- "사용법 질문이 있어요." → asset_id 없음, os 없음, symptom 없음"""

OUTPUT_FLAT = """## 출력

- submit_extract 도구를 정확히 한 번 호출한다.
- asset_id, os, symptom을 모두 채운다."""

OUTPUT_EVIDENCE = """## 출력

- submit_extract 도구를 정확히 한 번 호출한다.
- 각 항목에 value와 evidence를 채운다.
- evidence는 문의 원문에서 그대로 복사한 문장 일부다. 근거가 없으면 value는 없음, evidence는 빈 문자열로 둔다."""

COT = """## 추론 단계

- reasoning 필드에 기기·OS 단서, 자산 번호 단서, 증상 단서를 한 줄씩 먼저 적는다.
- 그 다음 나머지 항목을 채운다."""

OUTPUT_REASON = OUTPUT_EVIDENCE + "\n- reasoning을 먼저 채우고, 그 내용에 맞춰 나머지 항목을 채운다."

_BASE = [ROLE, FIELDS_SECTION]

PROMPTS = {
    "e1": E1_PROMPT,
    "e2": plain(join(*_BASE, OUTPUT_FLAT)),
    "e3": plain(join(*_BASE, RUBRIC, OUTPUT_FLAT)),
    "e4": plain(join(*_BASE, RUBRIC, ABSENT, OUTPUT_FLAT)),
    "e5": plain(join(*_BASE, RUBRIC, ABSENT, FEWSHOT, OUTPUT_FLAT)),
    "e6": plain(join(*_BASE, RUBRIC, ABSENT, FEWSHOT, OUTPUT_EVIDENCE)),
    "e7": plain(join(*_BASE, RUBRIC, ABSENT, FEWSHOT, COT, OUTPUT_REASON)),
    "e8": join(*_BASE, RUBRIC, ABSENT, FEWSHOT, COT, OUTPUT_REASON),
}

NESTED = {"e6", "e7", "e8"}  # value/evidence 구조
WITH_REASON = {"e7", "e8"}


def _field_schema(enum):
    return {"type": "string", "enum": enum}


def make_tool(version: str) -> dict:
    enums = {"asset_id": None, "os": OS_ENUM, "symptom": SYMPTOM_ENUM}

    def field(key):
        if key == "asset_id":
            base = {"type": "string"}
        else:
            base = _field_schema(enums[key])
        if version in NESTED:
            return {"type": "object", "properties": {
                "value": base, "evidence": {"type": "string"}},
                "required": ["value", "evidence"]}
        return base

    props = {}
    if version in WITH_REASON:
        props["reasoning"] = {"type": "string"}
    for key in FIELDS:
        props[key] = field(key)
    required = list(props.keys())
    return {
        "name": "submit_extract",
        "description": "문의에서 asset_id, os, symptom을 추출해 제출한다.",
        "input_schema": {"type": "object", "properties": props, "required": required},
    }


TOOLS = {v: make_tool(v) for v in PROMPTS if v != "e1"}

OS_KEYS = [
    ("Windows", ["windows", "윈도우"]),
    ("macOS", ["macos", "mac os", "맥os", "맥 os", "맥북", "맥 "]),
    ("Linux", ["linux", "리눅스", "ubuntu", "우분투", "fedora", "arch"]),
    ("Android", ["android", "안드로이드", "갤럭시"]),
    ("iOS", ["ios", "ipados", "iphone", "아이폰", "ipad", "아이패드"]),
    ("기타", ["chromeos", "chrome os", "크롬os"]),
]
SYMPTOM_KEYS = [
    ("크래시", ["크래시", "강제 종료", "강제종료", "꺼져", "튕", "종료"]),
    ("응답없음", ["응답 없음", "응답없음", "응답을 안", "무한 로딩", "무한로딩", "멈춤", "멈춰", "반응이 없", "반응 없음", "로딩"]),
    ("화면오류", ["화면이 깨", "깨져", "흰 화면", "하얗게", "글자", "겹쳐", "잘려", "화면"]),
    ("연결문제", ["연결", "타임아웃", "접속"]),
    ("기타", ["느려", "기타"]),
]


def _earliest(text: str, table):
    """여러 키워드 중 문장에서 가장 먼저 나오는 라벨. 없으면 '없음'."""
    lower = text.lower()
    best = (10**9, "없음")
    for label, keys in table:
        for k in keys:
            pos = lower.find(k)
            if pos != -1 and pos < best[0]:
                best = (pos, label)
    return best[1]


def parse_natural(text: str) -> dict:
    m = re.search(r"AST-\d+", text)
    return {
        "asset_id": m.group(0) if m else "없음",
        "os": _earliest(text, OS_KEYS),
        "symptom": _earliest(text, SYMPTOM_KEYS),
    }


def predict(version: str, inquiry: str) -> dict:
    if version == "e1":
        text, in_tok, out_tok, latency = text_call(PROMPTS["e1"], inquiry)
        pred = parse_natural(text)
        raw = text
    else:
        tool_input, in_tok, out_tok, latency = tool_call(PROMPTS[version], inquiry, TOOLS[version])
        pred = {}
        for key in FIELDS:
            item = tool_input.get(key)
            if version in NESTED:
                item = item or {}
                value = item.get("value") or "없음"
                evidence = (item.get("evidence") or "").strip()
                # 근거가 원문에 없으면 추출값을 신뢰하지 않는다
                if value != "없음" and (not evidence or evidence not in inquiry):
                    value = "없음"
                pred[key] = value
            else:
                pred[key] = item or "없음"
        raw = str(tool_input)
    return {"pred": pred, "in_tok": in_tok, "out_tok": out_tok, "latency": latency, "raw": raw}
