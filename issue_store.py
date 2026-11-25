"""알려진 이슈와 문의 이력을 담는 저장소 (SQLite, 표준 라이브러리만 사용).

- 알려진 이슈: data/known_issues.json(데모용 더미 데이터)을 처음 실행할 때 DB에 넣는다.
  데이터는 공개 데스크톱·모바일 앱(Firefox, Thunderbird, Firefox for Android)의 실제 Bugzilla 결함 리포트다.
- 문의 이력: 받은 문의와 생성한 답변을 저장한다.
- 검색: 코드가 맡는다(LLM을 쓰지 않는다). 문의와 이슈 텍스트의 겹치는 단어·글자쌍을 IDF로 가중해 점수를 낸다.

DB 파일: data/service.db (git에는 올리지 않는다)
"""
import json
import math
import re
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "service.db"
SEED_PATH = ROOT / "data" / "known_issues.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS known_issues (
    id INTEGER PRIMARY KEY, url TEXT, product TEXT, component TEXT, title TEXT, title_ko TEXT,
    summary_ko TEXT, keywords_ko TEXT, status TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, text TEXT, answer TEXT, matched_ids TEXT
);
"""

STOP = {"the", "and", "for", "with", "when", "not", "after", "from", "that", "this", "are", "was", "has", "can",
        "firefox", "thunderbird", "android", "앱", "문제", "때", "안", "해요", "있어요", "합니다"}


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> int:
    """테이블을 만들고, 알려진 이슈가 비어 있으면 더미 데이터를 넣는다. 저장된 이슈 수를 돌려준다."""
    with _conn() as c:
        c.executescript(SCHEMA)
        n = c.execute("SELECT COUNT(*) FROM known_issues").fetchone()[0]
        if n == 0 and SEED_PATH.exists():
            issues = json.loads(SEED_PATH.read_text(encoding="utf-8"))["issues"]
            c.executemany(
                "INSERT INTO known_issues VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(i["id"], i["url"], i["product"], i["component"], i["title"], i["title_ko"], i["summary_ko"],
                  json.dumps(i["keywords_ko"], ensure_ascii=False), i["status"], i["created"]) for i in issues])
            n = len(issues)
    return n


def list_issues(limit: int = 200) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM known_issues ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ 검색 (LLM 없이 코드로)

def _tokens(text: str) -> set[str]:
    text = text.lower()
    toks = {w for w in re.findall(r"[a-z][a-z0-9_.:-]{2,}", text) if w not in STOP}
    for run in re.findall(r"[가-힣]{2,}", text):  # 한글은 글자쌍으로 쪼개 조사 변화에 강하게 한다
        toks |= {run[i:i + 2] for i in range(len(run) - 1)}
    return {t for t in toks if t not in STOP}


# 임계값 22: 관련 있는 문의의 최고 점수는 26 이상, 관련 없는 문의는 18 이하로 나뉘는 지점 (샘플 12건으로 확인)
def search_known_issues(text: str, k: int = 3, min_score: float = 22.0) -> list[dict]:
    """문의와 가장 비슷한 알려진 이슈 k개를 점수 순으로 돌려준다. 점수가 min_score 미만이면 제외한다."""
    issues = list_issues(10000)
    docs = []
    for i in issues:
        blob = " ".join([i["title"], i["title_ko"] or "", i["summary_ko"] or "", i["keywords_ko"] or "", i["component"] or ""])
        docs.append(_tokens(blob))
    df: dict[str, int] = {}
    for d in docs:
        for t in d:
            df[t] = df.get(t, 0) + 1
    n = max(len(docs), 1)
    q = _tokens(text)
    scored = []
    for i, d in zip(issues, docs):
        score = sum(math.log(1 + n / df[t]) for t in q & d)
        if score >= min_score:
            scored.append({**i, "score": round(score, 2)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:k]


# ------------------------------------------------------------------ 문의 이력

def save_inquiry(text: str, answer: str, matched_ids: list[int]) -> int:
    with _conn() as c:
        cur = c.execute("INSERT INTO inquiries (created_at, text, answer, matched_ids) VALUES (?,?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), text, answer, json.dumps(matched_ids)))
        return cur.lastrowid


def list_history(limit: int = 50) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM inquiries ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
