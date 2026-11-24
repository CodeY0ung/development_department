"""버그 제보 문의에서 asset_id·OS·증상을 추출해 클래스로 라벨링하는 LLM 태스크.

실행: python llm_extract.py  (.env의 ANTHROPIC_API_KEY 사용)
"""
import random

import anthropic
from llm_config import MODEL, get_client



SYSTEM_PROMPT = """너는 버그 제보 문의에서 정보를 추출하는 추출기다.
다음 세 항목을 찾아라.

- asset_id: 자산 번호 (예: AST-1234). 없으면 없음.
- os: 아래 클래스 중 하나. Windows / macOS / Linux / Android / iOS / 기타 / 없음
- 증상: 아래 클래스 중 하나. 크래시 / 응답없음 / 화면오류 / 연결문제 / 기타 / 없음

추출 결과를 자연어로 답하라."""

SAMPLE_INQUIRIES = [
    "Windows 11에서 파일 저장할 때 앱이 강제 종료돼요. 자산번호 AST-2041 입니다.",
    "아이폰 iOS 17.4 쓰는데 로그인 화면에서 한참 빙글빙글 돌기만 해요. AST-1187.",
    "macOS 14.5에서 Wi-Fi 연결이 끊기면 서버 연결 오류가 계속 떠요.",
    "갤럭시 S24(Android 14)에서 메뉴를 누르면 화면이 깨져서 글자가 겹쳐 보입니다. 자산번호 AST-3310.",
    "Ubuntu 22.04에서 설치 후 실행하면 아무 반응이 없어요.",
    "업데이트 후 설정 화면이 하얗게 뜨고 버튼이 안 보여요.",
]


def extract(client: anthropic.Anthropic, inquiry: str) -> str:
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
    print(f"응답: {extract(client, inquiry)}")


if __name__ == "__main__":
    main()
