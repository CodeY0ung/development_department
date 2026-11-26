"""문의 처리: 접수, 체이닝 파이프라인(분류 → 추출 → 점수 → 연결·답변), 전달, 도움 여부, 알림.

접수는 바로 응답하고 처리는 작업 풀에서 뒤에 한다. 상태와 단계 결과는 PostgreSQL에 남긴다.
체이닝 프롬프트는 평가(v1)와 같은 명세를 쓴다. 점수는 항목 판정(D)을 쓰는데, 이 조합(체이닝 + D)은 아직 평가하지 않았다.
"""
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update

from llm_config import get_client
from service import chain, notify, store, tools
from service import prompts as P
from service.agent import run_agent
from service.db.models import Escalation, Inquiry, InquiryFeedback, Run, StageResult, ToolCall
from service.db.session import get_session
from service.pipeline import missing_from
from service.tasks import run_task

log = logging.getLogger(__name__)
PIPELINE_VERSION = "chain-v1+score-D"
STAGES = ("classify", "extract", "score", "link_answer")
SCORE_FACTORS = P.factor_dict(D=1)
NOTICE_FAILED = "처리 중 오류가 나서 답변을 만들지 못했습니다. 잠시 후 다시 문의해 주세요."
NOTICE_NO_ANSWER = "자동 답변을 만들지 못했습니다. 팀에 전달해 주시면 확인해 드립니다."
NOTICE_RESTART = "서버가 재시작되어 처리가 중단되었습니다. 다시 문의해 주세요."

_executor = ThreadPoolExecutor(max_workers=int(os.environ.get("TRIAGE_WORKERS", "4")), thread_name_prefix="triage")


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


class _StageFailed(Exception):
    pass


def _latest_outputs(inq: Inquiry) -> dict:
    run = inq.runs[-1] if inq.runs else None
    out = {}
    if run:
        for sr in run.stages:  # id 순서: 나중 기록이 최신
            out[sr.stage] = sr
    return out


def _now():
    return datetime.now(timezone.utc)


def _parse(public_id: str) -> UUID | None:
    try:
        return UUID(public_id)
    except (ValueError, TypeError):
        return None


def _spec(task: str):
    if task == "score":
        return chain.spec_v1("score", SCORE_FACTORS)
    return chain.spec_v1(task)


def _usage_of(r) -> dict:
    return {"in_tok": r.in_tok, "out_tok": r.out_tok, "cache_read_tok": r.cache_read_tok}


def _run_stage(run_id: int, stage: str, upstream: dict | None, fn):
    """단계 하나를 실행하고 결과를 저장한다. fn은 (output, usage, tool_calls)를 돌려준다."""
    with get_session() as s:
        sr = StageResult(run_id=run_id, stage=stage, status="running", upstream=upstream)
        s.add(sr)
        s.flush()
        sid = sr.id
    t0 = time.time()
    output, usage, calls, error = None, {}, [], None
    try:
        output, usage, calls = fn()
    except Exception as e:  # noqa: BLE001  (단계 실패는 기록하고 흐름을 멈춘다)
        error = f"{type(e).__name__}: {e}"
        log.warning("단계 %s 실패: %s", stage, error)
    with get_session() as s:
        sr = s.get(StageResult, sid)
        sr.status = "failed" if error else "done"
        sr.error = error
        sr.output = output
        sr.in_tok = usage.get("in_tok", 0)
        sr.out_tok = usage.get("out_tok", 0)
        sr.cache_read_tok = usage.get("cache_read_tok", 0)
        sr.latency_ms = int((time.time() - t0) * 1000)
        sr.prompt_version = f"{PIPELINE_VERSION}:{stage}" if stage != "link_answer" else "agent-v1"
        for seq, c in enumerate(calls, 1):
            s.add(ToolCall(stage_result_id=sid, seq=seq, name=str(c.get("action", "?"))[:40],
                           args=c.get("args"), result=c.get("result_summary")))
    if error:
        raise _StageFailed(stage)
    return output


def _task_stage(client, task: str, issue: str, extras):
    def fn():
        r = run_task(_spec(task), issue, client, extras=extras)
        out = {"pred": r.pred}
        if task == "score":
            out["met"] = r.met
        return out, _usage_of(r), []
    return fn


