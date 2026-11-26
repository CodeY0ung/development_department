"""게시판 ↔ 골든셋 ↔ 평가 결과 연결.

- seed_golden(): 골든셋 200건의 질문(요약+본문)을 게시판 글로 만든다. 작성자는 시스템 계정이다. 같은 문항은 한 번만 만든다.
- sync_version(v): 평가 버전(v0, v0repeat, v1)의 문항별 예측과 정답 일치 여부를 eval_results에 다시 쓴다.
  eval/ladder.py가 평가를 돌리거나 결과를 다시 계산할 때 자동으로 부른다. 실패해도 평가는 멈추지 않는다.
게시판에는 골든셋 글이 "평가 데이터"로 표시된다. 모델이 이 답을 학습에 쓰지 않도록 평가 결과만 연결한다.
"""
import json
import logging
from pathlib import Path

from sqlalchemy import delete, func, select

from service.db.models import EvalResult, Inquiry, User
from service.db.session import get_session

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
GOLDEN_PATH = ROOT / "data" / "vscode" / "golden_g1.jsonl"
LABELS_PATH = ROOT / "data" / "vscode" / "labels_g1.jsonl"
SYSTEM_EMAIL = "golden@system.local"
TASKS = ("classify", "extract", "score")
VERSIONS = ("v0", "v0repeat", "v1")


def _system_user(s) -> User:
    u = s.scalar(select(User).where(User.email == SYSTEM_EMAIL))
    if u is None:
        u = User(email=SYSTEM_EMAIL, nickname="골든셋", password_hash="!", role="system")
        s.add(u)
        s.flush()
    return u


def _golden_rows() -> list[dict]:
    return [json.loads(line) for line in open(GOLDEN_PATH, encoding="utf-8")]


def _labels() -> dict:
    """이슈 번호 -> 현재 정답 버전의 정답(cls, bits, os, symptom)."""
    if not LABELS_PATH.exists():
        return {}
    from eval import data as D
    return {m["id"]: m for _, m in D.load_items()}


def seed_golden() -> int:
    """골든셋 질문을 게시판 글로 만든다. 새로 만든 글 수를 돌려준다."""
    created = 0
    labels = _labels()
    with get_session() as s:
        owner = _system_user(s)
        existing = {i.source_number: i for i in s.scalars(select(Inquiry).where(Inquiry.source == "golden")).all()}
        for g in _golden_rows():
            cls = labels[g["id"]]["cls"] if g["id"] in labels else g["cls"]
            if g["id"] in existing:
                existing[g["id"]].board_label = cls or None  # 정답을 고치면 게시판 라벨도 따라간다
                continue
            title = (g["summary"] or "").strip()[:200] or f"골든셋 #{g['id']}"
            s.add(Inquiry(title=title, body=g["summary"] + "\n" + g["body"], source="golden",
                          source_number=g["id"], source_url=g.get("url"), owner_id=owner.id,
                          visibility="public", status="done", board_label=cls or None,
                          answer=None, cited_issues=[], missing_questions=[]))
            created += 1
    return created


def _rows_for(version: str, task: str) -> list[dict]:
    from eval import ladder as L  # 순환 참조를 피하려고 지연 가져오기
    if version == "v0":
        return L.v0_rows(task)
    if version == "v0repeat":
        return L.load_rows(task, "v0repeat")
    return L.load_rows(task, version)


def sync_version(version: str) -> int:
    """버전의 문항별 결과를 eval_results에 다시 쓴다. 기록한 줄 수를 돌려준다. 실패하면 0."""
    if version not in VERSIONS:
        return 0
    try:
        from eval import data as D
        from eval import metrics as M
        items = D.load_items()
        metas = {m["id"]: m for _, m in items}
        seed_golden()
        written = 0
        with get_session() as s:
            ids = dict(s.execute(select(Inquiry.source_number, Inquiry.id).where(Inquiry.source == "golden")).all())
            for task in TASKS:
                rows = _rows_for(version, task)
                s.execute(delete(EvalResult).where(EvalResult.version == version, EvalResult.task == task))
                for idx, r in enumerate(rows):
                    gid = items[idx][1]["id"]
                    inq_id = ids.get(gid)
                    if inq_id is None:
                        continue
                    pred = r["pred"]
                    correct = bool(M.item_correct(task, r, metas[gid]))
                    s.add(EvalResult(inquiry_id=inq_id, version=version, task=task,
                                     pred={"value": pred}, correct=correct))
                    written += 1
        return written
    except Exception:  # noqa: BLE001  (게시판 반영이 실패해도 평가 결과 파일은 남아 있다)
        log.exception("게시판 평가 반영 실패: %s", version)
        return 0


def sync_all() -> dict:
    return {v: sync_version(v) for v in VERSIONS}


def gold_for(source_number: int) -> dict | None:
    """정답 정보(분류, 증상, OS, 점수 항목)는 팀과 평가 화면용이다. 게시판 목록에는 쓰지 않는다."""
    lab = _labels().get(source_number)
    return lab
