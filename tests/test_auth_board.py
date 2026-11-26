"""로그인, 권한, 게시판, 평가 반영 테스트."""
import uuid

import pytest
from fastapi.testclient import TestClient

from llm_config import LLMResult
from service import inquiry_service
from service.app import app


class FakeClient:
    def call(self, system, user, schema=None, task="default", params=None, schema_name="submit", model=None):
        data = {"classify": {"label": "결함"}, "extract": {"os": "없음", "symptom": "기타"},
                "score": {"env": False, "steps": False, "expected": False, "timing": False, "error": False},
                "agent_step": {"action": "final", "answer": "답변입니다.", "cited_issues": []}}[task]
        return LLMResult(data=data, text="", in_tok=1, out_tok=1, cache_read_tok=0, cache_write_tok=0,
                         latency=0.01, stop_reason="end_turn")


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    monkeypatch.setattr(inquiry_service, "get_client", lambda: FakeClient())


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def signup(client, nickname="tester"):
    email = f"{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "password-123", "nickname": nickname})
    assert r.status_code == 201, r.text
    return email, r


def promote(email, role):
    from service.db.models import User
    from service.db.session import get_session
    from sqlalchemy import select
    with get_session() as s:
        s.scalar(select(User).where(User.email == email)).role = role


def test_anonymous_cannot_submit_or_see_console(client):
    client.cookies.clear()
    assert client.post("/api/inquiries", json={"title": "x", "body": "crash on start"}).status_code == 401
    assert client.get("/api/console/inquiries").status_code == 401


def test_user_cannot_open_console_but_team_can(client):
    email, _ = signup(client)
    assert client.get("/api/console/inquiries").status_code == 403
    promote(email, "team")
    assert client.get("/api/console/inquiries").status_code == 200


def test_login_sets_httponly_cookie_and_me_works(client):
    email, _ = signup(client)
    client.cookies.clear()
    bad = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", json={"email": email, "password": "password-123"})
    assert ok.status_code == 200
    assert "httponly" in ok.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").json()["email"] == email


def test_bearer_token_works(client):
    email, _ = signup(client)
    token = client.cookies.get("triage_session")
    client.cookies.clear()
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["email"] == email


def test_inquiry_is_public_by_default_and_on_board_with_label(client):
    signup(client)
    pid = client.post("/api/inquiries", json={"title": "Board post", "body": "Terminal crashes on start."}).json()["public_id"]
    for _ in range(50):
        import time
        if client.get(f"/api/inquiries/{pid}").json()["status"] == "done":
            break
        time.sleep(0.1)
    board = client.get("/api/board").json()["items"]
    row = next(i for i in board if i["public_id"] == pid)
    assert row["board_label"] == "결함"
    assert row["author"]


def test_only_owner_can_change_visibility_and_hidden_leaves_board(client):
    email, _ = signup(client)
    pid = client.post("/api/inquiries", json={"title": "Vis", "body": "Crash when saving."}).json()["public_id"]
    client.cookies.clear()
    other_email, _ = signup(client, "other")
    assert client.post(f"/api/inquiries/{pid}/visibility", json={"visibility": "private"}).status_code == 403
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": email, "password": "password-123"})
    assert client.post(f"/api/inquiries/{pid}/visibility", json={"visibility": "private"}).status_code == 200
    assert all(i["public_id"] != pid for i in client.get("/api/board").json()["items"])
    client.post("/api/inquiries/" + pid + "/visibility", json={"visibility": "public"})
    promote(email, "team")
    client.post(f"/api/team/inquiries/{pid}/hide")
    assert all(i["public_id"] != pid for i in client.get("/api/board").json()["items"])


def test_golden_questions_are_on_board_with_eval_results(client):
    from service import board_sync
    board_sync.sync_all()  # 평가 결과가 저장된 뒤의 게시판 상태
    board = client.get("/api/board").json()["items"]
    golden = [i for i in board if i["source"] == "golden"]
    assert len(golden) == 200
    # 일반 사용자(비로그인)에게는 모델 성능 데이터가 나가지 않는다
    anon = client.get(f"/api/board/{golden[0]['public_id']}").json()
    assert anon["eval_results"] == [] and anon["eval_reference"] is None
    # FDE에게는 버전별 결과와 정답 라벨이 나간다
    client.cookies.clear()
    fde_email, _ = signup(client, "fde-board")
    promote(fde_email, "fde")
    detail = client.get(f"/api/board/{golden[0]['public_id']}").json()
    versions = {e["version"] for e in detail["eval_results"]}
    assert {"v0", "v1"} <= versions
    assert detail["eval_reference"]["cls"] == detail["board_label"]


def test_eval_sync_updates_board_results(client, monkeypatch):
    from service import board_sync
    before = board_sync.sync_version("v1")
    assert before == 600
    # 같은 버전을 다시 올려도 줄 수가 같고 중복되지 않는다
    assert board_sync.sync_version("v1") == 600
    from service.db.models import EvalResult
    from service.db.session import get_session
    from sqlalchemy import func, select
    with get_session() as s:
        n = s.scalar(select(func.count()).select_from(EvalResult).where(EvalResult.version == "v1"))
    assert n == 600