def _link_stage(client, issue: str, summary: dict, missing: list, exclude):
    def fn():
        ar = run_agent(issue, summary, client, exclude=exclude)
        questions = tools.request_missing_info(missing)["questions"] if missing else []
        out = {"answer": ar.answer, "cited_issues": ar.cited_issues, "questions": questions}
        usage = {"in_tok": ar.in_tok, "out_tok": ar.out_tok, "cache_read_tok": ar.cache_read_tok}
        return out, usage, ar.trace
    return fn


def _process(inquiry_id: int, run_id: int) -> dict:
    client = get_client()
    with get_session() as s:
        inq = s.get(Inquiry, inquiry_id)
        issue = f"{inq.title}\n{inq.body}" if inq.title else inq.body
        source_number = inq.source_number
        s.execute(update(Run).where(Run.id == run_id).values(status="running"))
        inq.status = "processing"

    cls = _run_stage(run_id, "classify", None, _task_stage(client, "classify", issue, None))["pred"]
    ext = _run_stage(run_id, "extract", {"classify": cls},
                     _task_stage(client, "extract", issue, chain.upstream_extras("extract", cls)))["pred"]
    sc = _run_stage(run_id, "score", {"extract": ext},
                    _task_stage(client, "score", issue, chain.upstream_extras("score", ext)))
    missing = missing_from(sc.get("met")) or []
    summary = {"classify": cls, "score": sc["pred"], "extract": ext, "missing_fields": missing}
    return _run_stage(run_id, "link_answer", {"classify": cls, "extract": ext, "score": sc["pred"]},
                      _link_stage(client, issue, summary, missing, source_number))


def _finish(inquiry_id: int, run_id: int, la: dict) -> None:
    cited = []
    for number in la.get("cited_issues") or []:
        row = store.get_issue(number)
        if row:
            cited.append({"number": row["number"], "title": row["title"], "url": row["url"]})
    answer = (la.get("answer") or "").strip() or None
    with get_session() as s:
        inq = s.get(Inquiry, inquiry_id)
        inq.status = "done"
        inq.answer = answer
        inq.cited_issues = cited
        inq.missing_questions = la.get("questions") or []
        inq.notice = None if answer else NOTICE_NO_ANSWER
        cls_out = (_latest_outputs(inq).get("classify") or None)
        inq.board_label = (cls_out.output or {}).get("pred") or None if cls_out and cls_out.output else None
        s.execute(update(Run).where(Run.id == run_id).values(status="done", finished_at=_now()))


def _fail(inquiry_id: int, run_id: int, error: str) -> None:
    with get_session() as s:
        inq = s.get(Inquiry, inquiry_id)
        inq.status = "failed"
        inq.notice = NOTICE_FAILED
        s.execute(update(Run).where(Run.id == run_id).values(status="failed", error=error[:500], finished_at=_now()))


def _run_pipeline(inquiry_id: int, run_id: int) -> None:
    try:
        la = _process(inquiry_id, run_id)
        _finish(inquiry_id, run_id, la)
    except _StageFailed as e:
        _fail(inquiry_id, run_id, f"단계 실패: {e}")
    except Exception as e:  # noqa: BLE001
        log.exception("문의 처리 중 예기치 않은 오류")
        _fail(inquiry_id, run_id, f"{type(e).__name__}: {e}")


def create_inquiry(title: str, body: str, source: str = "manual", source_number: int | None = None,
                   source_url: str | None = None, owner_id: int | None = None) -> str:
    """문의를 저장하고 처리를 뒤에서 시작한다. 공개 접수 번호(public_id)를 돌려준다."""
    with get_session() as s:
        inq = Inquiry(title=title, body=body, source=source, source_number=source_number,
                      source_url=source_url, status="queued", owner_id=owner_id, visibility="public")
        s.add(inq)
        s.flush()
        run = Run(inquiry_id=inq.id, pipeline_version=PIPELINE_VERSION, status="queued")
        s.add(run)
        s.flush()
        pid, iid, rid = str(inq.public_id), inq.id, run.id
    _executor.submit(_run_pipeline, iid, rid)
    return pid


