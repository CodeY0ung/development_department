"""로그인과 권한. 비밀번호는 scrypt로 해시하고, 로그인 토큰은 JWT(HS256)로 만든다.

- 토큰은 HttpOnly 쿠키(triage_session)에 담는다. 브라우저 스크립트는 읽을 수 없다.
- Authorization: Bearer 헤더도 받는다(API 클라이언트용).
- 서명 키는 .env의 JWT_SECRET. 없으면 토큰을 만들지 않고 오류를 낸다.
- 역할: user(문의자) < team(개발팀) < fde(FDE, 성능 평가 화면) < admin(관리자). system은 골든셋 등 시스템이 만든 글의 작성자다.
"""
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from service.db.models import User
from service.db.session import get_session

COOKIE = "triage_session"
TOKEN_HOURS = 12
ROLE_RANK = {"user": 1, "team": 2, "fde": 3, "admin": 4}
FAIL_WINDOW_SEC = 600  # 10분 동안
FAIL_LIMIT = 5        # 실패가 이 번호를 넘으면 잠시 막는다
_fails: dict[str, deque] = defaultdict(deque)


def login_blocked(email: str) -> bool:
    q = _fails[email.lower()]
    now = time.time()
    while q and now - q[0] > FAIL_WINDOW_SEC:
        q.popleft()
    return len(q) >= FAIL_LIMIT


def record_failure(email: str) -> None:
    _fails[email.lower()].append(time.time())


def clear_failures(email: str) -> None:
    _fails.pop(email.lower(), None)


def _secret() -> str:
    key = os.environ.get("JWT_SECRET")
    if not key:
        raise RuntimeError("JWT_SECRET이 없습니다. .env에 설정하세요.")
    return key


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(digest.hex(), digest_hex)


def make_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "role": user.role, "tv": user.token_version, "iat": now,
               "exp": now + timedelta(hours=TOKEN_HOURS)}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def read_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, _secret(), algorithms=["HS256"])
    except (jwt.PyJWTError, RuntimeError):
        return None


def _token_from(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get(COOKIE)


def current_user(request: Request) -> User | None:
    """로그인하지 않았거나 토큰이 틀리면 None. DB에서 사용자를 다시 읽어 역할 변경을 바로 반영한다."""
    token = _token_from(request)
    if not token:
        return None
    claims = read_token(token)
    if not claims:
        return None
    with get_session() as s:
        user = s.get(User, int(claims["sub"]))
        if user is None or claims.get("tv", 0) != user.token_version:
            return None  # 로그아웃으로 무효화된 토큰
        s.expunge(user)
        return user


def require(min_role: str):
    """역할 검사 의존성. 로그인하지 않았으면 401, 권한이 모자라면 403."""
    def dependency(user: User | None = Depends(current_user)) -> User:
        if user is None:
            raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
        if user.role != "system" and ROLE_RANK.get(user.role, 0) < ROLE_RANK[min_role]:
            raise HTTPException(status_code=403, detail="이 화면을 볼 권한이 없습니다.")
        return user
    return dependency


def public_user(user: User) -> dict:
    return {"id": user.id, "email": user.email, "nickname": user.nickname, "role": user.role}


def find_by_email(email: str) -> User | None:
    with get_session() as s:
        row = s.scalar(select(User).where(User.email == email.lower()))
        if row is not None:
            s.expunge(row)
        return row
