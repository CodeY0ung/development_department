"""Bugzilla 공개 REST API에서 실제 버그 리포트를 수집한다 (평가셋 원천 풀).

- 대상: Firefox, Thunderbird, Firefox for Android 의 2024-01-01 이후 해결된 결함(FIXED)
- 제외: 테스트 자동화 키워드(intermittent*, test-*), 중복·무효·재현불가 해결, 본문이 너무 짧거나 긴 것
- 저장: 본문 텍스트와 공개 메타데이터만. 작성자 이름·이메일은 저장하지 않고 이메일 패턴은 마스킹한다.
- 용도: 내부 평가용. 원문을 외부에 재배포하지 않는다.

실행: python ablation/collect_bugzilla.py
출력: ablation/data_raw/bugzilla_pool.jsonl
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "data_raw")
OUT = os.path.join(OUT_DIR, "bugzilla_pool.jsonl")
BASE = "https://bugzilla.mozilla.org/rest/bug"
PRODUCTS = ["Firefox", "Thunderbird", "Firefox for Android"]
EXCLUDE_KW_PREFIX = ("intermittent", "test-", "meta", "dev-doc")
BAD_RESOLUTIONS = {"DUPLICATE", "INVALID", "WORKSFORME", "INCOMPLETE"}
MIN_LEN, MAX_LEN = 200, 1500
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
FIELDS = "id,summary,op_sys,platform,keywords,component,product,resolution,creation_time,last_change_time"


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "eval-dataset-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def search(product: str, limit: int = 500, offset: int = 0) -> list:
    q = urllib.parse.urlencode({
        "product": product, "type": "defect", "resolution": "FIXED",
        "creation_time": "2024-01-01", "limit": limit, "offset": offset, "include_fields": FIELDS,
    })
    return _get(f"{BASE}?{q}").get("bugs", [])


def first_comment(bug_id: int) -> str:
    data = _get(f"{BASE}/{bug_id}/comment")
    comments = data.get("bugs", {}).get(str(bug_id), {}).get("comments", [])
    return comments[0].get("text", "") if comments else ""


def keep(b: dict) -> bool:
    if b.get("resolution") in BAD_RESOLUTIONS:
        return False
    kws = b.get("keywords", []) or []
    if any(k.startswith(EXCLUDE_KW_PREFIX) for k in kws):
        return False
    return True


def clean_text(text: str) -> str:
    text = EMAIL.sub("[이메일]", text)
    return text.strip()


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    candidates = []
    for product in PRODUCTS:
        bugs = search(product, limit=500)
        kept = [b for b in bugs if keep(b)]
        print(f"[{product}] 검색 {len(bugs)}건 -> 키워드/해결 필터 후 {len(kept)}건", flush=True)
        candidates.extend(kept)

    written = 0
    with open(OUT, "w", encoding="utf-8") as f:
        for n, b in enumerate(candidates, 1):
            try:
                body = clean_text(first_comment(b["id"]))
            except Exception as e:  # 한 건 실패가 전체를 막지 않도록
                print(f"  id {b['id']} 실패: {e}", flush=True)
                continue
            if not (MIN_LEN <= len(body) <= MAX_LEN):
                continue
            row = {
                "id": b["id"], "url": f"https://bugzilla.mozilla.org/show_bug.cgi?id={b['id']}",
                "product": b.get("product"), "component": b.get("component"),
                "op_sys": b.get("op_sys"), "platform": b.get("platform"),
                "keywords": b.get("keywords", []), "creation_time": b.get("creation_time"),
                "summary": clean_text(b.get("summary", "")), "body": body,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            written += 1
            if n % 50 == 0:
                print(f"  진행 {n}/{len(candidates)}, 저장 {written}", flush=True)
            time.sleep(0.15)
    print(f"저장 완료: {written}건 -> {OUT}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