def get_view(public_id: str) -> dict | None:
    """문의자 화면용 공개 정보만. 분류·점수 값, 토큰, 프롬프트 정보는 빼고 단계의 상태만 준다."""
    pid = _parse(public_id)
    if pid is None:
        return None
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == pid))
        if inq is None:
            return None
        run = inq.runs[-1] if inq.runs else None
        latest = {}
        if run:
            for sr in run.stages:  # id 순서이므로 나중 기록이 최신
                latest[sr.stage] = sr
        stages = []
        for name in STAGES:
            sr = latest.get(name)
            if sr:
                status = sr.status
            elif run and run.status in ("queued", "running"):
                status = "pending"
            else:
                status = "skipped"
            stages.append({"stage": name, "status": status})
        fb = inq.feedback
        return {
            "public_id": str(inq.public_id),
            "owner_id": inq.owner_id,
            "visibility": inq.visibility,
            "title": inq.title,
            "body": inq.body,
            "source": inq.source,
            "source_number": inq.source_number,
            "source_url": inq.source_url,
            "status": inq.status,
            "escalated": any(e.resolved_at is None for e in inq.escalations),
            "feedback": None if fb is None else ("helpful" if fb.helpful else "not_helpful"),
            "stages": stages,
            "answer": inq.answer,
            "cited_issues": list(inq.cited_issues or []),
            "missing_questions": list(inq.missing_questions or []),
            "notice": inq.notice,
        }


def escalate(public_id: str) -> dict:
    """문의자가 "팀에 전달"을 누른다. 이미 전달된 건이면 그대로 둔다."""
    pid = _parse(public_id)
    if pid is None:
        raise NotFound()
    card = None
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == pid))
        if inq is None:
            raise NotFound()
        if inq.status != "done":
            raise Conflict("답변이 준비된 뒤에 팀에 전달할 수 있습니다.")
        if not any(e.resolved_at is None for e in inq.escalations):
            s.add(Escalation(inquiry_id=inq.id))
            card = _card_for(inq)
    if card and notify.enabled():
        _executor.submit(notify.send_slack, card)  # 요청을 기다리게 하지 않는다
    return get_view(public_id)


def _card_for(inq: Inquiry) -> str:
    """Slack 요약 카드. 최신 실행의 단계 출력에서 분류, OS, 증상을 가져온다. 원문은 넣지 않는다."""
    run = inq.runs[-1] if inq.runs else None
    out = {}
    if run:
        for sr in run.stages:
            if sr.output:
                out[sr.stage] = sr.output
    cls = (out.get("classify") or {}).get("pred")
    ext = (out.get("extract") or {}).get("pred") or {}
    return notify.escalation_card(inq.title, str(inq.public_id), cls, ext.get("os"), ext.get("symptom"),
                                  len(inq.missing_questions or []))


def feedback(public_id: str, helpful: bool) -> dict:
    pid = _parse(public_id)
    if pid is None:
        raise NotFound()
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == pid))
        if inq is None:
            raise NotFound()
        if inq.status != "done":
            raise Conflict("답변이 준비된 뒤에 의견을 남길 수 있습니다.")
        if inq.feedback is not None:
            raise Conflict("이미 의견을 남기셨습니다.")
        s.add(InquiryFeedback(inquiry_id=inq.id, helpful=helpful))
    return get_view(public_id)


def notifications() -> dict:
    """콘솔 알림(1단계): 해결되지 않은 팀 전달 건과 최근 문의. Slack은 나중에 같은 내용을 보낸다."""
    with get_session() as s:
        esc = s.execute(select(Escalation, Inquiry).join(Inquiry, Escalation.inquiry_id == Inquiry.id)
                        .where(Escalation.resolved_at.is_(None))
                        .order_by(Escalation.requested_at.desc()).limit(30)).all()
        recent = s.scalars(select(Inquiry).order_by(Inquiry.id.desc()).limit(20)).all()
        items = [{"kind": "escalated", "public_id": str(i.public_id), "title": i.title or "제목 없는 문의",
                  "at": e.requested_at.isoformat()} for e, i in esc]
        items += [{"kind": "new", "public_id": str(i.public_id), "title": i.title or "제목 없는 문의",
                   "at": i.created_at.isoformat()} for i in recent]
    items.sort(key=lambda x: x["at"], reverse=True)
    return {"open_escalations": len(esc), "items": items[:40]}


