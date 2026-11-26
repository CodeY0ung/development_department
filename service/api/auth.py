"""로그인 API: 가입, 로그인(쿠키 발급), 내 정보, 로그아웃, 관리자의 역할 변경."""
import os
import re

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from service import auth
from service.db.models import User
from service.db.session import get_session

router = APIRouter(prefix="/api/auth")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(min_length=8, max_length=200)
    nickname: str = Field(min_length=1, max_length=40)


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class RoleIn(BaseModel):
    role: str = Field(pattern="^(user|team|fde|admin)$")


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(auth.COOKIE, token, max_age=auth.TOKEN_HOURS * 3600, httponly=True,
                        samesite="lax", secure=False, path="/")


@router.post("/register", status_code=201)
def register(body: RegisterIn, response: Response) -> dict:
    email = body.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(status_code=422, detail="이메일 형식이 맞지 않습니다.")
    with get_session() as s:
        if s.scalar(select(User).where(User.email == email)) is not None:
            raise HTTPException(status_code=409, detail="이미 가입된 이메일입니다.")
        user = User(email=email, nickname=body.nickname.strip(), password_hash=auth.hash_password(body.password), role="user")
        s.add(user)
        s.flush()
        s.expunge(user)
    _set_cookie(response, auth.make_token(user))
    return auth.public_user(user)


@router.post("/login")
def login(body: LoginIn, response: Response) -> dict:
    email = body.email.strip().lower()
    if auth.login_blocked(email):
        raise HTTPException(status_code=429, detail="로그인 시도가 너무 많습니다. 10분 뒤에 다시 시도하세요.")
    user = auth.find_by_email(email)
    # 이메일이 없어도 같은 메시지를 쓴다(계정 존재 여부를 알려 주지 않는다)
    if user is None or user.role == "system" or not auth.verify_password(body.password, user.password_hash):
        auth.record_failure(email)
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 맞지 않습니다.")
    auth.clear_failures(email)
    _set_cookie(response, auth.make_token(user))
    return auth.public_user(user)


@router.post("/logout")
def logout(response: Response, user: User | None = Depends(auth.current_user)) -> dict:
    if user is not None:
        # 토큰 버전을 올려 이 계정의 모든 토큰(다른 기기 포함)을 무효화한다
        with get_session() as s:
            row = s.get(User, user.id)
            row.token_version = (row.token_version or 0) + 1
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True}


# 개발 전용 빠른 로그인. DEV_LOGIN=1일 때만 열린다. 비밀번호 없이 역할별 개발 계정으로 로그인한다.
# 실서비스에서는 DEV_LOGIN을 켜지 않는다(꺼져 있으면 404).
DEV_ACCOUNTS = {
    "user": "dev-user@example.com",
    "team": "dev-team@example.com",
    "fde": "dev-fde@example.com",
    "admin": "dev-admin@example.com",
}


def _dev_enabled() -> bool:
    return os.environ.get("DEV_LOGIN") == "1"


@router.get("/dev-roles")
def dev_roles() -> dict:
    if not _dev_enabled():
        raise HTTPException(status_code=404, detail="Not Found")
    return {"items": list(DEV_ACCOUNTS)}


@router.post("/dev-login/{role}")
def dev_login(role: str, response: Response) -> dict:
    if not _dev_enabled() or role not in DEV_ACCOUNTS:
        raise HTTPException(status_code=404, detail="Not Found")
    with get_session() as s:
        user = s.scalar(select(User).where(User.email == DEV_ACCOUNTS[role]))
        if user is None:
            raise HTTPException(status_code=404, detail="개발용 계정이 없습니다. 가입 후 users_cli로 역할을 정하세요.")
        if user.role != role:
            user.role = role  # 버튼의 역할과 계정의 역할을 맞춘다(개발 전용)
        s.flush()
        s.expunge(user)
    _set_cookie(response, auth.make_token(user))
    return auth.public_user(user)


@router.get("/me")
def me(user: User | None = Depends(auth.current_user)) -> dict:
    if user is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return auth.public_user(user)


@router.get("/users")
def users(_: User = Depends(auth.require("admin"))) -> dict:
    with get_session() as s:
        rows = s.scalars(select(User).where(User.role != "system").order_by(User.id)).all()
        return {"items": [auth.public_user(u) for u in rows]}


@router.post("/users/{user_id}/role")
def set_role(user_id: int, body: RoleIn, me_: User = Depends(auth.require("admin"))) -> dict:
    with get_session() as s:
        user = s.get(User, user_id)
        if user is None or user.role == "system":
            raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
        if user.id == me_.id and body.role != "admin":
            raise HTTPException(status_code=409, detail="자신의 관리자 권한은 내릴 수 없습니다.")
        user.role = body.role
        s.flush()
        s.expunge(user)
        return auth.public_user(user)
