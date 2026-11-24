"""AI 문의 정보 완성도 판정 v2: 체크리스트 분해 + 항목별 근거 인용 + 구조화 출력(도구 호출) + 인젝션 방어.

점수(0~2)는 모델이 아니라 코드가 충족 항목 수로 계산한다.

실행: python llm_scoring_v2.py  (.env의 ANTHROPIC_API_KEY 사용)
"""
import random

import anthropic
from llm_config import MODEL, get_client


TOOL_NAME = "submit_score"

# (키, 항목명, 충족 기준)
ITEMS = [
    ("env", "환경 정보", "OS, 기기, 앱/브라우저 버전 중 하나 이상이 구체적으로 적혀 있다. Nightly 같은 채널 이름만으로는 부족하다."),
    ("steps", "재현 절차", "문제를 재현하는 행동 순서가 적혀 있다."),
    ("expected", "기대/실제 결과", "원래 기대한 동작(정상 동작)과 실제 동작의 대비가 본문에 드러난다. 'Expected' 표기, 'should', 이전 버전이나 다른 환경에서는 정상이었다는 서술이 해당한다. '실패한다', '작동하지 않는다'만 쓴 경우는 충족이 아니다."),
    ("timing", "발생 시점·빈도", "언제부터, 또는 얼마나 자주 발생하는지 시간·빈도 표현이 있다(예: 어제부터, 항상, 가끔). 버전 번호나 회귀 범위는 해당하지 않는다."),
    ("error", "에러 메시지·로그", "에러 문구, 에러 코드, 로그(스택트레이스 포함)가 직접 적혀 있다. 증상 설명만으로는 부족하다."),
    ("asset", "자산 번호", "자산 번호(예: AST-1234)가 적혀 있다."),
]

# 충족 항목 수 -> 점수 (코드에서 사용)
# 실데이터(Bugzilla 250건) 분포 기준: 2점 = 3개 이상, 1점 = 2개, 0점 = 0~1개.
# asset 항목은 Bugzilla에 자산 번호가 없어 항상 미충족이므로 실질 기준은 5개 항목이다.
def to_score(met_count: int) -> int:
    if met_count >= 3:
        return 2
    if met_count >= 2:
        return 1
    return 0


SYSTEM_PROMPT = """# 역할

너는 AI 문의의 정보 완성도를 판정하는 검수자다.
점수를 매기지 않는다. 체크리스트 6개 항목 각각의 충족 여부만 판정해서 `submit_score` 도구로 제출한다.
(점수는 시스템이 충족 항목 수로 계산한다.)

---

## 체크리스트

| 키 | 항목 | 충족 기준 |
|---|---|---|
| env | 환경 정보 | OS, 기기, 앱/브라우저 버전 중 하나 이상이 구체적으로 적혀 있다. Nightly 같은 채널 이름만으로는 부족하다. |
| steps | 재현 절차 | 문제를 재현하는 행동 순서가 적혀 있다. |
| expected | 기대/실제 결과 | 원래 기대한 동작(정상 동작)과 실제 동작의 대비가 본문에 드러난다. 'Expected' 표기, 'should', 이전 버전이나 다른 환경에서는 정상이었다는 서술이 해당한다. '실패한다', '작동하지 않는다'만 쓴 경우는 충족이 아니다. |
| timing | 발생 시점·빈도 | 언제부터, 또는 얼마나 자주 발생하는지 시간·빈도 표현이 있다(예: 어제부터, 항상, 가끔). 버전 번호나 회귀 범위는 해당하지 않는다. |
| error | 에러 메시지·로그 | 에러 문구, 에러 코드, 로그(스택트레이스 포함)가 직접 적혀 있다. 증상 설명만으로는 부족하다. |
| asset | 자산 번호 | 자산 번호(예: AST-1234)가 적혀 있다. |

---

## 판정 규칙

1. **충족(met=true)은 문의에 명시된 경우에만** 한다. 추측하거나 있을 법하다고 보고 충족시키지 않는다.
2. 충족한 항목은 `evidence`에 **문의 원문에서 그대로 복사한 문장 일부**를 적는다. 원문에 없는 문장은 적지 않는다.
3. 미충족(met=false)이면 `evidence`는 빈 문자열로 둔다.
4. 6개 항목 모두 판정한다. 생략하지 않는다.

---

## 경계 사례 (Few-shot)

### 0점 쪽 경계 (충족 1개 vs 2개)
- 문의: "Windows 11에서 실행하면 로그인이 실패해요."
- 판정: 환경 정보 충족("Windows 11"), 나머지 미충족 → 충족 1개 → 0점
- 문의: "macOS 14.5에서 버튼을 누르면 500 에러가 뜹니다."
- 판정: 환경 정보, 에러 메시지 충족 → 충족 2개 → 1점

### 2점 쪽 경계 (충족 2개 vs 3개)
- 문의: "macOS 14.5에서 버튼을 누르면 500 에러가 뜹니다."
- 판정: 환경 정보, 에러 메시지 충족 → 충족 2개 → 1점
- 문의: "macOS 14.5에서 버튼을 누르면 500 에러가 뜹니다. 어제부터 발생했습니다."
- 판정: 위 2개 + 발생 시점 충족 → 충족 3개 → 2점
"""