def recover_interrupted() -> int:
    """서버가 처리 도중 꺼졌으면 남은 건을 실패로 바꾼다. 다시 시작하는 기능은 아직 없다."""
    with get_session() as s:
        n = s.execute(update(Inquiry).where(Inquiry.status.in_(["queued", "processing"]))
                      .values(status="failed", notice=NOTICE_RESTART)).rowcount
        s.execute(update(Run).where(Run.status.in_(["queued", "running"]))
                  .values(status="failed", error="서버 재시작", finished_at=_now()))
    return n



def console_list(limit: int = 100) -> list[dict]:
    """콘솔 목록: 문의별 상태, 분류, 팀 전달 여부, 의견. 원문 전체는 빼고 제목만 준다."""
    with get_session() as s:
        rows = s.scalars(select(Inquiry).order_by(Inquiry.id.desc()).limit(limit)).all()
        items = []
        for inq in rows:
            stages = _latest_outputs(inq)
            cls = stages.get("classify")
            fb = inq.feedback
            items.append({
                "public_id": str(inq.public_id),
                "title": inq.title or "제목 없는 문의",
                "source": inq.source,
                "status": inq.status,
                "created_at": inq.created_at.isoformat() if inq.created_at else None,
                "classify": (cls.output or {}).get("pred") if cls and cls.output else None,
                "escalated": any(e.resolved_at is None for e in inq.escalations),
                "feedback": None if fb is None else ("helpful" if fb.helpful else "not_helpful"),
            })
        return items


def console_detail(public_id: str) -> dict | None:
    """콘솔 상세: 단계별 입력(앞 단계 값), 출력, 토큰, 시간, 도구 호출, 전달 기록. 내부 정보 포함."""
    pid = _parse(public_id)
    if pid is None:
        return None
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == pid))
        if inq is None:
            return None
        run = inq.runs[-1] if inq.runs else None
        stages = []
        if run:
            for sr in run.stages:
                stages.append({
                    "stage": sr.stage, "status": sr.status, "upstream": sr.upstream, "output": sr.output,
                    "prompt_version": sr.prompt_version, "in_tok": sr.in_tok, "out_tok": sr.out_tok,
                    "cache_read_tok": sr.cache_read_tok, "latency_ms": sr.latency_ms, "error": sr.error,
                    "tool_calls": [{"seq": t.seq, "name": t.name, "args": t.args, "result": t.result}
                                   for t in sr.tool_calls],
                })
        fb = inq.feedback
        return {
            "public_id": str(inq.public_id), "title": inq.title, "body": inq.body, "source": inq.source,
            "source_number": inq.source_number, "source_url": inq.source_url, "status": inq.status,
            "created_at": inq.created_at.isoformat() if inq.created_at else None,
            "run": None if run is None else {"status": run.status, "pipeline_version": run.pipeline_version,
                                             "error": run.error},
            "stages": stages, "answer": inq.answer, "cited_issues": list(inq.cited_issues or []),
            "missing_questions": list(inq.missing_questions or []), "notice": inq.notice,
            "feedback": None if fb is None else ("helpful" if fb.helpful else "not_helpful"),
            "escalations": [{"requested_at": e.requested_at.isoformat(),
                             "resolved_at": e.resolved_at.isoformat() if e.resolved_at else None}
                            for e in inq.escalations],
        }


def resolve_escalations(public_id: str) -> dict | None:
    """팀이 확인했음을 기록한다. 열린 전달 건을 모두 닫는다."""
    pid = _parse(public_id)
    if pid is None:
        return None
    with get_session() as s:
        inq = s.scalar(select(Inquiry).where(Inquiry.public_id == pid))
        if inq is None:
            return None
        for e in inq.escalations:
            if e.resolved_at is None:
                e.resolved_at = _now()
    return console_detail(public_id)
