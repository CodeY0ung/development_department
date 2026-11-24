"""버그 제보 문의를 4개 라벨 중 하나로 분류하는 LLM 태스크 테스트.

실행: python llm_cls.py  (.env의 ANTHROPIC_API_KEY 사용)
"""
import random

import anthropic
from llm_config import MODEL, get_client



SYSTEM_PROMPT = """너는 버그 제보 문의를 분류하는 분류기다.
입력된 문의가 아래 4개 라벨 중 어디에 해당하는지 판별하라.

- 기능 오류: 기능이 동작하지 않거나 잘못 동작하는 문제 (크래시, 에러, 잘못된 결과 등)
- 성능 저하: 느림, 지연, 과도한 리소스 사용 문제
- UI/표시: 화면 깨짐, 글자·레이아웃·버튼 위치 등 표시 문제
- 기타: 위 세 가지에 해당하지 않는 경우

답변은 포맷 없이 자연어로 한두 문장 작성하라."""

SAMPLE_INQUIRIES = [
    "로그인 버튼을 누르면 앱이 갑자기 꺼져요. 안드로이드 13 사용 중입니다.",
    "검색 결과가 뜨는데 3초 넘게 걸려요. 예전엔 바로 떴던 것 같아요.",
    "다크 모드로 바꾸니까 설정 화면 글자가 흰 배경에 안 보입니다.",
    "결제 완료 후 주문 내역에 주문이 안 뜹니다. 결제는 빠져나갔어요.",
    "이미지 업로드 후 미리보기가 세로로 찌그러져서 나와요.",
    "백그라운드에 두고 한참 있다가 돌아오면 배터리가 평소보다 훨씬 빨리 닳아요.",
    "구독 해지 방법이 어디 있는지 모르겠어요.",
    "하단 탭 아이콘이 겹쳐서 눌러도 엉뚱한 메뉴가 열립니다.",
]


def classify(client: anthropic.Anthropic, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    return "".join(getattr(b, "text", "") or "" for b in response.content)


def main() -> None:
    client = get_client()
    inquiry = random.choice(SAMPLE_INQUIRIES)
    print(f"문의: {inquiry}")
    print(f"응답: {classify(client, inquiry)}")


if __name__ == "__main__":
    main()
