"""게시판 API: 문의자끼리 보는 공개 목록과 상세. 골든셋 글은 평가 결과를 함께 보여 준다."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from service import auth, board_sync
from service import inquiry_service as svc
from service.db.models import EvalResult, Inquiry, User
from service.db.session import get_session

router = APIRouter(prefix="/api")


class VisibilityIn(BaseModel):
    visibility: str = Field(pattern="^(public|private)$")


def _author(inq: Inquiry, owners: dict) -> str:
    if inq.source == "golden":
        return "골든셋"
    u = owners.get(inq.owner_id)
    return u.nickname if u else "익명"


@router.get("/board")
def board(_: User | None = Depends(auth.current_user)) -> dict:
    """공개 게시판. 숨김 처리된 글은 빼고, 비공개 글은 작성자 본인에게만 보인다(여기서는 공개 글만)."""
    with get_session() as s:
        rows = s.scalars(select(Inquiry).where(Inquiry.visibility == "public").order_by(Inquiry.id.desc()).limit(300)).all()
        owners = {u.id: u for u in s.scalars(select(User)).all()}
        items = []
        for inq in rows:
            latest = s.scalars(select(EvalResult).where(EvalResult.inquiry_id == inq.id, EvalResult.task == "classify")
                               .order_by(EvalResult.id.desc())).first()
            items.append({
                "public_id": str(inq.public_id), "title": inq.title or "제목 없는 문의", "source": inq.source,
                "status": inq.status, "created_at": inq.created_at.isoformat() if inq.created_at else None,
                "board_label": inq.board_label, "author": _author(inq, owners),
                "classify_pred": (latest.pred or {}).get("value") if latest else None,
                "eval": inq.source == "golden",
                "answer_preview": (inq.answer or "")[:160] or None,
            })
    return {"items": items}


@router.get("/board/{public_id}")
def board_detail(public_id: str, viewer: User | None = Depends(auth.current_user)) -> dict:
    view = svc.get_view(public_id)
    if view is None:
        raise HTTPException(status_code=404, detail="글을 찾을 수 없습니다.")
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == view["public_id"]))
        if inq is None or inq.visibility != "public":
            raise HTTPException(status_code=404, detail="글을 찾을 수 없습니다.")
        owners = {u.id: u for u in s.scalars(select(User)).all()}
        evals = s.scalars(select(EvalResult).where(EvalResult.inquiry_id == inq.id).order_by(EvalResult.id)).all()
        # 모델 성능 데이터(버전별 예측, 정답 라벨)는 FDE 이상만 본다. 다른 사용자에게는 빈 값을 준다.
        can_see_eval = viewer is not None and auth.ROLE_RANK.get(viewer.role, 0) >= auth.ROLE_RANK["fde"]
        ev = [{"version": e.version, "task": e.task, "pred": (e.pred or {}).get("value"), "correct": e.correct}
              for e in evals] if can_see_eval else []
        gold = board_sync.gold_for(inq.source_number) if inq.source == "golden" and can_see_eval else None
        return {
            "public_id": view["public_id"], "title": inq.title, "body": inq.body, "source": inq.source,
            "source_url": inq.source_url, "status": inq.status, "board_label": inq.board_label,
            "author": _author(inq, owners), "answer": inq.answer, "cited_issues": inq.cited_issues or [],
            "missing_questions": inq.missing_questions or [], "eval_results": ev,
            "eval_reference": None if gold is None else {"cls": inq.board_label, "os": gold.get("os"),
                                                          "symptom": gold.get("symptom")},
        }


@router.post("/inquiries/{public_id}/visibility")
def set_visibility(public_id: str, body: VisibilityIn, user: User = Depends(auth.require("user"))) -> dict:
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == public_id))
        if inq is None:
            raise HTTPException(status_code=404, detail="문의를 찾을 수 없습니다.")
        if inq.owner_id != user.id:
            raise HTTPException(status_code=403, detail="본인 문의만 공개 설정을 바꿀 수 있습니다.")
        if inq.visibility == "hidden":
            raise HTTPException(status_code=409, detail="팀이 숨긴 글입니다.")
        inq.visibility = body.visibility
    return {"public_id": public_id, "visibility": body.visibility}
