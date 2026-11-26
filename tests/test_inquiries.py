"""문의 API 테스트. LLM은 가짜 클라이언트로 바꾼다(실제 호출 없음). 전체 흐름(접수, 처리, 전달, 의견, 알림)을 확인한다."""
import time

import pytest
from fastapi.testclient import TestClient

from llm_config import LLMResult
from service import github, inquiry_service
from service.app import app
from service.github import Unavailable, scrub


class FakeClient:
    fail_task = None  # 이 과제에서만 실패하게 한다

    def call(self, system, user, schema=None, task="default", params=None, schema_name="submit", model=None):
        if task == FakeClient.fail_task:
            raise RuntimeError("테스트용 실패")
        data = {
            "classify": {"label": "결함"},
            "extract": {"os": "Windows", "symptom": "크래시"},
            "score": {"env": True, "steps": True, "expected": False, "timing": False, "error": False},
            "agent_step": {"action": "final", "answer": "비슷한 이슈가 보이지만 원인은 확인되지 않았습니다.", "cited_issues": []},
        }[task]
        return LLMResult(data=data, text="", in_tok=10, out_tok=5, cache_read_tok=0, cache_write_tok=0,
                         latency=0.01, stop_reason="end_turn")


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    FakeClient.fail_task = None
    monkeypatch.setattr(inquiry_service, "get_client", lambda: FakeClient())
    yield
    FakeClient.fail_task = None


@pytest.fixture
def client():
    """팀원으로 가입해 로그인한 클라이언트. 문의 작성자와 콘솔 사용자가 같아 전달·의견 흐름을 모두 확인한다."""
    import uuid
    from sqlalchemy import select
    from service.db.models import User
    from service.db.session import get_session
    with TestClient(app) as c:
        email = f"team-{uuid.uuid4().hex[:8]}@example.com"
        c.post("/api/auth/register", json={"email": email, "password": "password-123", "nickname": "팀테스트"})
        with get_session() as s:
            s.scalar(select(User).where(User.email == email)).role = "team"
        yield c


def wait_done(client, pid, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        v = client.get(f"/api/inquiries/{pid}").json()
        if v["status"] not in ("queued", "processing"):
            return v
        time.sleep(0.1)
    raise AssertionError("처리 시간 초과")


def test_scrub_hides_email_and_mention():
    assert scrub("write x@y.com and @alice") == "write user@example.com and @user"


def test_sample_falls_back_to_saved_sample_when_github_is_down(client, monkeypatch):
    def down(n):
        raise Unavailable("테스트")
    monkeypatch.setattr(github, "_page", down)
    r = client.get("/api/github/sample")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "saved_sample"
    assert body["number"] and len(body["body"]) >= 200


def test_full_flow_then_escalate_and_feedback(client):
    r = client.post("/api/inquiries", json={"title": "Terminal crash", "body": "Steps: open terminal. It crashes."})
    assert r.status_code == 201
    pid = r.json()["public_id"]

    v = wait_done(client, pid)
    assert v["status"] == "done"
    assert v["answer"].startswith("비슷한 이슈")
    assert [s["status"] for s in v["stages"]] == ["done", "done", "done", "done"]
    assert len(v["missing_questions"]) == 3  # expected, timing, error가 빠졌다
    assert v["escalated"] is False and v["feedback"] is None
    # 문의자 화면에는 내부 판정 값이 나오지 않는다
    # 단계 이름과 상태만 보이고, 판정 값(OS, 증상, 분류 라벨, 점수 항목)은 보이지 않는다
    text = str(v)
    assert "Windows" not in text and "크래시" not in text and "met" not in text
    assert "label" not in text

    assert client.post(f"/api/inquiries/{pid}/feedback", json={"helpful": True}).json()["feedback"] == "helpful"
    assert client.post(f"/api/inquiries/{pid}/feedback", json={"helpful": False}).status_code == 409

    e = client.post(f"/api/inquiries/{pid}/escalate").json()
    assert e["escalated"] is True
    assert client.post(f"/api/inquiries/{pid}/escalate").json()["escalated"] is True  # 두 번 눌러도 한 건

    note = client.get("/api/console/notifications").json()
    assert note["open_escalations"] >= 1
    assert any(i["kind"] == "escalated" and i["public_id"] == pid for i in note["items"])


def test_empty_body_is_rejected(client):
    assert client.post("/api/inquiries", json={"title": "", "body": "   "}).status_code == 422


def test_unknown_inquiry_is_404(client):
    assert client.get("/api/inquiries/not-a-uuid").status_code == 404
    assert client.post("/api/inquiries/00000000-0000-0000-0000-000000000000/escalate").status_code == 404


def test_failed_stage_skips_later_stages_and_blocks_escalation(client):
    FakeClient.fail_task = "extract"
    pid = client.post("/api/inquiries", json={"title": "", "body": "Something breaks on Linux."}).json()["public_id"]
    v = wait_done(client, pid)
    assert v["status"] == "failed"
    assert [s["status"] for s in v["stages"]] == ["done", "failed", "skipped", "skipped"]
    assert v["notice"]
    assert client.post(f"/api/inquiries/{pid}/escalate").status_code == 409


def test_escalation_sends_slack_card_without_url_and_without_body(client, monkeypatch):
    sent = []
    from service import notify
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/T000/B000/SECRETTEST")
    monkeypatch.setattr(notify, "send_slack", lambda text: sent.append(text) or True)
    pid = client.post("/api/inquiries", json={"title": "Card test", "body": "Body text that must not be sent."}).json()["public_id"]
    wait_done(client, pid)
    assert client.post(f"/api/inquiries/{pid}/escalate").status_code == 200
    # 실행기는 비동기이므로 잠시 기다린다
    end = time.time() + 10
    while not sent and time.time() < end:
        time.sleep(0.05)
    assert sent, "Slack 카드가 전송되지 않았습니다"
    card = sent[0]
    assert pid in card and "Card test" in card
    assert "SECRETTEST" not in card and "hooks.slack.com" not in card
    assert "Body text that must not be sent" not in card


def test_console_list_detail_and_resolve(client):
    pid = client.post("/api/inquiries", json={"title": "Console test", "body": "Something crashes on start."}).json()["public_id"]
    wait_done(client, pid)
    client.post(f"/api/inquiries/{pid}/escalate")
    items = client.get("/api/console/inquiries").json()["items"]
    row = next(i for i in items if i["public_id"] == pid)
    assert row["escalated"] is True and row["classify"] == "결함"
    d = client.get(f"/api/console/inquiries/{pid}").json()
    stages = {s["stage"]: s for s in d["stages"]}
    assert stages["extract"]["upstream"] == {"classify": "결함"}  # 체이닝: 앞 단계 값이 기록된다
    assert stages["link_answer"]["tool_calls"] is not None
    assert client.get("/api/console/inquiries/not-a-uuid").status_code == 404
    r = client.post(f"/api/console/inquiries/{pid}/resolve").json()
    assert all(e["resolved_at"] for e in r["escalations"])
    assert client.get(f"/api/inquiries/{pid}").json()["escalated"] is False
