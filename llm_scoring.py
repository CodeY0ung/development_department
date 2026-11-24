"""AI 문의의 정보 완성도를 0~2점으로 판정하는 LLM 스코어링 태스크.

실행: python llm_scoring.py  (.env의 ANTHROPIC_API_KEY 사용)
"""
import random

import anthropic
from llm_config import MODEL, get_client



SYSTEM_PROMPT = """AI 문의의 정보 완성도를 0~2점으로 판정하라."""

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


def score(client: anthropic.Anthropic, inquiry: str) -> str:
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
    print(f"응답: {score(client, inquiry)}")


if __name__ == "__main__":
    main()
