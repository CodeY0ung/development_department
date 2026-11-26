"""저장소 접근의 한곳. 알려진 이슈와 문의를 PostgreSQL에서 읽고 쓴다.

알려진 이슈 = data/vscode/pool.jsonl 중 닫힌 이슈에서 골든셋(평가 200건)을 뺀 것.
  골든셋은 검색 대상에서 빼서 "정답을 검색으로 찾아내는" 누수를 막는다.
검색은 코드가 맡는다(LLM 없음): 제목(가중)과 본문 단어를 IDF로 가중한 겹침 점수.
추후 RAG를 붙이면 search_known_issues 안만 바꾼다.
"""
import json
import math
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from service.db.models import Inquiry, KnownIssue
from service.db.session import get_session

ROOT = Path(__file__).resolve().parent.parent
POOL_PATH = ROOT / "data" / "vscode" / "pool.jsonl"
GOLDEN_PATH = ROOT / "data" / "vscode" / "golden_g1.jsonl"
BODY_CHARS = 1500
STOP = {"the", "and", "for", "with", "when", "not", "after", "from", "that", "this", "are", "was", "has", "can", "but",
        "you", "have", "which", "does", "doesn", "issue", "vscode", "code", "visual", "studio", "version", "steps",
        "reproduce", "expected", "actual", "behavior", "bug", "please", "using", "use", "when", "then", "also", "what"}

_index = None  # (issues, docs, df) 검색 색인 캐시. init_db 때 비운다.


def _golden_ids() -> set[int]:
    if not GOLDEN_PATH.exists():
        return set()
    return {json.loads(line)["id"] for line in open(GOLDEN_PATH, encoding="utf-8")}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9_.:-]{2,}", text.lower()) if w not in STOP}


def _issue_dict(row: KnownIssue) -> dict:
    return {"number": row.number, "url": row.url, "title": row.title, "body": row.body,
            "labels": row.labels or [], "created": row.created}


def init_db() -> int:
    """알려진 이슈가 비어 있으면 풀에서 채운다. 저장된 이슈 수를 돌려준다. 테이블은 마이그레이션으로 먼저 만든다."""
    global _index
    with get_session() as s:
        n = s.scalar(select(func.count()).select_from(KnownIssue))
        if n == 0 and POOL_PATH.exists():
            golden = _golden_ids()
            rows = []
            for line in open(POOL_PATH, encoding="utf-8"):
                r = json.loads(line)
                if r.get("state") == "closed" and r["id"] not in golden:
                    rows.append({"number": r["id"], "url": r["url"], "title": r["summary"],
                                 "body": r["body"][:BODY_CHARS], "labels": r.get("labels", []),
                                 "state": "closed", "created": r.get("created", "")})
            if rows:
                s.execute(pg_insert(KnownIssue).values(rows).on_conflict_do_nothing(index_elements=["number"]))
            n = len(rows)
    _index = None
    return n


def list_issues(limit: int = 200) -> list[dict]:
    with get_session() as s:
        rows = s.scalars(select(KnownIssue).order_by(KnownIssue.number.desc()).limit(limit)).all()
        return [_issue_dict(r) for r in rows]


def get_issue(number: int) -> dict | None:
    with get_session() as s:
        row = s.get(KnownIssue, int(number))
        return _issue_dict(row) if row else None


def _build_index():
    global _index
    issues = list_issues(100000)
    docs = [_tokens(i["title"] + " " + i["title"] + " " + i["body"]) for i in issues]  # 제목에 가중
    df: dict[str, int] = {}
    for d in docs:
        for t in d:
            df[t] = df.get(t, 0) + 1
    _index = (issues, docs, df)
    return _index


def search_known_issues(query: str, k: int = 3, min_score: float = 8.0, exclude: int | None = None) -> list[dict]:
    """검색어와 가장 비슷한 알려진 이슈 k개를 점수 순으로. exclude 번호(자기 자신)는 뺀다."""
    issues, docs, df = _index or _build_index()
    n = max(len(docs), 1)
    q = _tokens(query)
    scored = []
    for issue, d in zip(issues, docs):
        if exclude is not None and issue["number"] == exclude:
            continue
        score = sum(math.log(1 + n / df[t]) for t in q & d)
        if score >= min_score:
            scored.append({**issue, "score": round(score, 2)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:k]


def save_inquiry(text: str, result: dict) -> int:
    """기존 /api/triage 호출을 문의 기록으로 남긴다(새 처리 흐름의 저장과는 별개)."""
    with get_session() as s:
        inq = Inquiry(title=text.strip().splitlines()[0][:200] if text.strip() else "", body=text,
                      source="manual", status="done", answer=result.get("answer"),
                      cited_issues=[], missing_questions=[])
        s.add(inq)
        s.flush()
        return inq.id


def list_history(limit: int = 50) -> list[dict]:
    with get_session() as s:
        rows = s.scalars(select(Inquiry).order_by(Inquiry.id.desc()).limit(limit)).all()
        return [{"id": r.id, "public_id": str(r.public_id), "title": r.title, "status": r.status,
                 "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]