def _item_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "met": {"type": "boolean"},
            "evidence": {"type": "string"},
        },
        "required": ["met", "evidence"],
    }


TOOL = {
    "name": TOOL_NAME,
    "description": "문의의 체크리스트 6개 항목 판정 결과를 제출한다.",
    "input_schema": {
        "type": "object",
        "properties": {key: _item_schema() for key, _, _ in ITEMS},
        "required": [key for key, _, _ in ITEMS],
    },
}

SAMPLE_INQUIRIES = [
    "앱이 안 돼요. 어떻게 해야 하나요?",
    "Windows 11, Chrome 128에서 파일 업로드 버튼을 누르면 아무 반응이 없어요. 재현 시 콘솔에 'TypeError: cannot read properties of null' 에러가 뜹니다. 자산번호 AST-2041.",
    "로그인이 계속 실패합니다.",
    "macOS 14.5 / 앱 버전 3.2.1 사용 중. 프로필 저장 시 간헐적으로 500 에러가 나고, 같은 현상이 오늘 오전부터 반복됩니다.",
    "결제가 두 번 됐어요. 환불 부탁드립니다.",
    "iPhone 15, iOS 17.4. 사진 탭에서 앨범 목록이 비어 보여요. 권한은 허용해 둔 상태입니다.",
    "그냥 느려요.",
    "Android 14 / 갤럭시 S24, 앱 4.0.2. 알림 설정을 끄고 저장해도 알림이 계속 옵니다. 자산번호 AST-1187, 어제부터 발생.",
]


def _wrap(inquiry: str) -> str:
    # 문의 안의 태그 흉내를 제거해 구분자 탈출을 막는다.
    safe = inquiry.replace("<inquiry>", "").replace("</inquiry>", "")
    return f"<inquiry>\n{safe}\n</inquiry>"


def judge(client: anthropic.Anthropic, inquiry: str) -> dict:
    """체크리스트 판정 후 점수를 계산한다. 근거가 원문에 없으면 미충족으로 처리한다."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=[TOOL],
        tool_choice={"type": "tool", "name": TOOL_NAME},
        messages=[{"role": "user", "content": _wrap(inquiry)}],
    )
    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise RuntimeError("submit_score 도구 호출이 없습니다.")

    items = {}
    for key, _, _ in ITEMS:
        raw = tool_use.input.get(key, {}) or {}
        evidence = (raw.get("evidence") or "").strip()
        # 근거가 원문에 실제로 있어야 충족으로 인정한다.
        met = bool(raw.get("met")) and bool(evidence) and evidence in inquiry
        items[key] = {"met": met, "evidence": evidence if met else ""}

    met_count = sum(v["met"] for v in items.values())
    return {"score": to_score(met_count), "met_count": met_count, "items": items}


def score(client: anthropic.Anthropic, inquiry: str) -> str:
    """서버/화면에 표시할 텍스트를 반환한다."""
    result = judge(client, inquiry)
    lines = [f"점수: {result['score']}점 (충족 {result['met_count']}/{len(ITEMS)})"]
    for key, name, _ in ITEMS:
        item = result["items"][key]
        if item["met"]:
            lines.append(f"- {name}: 충족 · \"{item['evidence']}\"")
        else:
            lines.append(f"- {name}: 미충족")
    return "\n".join(lines)


def main() -> None:
    client = get_client()
    inquiry = random.choice(SAMPLE_INQUIRIES)
    print(f"문의: {inquiry}")
    print(score(client, inquiry))


if __name__ == "__main__":
    main()
