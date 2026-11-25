"""분류 클래스 확장용 추가 수집: 크래시·멈춤 후보와 보안·개인정보 후보.

- 크래시: crash/topcrash 키워드 또는 제목에 crash/hang/freeze가 있는 결함 (2024-01-01 이후)
- 보안: sec-*, csectype-* 키워드가 있는 공개 결함 (2024-01-01 이후)
- 기존 평가셋(bugzilla_eval_all)과 후보 풀의 id는 제외한다. 작성자 이메일은 마스킹한다.

실행: python ablation/collect_crash_sec.py
출력: ablation/data_raw/bugzilla_crashsec_pool.jsonl (source: crash | security)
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
PRODUCTS = ["Firefox", "Thunderbird", "Firefox for Android", "Core", "Toolkit"]
FIELDS = "id,summary,op_sys,platform,keywords,component,product,resolution,creation_time"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
EXCLUDE_KW = ("intermittent", "test-", "meta", "dev-doc")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eval-dataset-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def search(extra, limit=200):
    out = []
    for product in PRODUCTS:
        params = [("product", product), ("type", "defect"), ("creation_time", "2024-01-01"),
                  ("limit", limit), ("include_fields", FIELDS)] + extra
        try:
            out += get(f"{BASE}?{urllib.parse.urlencode(params)}").get("bugs", [])
        except Exception as e:
            print("  검색 실패", product, extra, e, flush=True)
    return out


def first_comment(bug_id):
    data = get(f"{BASE}/{bug_id}/comment")
    comments = data.get("bugs", {}).get(str(bug_id), {}).get("comments", [])
    return comments[0].get("text", "") if comments else ""


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"  # all | crash | security
    known = {json.loads(l)["id"] for l in open(os.path.join(D, "bugzilla_eval_all.jsonl"), encoding="utf-8")}
    for name in ("bugzilla_pool.jsonl", "bugzilla_extra_pool.jsonl", "bugzilla_extra_invalid.jsonl"):
        known |= {json.loads(l)["id"] for l in open(os.path.join(D, name), encoding="utf-8")}
    cands = {}
    for kw in (["crash", "topcrash"] if mode != "security" else []):
        for b in search([("keywords", kw)]):
            cands.setdefault(b["id"], ("crash", b))
    for word in (["crash", "hang", "freeze", "unresponsive", "stops responding"] if mode != "security" else []):
        for b in search([("short_desc", word), ("short_desc_type", "allwordssubstr")], limit=120):
            cands.setdefault(b["id"], ("crash", b))
    for kw in ([] if mode == "crash" else ["sec-low", "sec-moderate", "sec-high", "sec-critical", "sec-other", "sec-want", "csectype-spoof",
               "csectype-priv-escalation", "csectype-dos", "csectype-bypass", "csectype-sandbox-escape",
               "csectype-oob", "csectype-uaf", "csectype-other"]):
        for b in search([("keywords", kw)], limit=100):
            cands.setdefault(b["id"], ("security", b))
    for word in ([] if mode == "crash" else ["privacy", "security", "vulnerab", "XSS", "spoof", "leak"]):
        for b in search([("short_desc", word), ("short_desc_type", "allwordssubstr")], limit=80):
            cands.setdefault(b["id"], ("security_text", b))

    cands = {i: v for i, v in cands.items() if i not in known
             and not any(k.startswith(EXCLUDE_KW) for k in (v[1].get("keywords") or []))}
    from collections import Counter
    print("후보", len(cands), Counter(s for s, _ in cands.values()), flush=True)

    out_path = os.path.join(D, "bugzilla_crashsec_pool.jsonl" if mode == "all" else f"bugzilla_{mode}_pool.jsonl")
    n_keep = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for n, (i, (source, b)) in enumerate(cands.items(), 1):
            try:
                body = EMAIL.sub("[이메일]", first_comment(i)).strip()
            except Exception as e:
                print(f"  id {i} 실패: {e}", flush=True)
                continue
            if not (250 <= len(body) <= 1500):
                continue
            row = {"id": i, "url": f"https://bugzilla.mozilla.org/show_bug.cgi?id={i}", "source": source,
                   "product": b.get("product"), "component": b.get("component"), "op_sys": b.get("op_sys"),
                   "platform": b.get("platform"), "keywords": b.get("keywords", []),
                   "creation_time": b.get("creation_time"), "resolution": b.get("resolution"),
                   "summary": EMAIL.sub("[이메일]", b.get("summary", "")).strip(), "body": body}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_keep += 1
            if n % 50 == 0:
                print(f"  진행 {n}/{len(cands)}, 저장 {n_keep}", flush=True)
            time.sleep(0.1)
    print(f"저장 완료: {n_keep}건 -> {out_path}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
