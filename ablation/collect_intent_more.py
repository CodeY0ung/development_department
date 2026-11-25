"""문의 의도 분류용 수집: Bugzilla `type`(defect / enhancement / task)을 정답으로 쓴다.

- enhancement(개선 요청), task(작업)를 새로 수집한다. defect(결함)는 기존 평가셋 290건에서 쓴다.
- 2024-01-01 이후 생성, Firefox / Thunderbird / Firefox for Android / Toolkit / Core.
- 테스트 불안정 보고(intermittent), 상위 추적 이슈(meta), 문서 키워드 건은 제외한다. 작성자 이메일은 마스킹한다.
- 본문이 너무 짧거나(150자 미만) 긴(1500자 초과) 건은 제외한다.

실행: python ablation/collect_intent.py
출력: ablation/data_raw/bugzilla_intent_pool2.jsonl (첫 수집 이후 추가분, 새 시험 데이터용) (type 포함)
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data_raw")
BASE = "https://bugzilla.mozilla.org/rest/bug"
PRODUCTS = ["Firefox", "Thunderbird", "Firefox for Android", "Toolkit", "Core"]
FIELDS = "id,summary,type,op_sys,platform,keywords,component,product,resolution,creation_time"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
EXCLUDE_KW = ("intermittent", "test-", "meta", "dev-doc")
PER_PRODUCT = 90
OFFSET = 90  # 첫 수집(앞 90건) 다음부터 이어서


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eval-dataset-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def first_comment(bug_id):
    data = get(f"{BASE}/{bug_id}/comment")
    comments = data.get("bugs", {}).get(str(bug_id), {}).get("comments", [])
    return comments[0].get("text", "") if comments else ""


def main():
    known = set()
    for name in ("bugzilla_eval_all.jsonl", "bugzilla_pool.jsonl", "bugzilla_extra_pool.jsonl",
                 "bugzilla_extra_invalid.jsonl", "bugzilla_crashsec_pool.jsonl", "bugzilla_security_pool.jsonl", "bugzilla_intent_pool.jsonl"):
        p = os.path.join(D, name)
        if os.path.exists(p):
            known |= {json.loads(l)["id"] for l in open(p, encoding="utf-8")}
    out_path = os.path.join(D, "bugzilla_intent_pool2.jsonl")
    n_keep = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for typ in ("enhancement", "task"):
            for product in PRODUCTS:
                params = [("product", product), ("type", typ), ("creation_time", "2024-01-01"),
                          ("limit", PER_PRODUCT), ("offset", OFFSET), ("include_fields", FIELDS), ("order", "bug_id DESC")]
                try:
                    bugs = get(f"{BASE}?{urllib.parse.urlencode(params)}").get("bugs", [])
                except Exception as e:
                    print("검색 실패", typ, product, e, flush=True)
                    continue
                kept = 0
                for b in bugs:
                    if b["id"] in known or any(k.startswith(EXCLUDE_KW) for k in (b.get("keywords") or [])):
                        continue
                    try:
                        body = EMAIL.sub("[이메일]", first_comment(b["id"])).strip()
                    except Exception as e:
                        print("  본문 실패", b["id"], e, flush=True)
                        continue
                    if not (150 <= len(body) <= 1500):
                        continue
                    row = {"id": b["id"], "url": f"https://bugzilla.mozilla.org/show_bug.cgi?id={b['id']}",
                           "type": b["type"], "product": b.get("product"), "component": b.get("component"),
                           "op_sys": b.get("op_sys"), "platform": b.get("platform"), "keywords": b.get("keywords", []),
                           "creation_time": b.get("creation_time"), "resolution": b.get("resolution"),
                           "summary": EMAIL.sub("[이메일]", b.get("summary", "")).strip(), "body": body}
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                    n_keep += 1
                    kept += 1
                    time.sleep(0.1)
                print(f"{typ} {product}: 후보 {len(bugs)}건 -> 저장 {kept}건 (누계 {n_keep})", flush=True)
    print(f"저장 완료: {n_keep}건 -> {out_path}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
