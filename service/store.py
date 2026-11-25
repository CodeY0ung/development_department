"""알려진 이슈와 문의 이력을 담는 SQLite 저장소 (표준 라이브러리만 사용).

알려진 이슈 = data/vscode/pool.jsonl 중 닫힌(closed) 이슈에서 골든셋(평가용 200건)을 뺀 것.
  골든셋은 평가 입력이므로 검색 대상에서 빼서 "정답을 검색으로 찾아내는" 누수를 막는다.
검색은 코드가 맡는다(LLM 없음): 이슈 제목·본문의 단어를 IDF로 가중해 겹침 점수를 낸다.
DB 파일: data/service.db (git에 올리지 않고 첫 실행 때 만든다)
"""
import json
import math
import re
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "service.db"
POOL_PATH = ROOT / "data" / "vscode" / "pool.jsonl"
GOLDEN_PATH = ROOT / "data" / "vscode" / "golden_g1.jsonl"

BODY_CHARS = 1500
STOP = {"the", "and", "for", "with", "when", "not", "after", "from", "that", "this", "are", "was", "has", "can", "but",
        "you", "have", "which", "does", "doesn", "issue", "vscode", "code", "visual", "studio", "version", "steps",
        "reproduce", "expected", "actual", "behavior", "bug", "please", "using", "use", "when", "then", "also", "what"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS known_issues (
    number INTEGER PRIMARY KEY, url TEXT, title TEXT, body TEXT, labels TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, text TEXT, result TEXT
);
"""

_index = None  # (issues, docs, df) 검색 색인 캐시


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> int:
    """테이블을 만들고, 알려진 이슈가 비어 있으면 풀에서 채운다. 저장된 이슈 수를 돌려준다."""
    with _conn() as c:
        c.executescript(SCHEMA)
        n = c.execute("SELECT COUNT(*) FROM known_issues").fetchone()[0]
        if n == 0 and POOL_PATH.exists():
            golden = {json.loads(l)["id"] for l in open(GOLDEN_PATH, encoding="utf-8")} if GOLDEN_PATH.exists() else set()
            rows = []
            for line in open(POOL_PATH, encoding="utf-8"):
                r = json.loads(line)
                if r.get("state") == "closed" and r["id"] not in golden:
                    rows.append((r["id"], r["url"], r["summary"], r["body"][:BODY_CHARS],
                                 json.dumps(r.get("labels", []), ensure_ascii=False), r.get("created", "")))
            c.executemany("INSERT OR IGNORE INTO known_issues VALUES (?,?,?,?,?,?)", rows)
            n = len(rows)
    return n


def list_issues(limit: int = 200) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM known_issues ORDER BY number DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_issue(number: int) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM known_issues WHERE number=?", (number,)).fetchone()
    return dict(r) if r else None


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9_.:-]{2,}", text.lower()) if w not in STOP}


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


def search_known_issues(query: str, k: int = 3, min_score: float = 8.0) -> list[dict]:
    """검색어와 가장 비슷한 알려진 이슈 k개를 점수 순으로. 점수가 min_score 미만이면 제외한다."""
    issues, docs, df = _index or _build_index()
    n = max(len(docs), 1)
    q = _tokens(query)
    scored = []
    for i, d in zip(issues, docs):
        score = sum(math.log(1 + n / df[t]) for t in q & d)
        if score >= min_score:
            scored.append({**i, "score": round(score, 2)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:k]


def save_inquiry(text: str, result: dict) -> int:
    with _conn() as c:
        cur = c.execute("INSERT INTO inquiries (created_at, text, result) VALUES (?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), text, json.dumps(result, ensure_ascii=False)))
        return cur.lastrowid


def list_history(limit: int = 50) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM inquiries ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
