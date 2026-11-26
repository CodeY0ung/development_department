"""Slack 알림(Incoming Webhook). 주소는 .env의 SLACK_WEBHOOK_URL에만 둔다.

- 주소가 없으면 아무것도 하지 않는다(콘솔 알림만 남는다).
- 주소는 로그와 응답에 남기지 않는다. 실패해도 문의 처리는 막지 않는다.
- 보내는 내용은 요약 카드다. 문의 원문 전체는 보내지 않는다.
"""
import json
import logging
import os
import urllib.request

log = logging.getLogger(__name__)
TIMEOUT_SEC = 10


def enabled() -> bool:
    return bool(os.environ.get("SLACK_WEBHOOK_URL"))


def send_slack(text: str) -> bool:
    url = os.environ.get("SLACK_WEBHOOK_URL")
    if not url:
        return False
    req = urllib.request.Request(url, data=json.dumps({"text": text}, ensure_ascii=False).encode("utf-8"),
                                 headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as r:
            return r.status == 200
    except Exception as e:  # noqa: BLE001  (주소를 로그에 남기지 않도록 예외 종류만 기록)
        log.warning("Slack 알림 실패: %s", type(e).__name__)
        return False


def escalation_card(title: str, public_id: str, classify: str | None, os_name: str | None,
                    symptom: str | None, missing_count: int) -> str:
    lines = [
        "*VS Code 문의 팀 전달*",
        f"제목: {title or '제목 없는 문의'}",
        f"접수 번호: `{public_id}`",
        f"분류: {classify or '빈값'} · OS: {os_name or '없음'} · 증상: {symptom or '없음'}",
        f"문의자에게 물을 항목: {missing_count}개",
        "_자동 생성 답변이 맞지 않는다고 문의자가 전달했습니다. 콘솔에서 확인해 주세요._",
    ]
    return "\n".join(lines)
