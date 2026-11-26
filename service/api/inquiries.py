"""문의 API (PLAN 5장). 문의자 화면과 콘솔 알림이 쓴다."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from service import auth, github
from service import inquiry_service as svc
from service.db.models import Inquiry, User
from service.db.session import get_session

router = APIRouter(prefix="/api")


class InquiryIn(BaseModel):
    title: str = Field(default="", max_length=200)
    body: str = Field(..., max_length=8000)


class FeedbackIn(BaseModel):
    helpful: bool


def _call(fn, *args):
    try:
        return fn(*args)
    except svc.NotFound:
        raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
    except svc.Conflict as e:
        raise HTTPException(status_code=409, detail=str(e) or "이미 처리된 요청입니다.")


@router.get("/github/sample")
def github_sample() -> dict:
    return github.sample()


def _own(public_id: str, user: User) -> None:
    """문의 작성자 본인인지 확인한다. 팀원이라도 남의 문의에 대신 전달하거나 의견을 남기지 않는다."""
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == public_id))
        if inq is None:
            raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
        if inq.owner_id != user.id:
            raise HTTPException(status_code=403, detail="본인 문의만 할 수 있습니다.")


@router.get("/me/inquiries")
def my_inquiries(user: User = Depends(auth.require("user"))) -> dict:
    with get_session() as s:
        rows = s.scalars(select(Inquiry).where(Inquiry.owner_id == user.id).order_by(Inquiry.id.desc())).all()
        return {"items": [{"public_id": str(i.public_id), "title": i.title or "제목 없는 문의", "status": i.status,
                           "visibility": i.visibility, "board_label": i.board_label,
                           "created_at": i.created_at.isoformat() if i.created_at else None} for i in rows]}


@router.post("/inquiries", status_code=201)
def create_inquiry(body: InquiryIn, user: User = Depends(auth.require("user"))) -> dict:
    text = body.body.strip()
    if not text:
        raise HTTPException(status_code=422, detail="내용을 입력해 주세요.")
    source, number, url = "manual", None, None
    pid = svc.create_inquiry(body.title.strip(), text, source, number, url, owner_id=user.id)
    return {"public_id": pid}


@router.get("/inquiries/{public_id}")
def read_inquiry(public_id: str, user: User | None = Depends(auth.current_user)) -> dict:
    """공개 문의는 번호를 아는 누구나 본다. 비공개와 숨김 문의는 작성자와 팀원 이상만 본다(없는 글과 같은 404)."""
    view = svc.get_view(public_id)
    if view is None:
        raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
    if view["visibility"] != "public":
        allowed = user is not None and (user.id == view["owner_id"] or auth.ROLE_RANK.get(user.role, 0) >= auth.ROLE_RANK["team"])
        if not allowed:
            raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
    view.pop("owner_id", None)
    return view


@router.post("/inquiries/{public_id}/escalate")
def escalate(public_id: str, user: User = Depends(auth.require("user"))) -> dict:
    _own(public_id, user)
    return _call(svc.escalate, public_id)


@router.post("/inquiries/{public_id}/feedback")
def feedback(public_id: str, body: FeedbackIn, user: User = Depends(auth.require("user"))) -> dict:
    _own(public_id, user)
    return _call(svc.feedback, public_id, body.helpful)


@router.get("/console/inquiries")
def console_inquiries(_: User = Depends(auth.require("team"))) -> dict:
    return {"items": svc.console_list()}


@router.get("/console/inquiries/{public_id}")
def console_inquiry(public_id: str, _: User = Depends(auth.require("team"))) -> dict:
    d = svc.console_detail(public_id)
    if d is None:
        raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
    return d


@router.post("/console/inquiries/{public_id}/resolve")
def console_resolve(public_id: str, _: User = Depends(auth.require("team"))) -> dict:
    d = svc.resolve_escalations(public_id)
    if d is None:
        raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
    return d


@router.get("/console/notifications")
def notifications(_: User = Depends(auth.require("team"))) -> dict:
    return svc.notifications()


def _set_hidden(public_id: str, hidden: bool) -> dict:
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == public_id))
        if inq is None:
            raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
        inq.visibility = "hidden" if hidden else "public"
    return {"public_id": public_id, "visibility": "hidden" if hidden else "public"}


@router.post("/team/inquiries/{public_id}/hide")
def hide(public_id: str, _: User = Depends(auth.require("team"))) -> dict:
    return _set_hidden(public_id, True)


@router.post("/team/inquiries/{public_id}/unhide")
def unhide(public_id: str, _: User = Depends(auth.require("team"))) -> dict:
    return _set_hidden(public_id, False)