def test_admin_changes_roles(client):
    email, r = signup(client)
    uid = r.json()["id"]
    client.cookies.clear()
    admin_email, _ = signup(client, "boss")
    promote(admin_email, "admin")
    client.post("/api/auth/login", json={"email": admin_email, "password": "password-123"})
    assert client.post(f"/api/auth/users/{uid}/role", json={"role": "team"}).json()["role"] == "team"
    assert any(u["email"] == email for u in client.get("/api/auth/users").json()["items"])


def test_private_inquiry_is_hidden_from_others_and_anonymous(client):
    owner_email, _ = signup(client, "owner")
    pid = client.post("/api/inquiries", json={"title": "Secret", "body": "Crash on save."}).json()["public_id"]
    client.post(f"/api/inquiries/{pid}/visibility", json={"visibility": "private"})
    assert client.get(f"/api/inquiries/{pid}").status_code == 200  # 작성자 본인
    client.cookies.clear()
    assert client.get(f"/api/inquiries/{pid}").status_code == 404  # 비로그인
    signup(client, "stranger")
    assert client.get(f"/api/inquiries/{pid}").status_code == 404  # 다른 사용자
    client.cookies.clear()
    team_email, _ = signup(client, "teammate")
    promote(team_email, "team")
    assert client.get(f"/api/inquiries/{pid}").status_code == 200  # 팀원


def test_hidden_inquiry_is_visible_to_owner_and_team_only(client):
    owner_email, _ = signup(client, "owner2")
    pid = client.post("/api/inquiries", json={"title": "Hidden", "body": "Crash on open."}).json()["public_id"]
    client.cookies.clear()
    team_email, _ = signup(client, "team2")
    promote(team_email, "team")
    client.post(f"/api/team/inquiries/{pid}/hide")
    assert client.get(f"/api/inquiries/{pid}").status_code == 200
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": owner_email, "password": "password-123"})
    assert client.get(f"/api/inquiries/{pid}").status_code == 200
    client.cookies.clear()
    signup(client, "stranger2")
    assert client.get(f"/api/inquiries/{pid}").status_code == 404


def test_logout_revokes_existing_tokens(client):
    email, _ = signup(client, "logout-user")
    token = client.cookies.get("triage_session")
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    client.cookies.clear()
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_login_is_blocked_after_repeated_failures(client):
    from service import auth
    email, _ = signup(client, "throttle")
    client.cookies.clear()
    auth.clear_failures(email)
    for _ in range(auth.FAIL_LIMIT):
        assert client.post("/api/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": email, "password": "password-123"})
    assert blocked.status_code == 429
    auth.clear_failures(email)
    assert client.post("/api/auth/login", json={"email": email, "password": "password-123"}).status_code == 200


def test_evaluation_results_are_for_fde_and_admin_only(client):
    anon_status = client.get("/api/results").status_code
    assert anon_status == 401
    team_email, _ = signup(client, "dev-team-eval")
    promote(team_email, "team")
    assert client.get("/api/results").status_code == 403
    assert client.get("/api/results/ladder").status_code == 403
    assert client.get("/api/results/rules").status_code == 403
    client.cookies.clear()
    fde_email, _ = signup(client, "fde-eval")
    promote(fde_email, "fde")
    assert client.get("/api/results").status_code == 200
    assert client.get("/api/results/v0").status_code == 200
    assert client.get("/results/ladder").status_code == 200
    assert client.get("/api/console/inquiries").status_code == 200  # fde는 개발팀 권한을 포함한다
    client.cookies.clear()
    admin_email, _ = signup(client, "admin-eval")
    promote(admin_email, "admin")
    assert client.get("/api/results").status_code == 200
    assert client.get("/api/auth/users").status_code == 200


def test_fde_role_can_be_assigned_by_admin(client):
    target_email, target = signup(client, "to-fde")
    target_id = target.json()["id"]
    client.cookies.clear()
    admin_email, _ = signup(client, "admin-role")  # 마지막에 가입해야 관리자 쿠키가 남는다
    promote(admin_email, "admin")
    r = client.post(f"/api/auth/users/{target_id}/role", json={"role": "fde"})
    assert r.status_code == 200 and r.json()["role"] == "fde"


def test_dev_login_is_closed_by_default(client, monkeypatch):
    monkeypatch.delenv("DEV_LOGIN", raising=False)
    assert client.get("/api/auth/dev-roles").status_code == 404
    assert client.post("/api/auth/dev-login/user").status_code == 404


def test_dev_login_sets_the_requested_role_when_enabled(client, monkeypatch):
    from service.api.auth import DEV_ACCOUNTS
    monkeypatch.setenv("DEV_LOGIN", "1")
    assert client.get("/api/auth/dev-roles").json()["items"] == ["user", "team", "fde", "admin"]
    email = DEV_ACCOUNTS["fde"]
    # 계정이 없는 경우에는 404 안내를 준다. 있는 경우에는 역할을 맞춰 로그인한다.
    r = client.post("/api/auth/dev-login/fde")
    if r.status_code == 404:
        assert "개발용 계정이 없습니다" in r.json()["detail"]
    else:
        assert r.status_code == 200 and r.json()["role"] == "fde"
        assert client.get("/api/auth/me").json()["role"] == "fde"
