"""알려진 이슈 더미 DB 만들기.

공개 데스크톱·모바일 앱(Firefox, Thunderbird, Firefox for Android)의 실제 Bugzilla 결함 리포트(수정 완료)를 가져와
알려진 이슈 목록으로 쓴다. 평가에 쓴 리포트와 겹치지 않는 건만 고른다.
- 실제 값: Bugzilla 번호, 링크, 제품, 구성요소, 영어 제목, 생성일, 키워드, 해결 상태(FIXED)
- Haiku가 만든 값: 한국어 제목, 한 문장 요약, 검색용 한국어 키워드 (번역·요약이며 사실을 추가하지 않는다)
- 해결 방법(해결 버전, 우회 방법)은 원본에 없어서 넣지 않는다.

실행: python build_known_issues.py   → data/known_issues.json
"""
import json
import random
import re
from pathlib import Path

from concurrent.futures import ThreadPoolExecutor

from llm_config import MODEL, get_client

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "ablation" / "data_raw"
N = 90
SEED = 20261127

TOOL = {
    "name": "submit_issue_ko",
    "description": "알려진 이슈의 한국어 제목, 요약, 검색 키워드를 제출한다.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title_ko": {"type": "string", "description": "영어 제목을 자연스러운 한국어 한 줄로 번역"},
            "summary_ko": {"type": "string", "description": "무엇이 어떻게 문제인지 한국어 한 문장 요약. 본문에 없는 내용은 쓰지 않는다"},
            "keywords_ko": {"type": "array", "items": {"type": "string"}, "description": "사용자가 문의에 쓸 법한 한국어 증상·기능 키워드 4~6개"},
        },
        "required": ["title_ko", "summary_ko", "keywords_ko"],
    },
}
SYSTEM = "너는 버그 리포트를 한국어로 요약하는 도우미다. 제목과 본문에 있는 내용만 번역·요약하고, 원인이나 해결 방법을 지어내지 않는다."


def jl(name):
    return [json.loads(l) for l in open(RAW / name, encoding="utf-8")]


def pick():
    used = {r["id"] for r in jl("bugzilla_eval_all.jsonl")}
    used |= {r["id"] for r in jl("bugzilla_intent.jsonl")}
    pool = [r for r in jl("bugzilla_pool.jsonl") if r["id"] not in used and 300 <= len(r["body"]) <= 1200
            and not any(k.startswith(("intermittent", "meta")) for k in r.get("keywords", []))]
    random.Random(SEED).shuffle(pool)
    return pool[:N]


def clean(body):
    body = re.sub(r"(?im)^\s*(User Agent:.*|Created attachment \d+.*)$", "", body)
    return re.sub(r"\s+", " ", body).strip()


def translate(client, r):
    msg = f"제목: {r['summary']}\n본문: {clean(r['body'])[:900]}"
    resp = client.messages.create(model=MODEL, max_tokens=700, system=SYSTEM, tools=[TOOL],
                                  tool_choice={"type": "tool", "name": TOOL["name"]},
                                  messages=[{"role": "user", "content": msg}])
    return next(b for b in resp.content if b.type == "tool_use").input


def main():
    client = get_client()
    rows = pick()

    def one(r):
        for _ in range(3):
            try:
                return translate(client, r)
            except Exception:
                continue
        return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        outs = list(ex.map(one, rows))
    issues = []
    for r, o in zip(rows, outs):
        if not o:
            continue
        issues.append({
            "id": r["id"], "url": r["url"], "product": r["product"], "component": r["component"],
            "title": r["summary"], "title_ko": o["title_ko"], "summary_ko": o["summary_ko"],
            "keywords_ko": o["keywords_ko"], "status": "FIXED", "created": (r.get("creation_time") or "")[:10],
            "bugzilla_keywords": r.get("keywords", []),
        })
    out = {"_note": "데모용 알려진 이슈 목록. 실제 Bugzilla 결함 리포트(수정 완료)에서 가져왔고, 한국어 제목·요약·키워드는 Haiku가 번역·요약했다.",
           "issues": issues}
    (ROOT / "data" / "known_issues.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(issues), "건 저장")


if __name__ == "__main__":
    main()
