"""평가셋 보강용 추가 수집: 성능 저하 후보와 판정 불가(빈값) 후보.

- 성능: perf 키워드 또는 느림·지연·멈춤 관련 제목의 FIXED 결함 (2024-01-01 이후)
- 빈값: 정보 부족으로 종료된(INCOMPLETE) 결함 (2024-01-01 이후)
- 기존 평가 250건과 후보 풀에 이미 있는 id는 제외한다. 작성자 이메일은 마스킹한다.

실행: python ablation/collect_extra.py
출력: ablation/data_raw/bugzilla_extra_pool.jsonl (source: perf | incomplete)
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
PRODUCTS = ["Firefox", "Thunderbird", "Firefox for Android"]
FIELDS = "id,summary,op_sys,platform,keywords,component,product,resolution,creation_time"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
EXCLUDE_KW = ("intermittent", "test-", "meta", "dev-doc")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eval-dataset-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def search(extra, limit=300):
    out = []
    for product in PRODUCTS:
        params = [("product", product), ("type", "defect"), ("creation_time", "2024-01-01"),
                  ("limit", limit), ("include_fields", FIELDS)] + extra
        out += get(f"{BASE}?{urllib.parse.urlencode(params)}").get("bugs", [])
    return out


def first_comment(bug_id):
    data = get(f"{BASE}/{bug_id}/comment")
    comments = data.get("bugs", {}).get(str(bug_id), {}).get("comments", [])
    return comments[0].get("text", "") if comments else ""


def main():
    known = set()
    for name in ("bugzilla_pool.jsonl",):
        known |= {json.loads(l)["id"] for l in open(os.path.join(D, name), encoding="utf-8")}
    cands = {}

    # 성능: perf 키워드
    for b in search([("resolution", "FIXED"), ("keywords", "perf")]):
        cands[b["id"]] = ("perf", b)
    # 성능: 제목에 느림·지연 관련 단어
    for word in ["slow", "lag", "delay", "freez", "hang", "performance", "memory", "cpu", "unresponsive"]:
        for b in search([("resolution", "FIXED"), ("short_desc", word), ("short_desc_type", "allwordssubstr")], limit=120):
            cands.setdefault(b["id"], ("perf", b))
    # 빈값: 정보 부족으로 종료
    for b in search([("resolution", "INCOMPLETE")], limit=200):
        cands.setdefault(b["id"], ("incomplete", b))

    cands = {i: v for i, v in cands.items() if i not in known
             and not any(k.startswith(EXCLUDE_KW) for k in (v[1].get("keywords") or []))}
    print(f"후보 {len(cands)}건 (성능 {sum(1 for s, _ in cands.values() if s == 'perf')}, "
          f"빈값 {sum(1 for s, _ in cands.values() if s == 'incomplete')})", flush=True)

    out_path = os.path.join(D, "bugzilla_extra_pool.jsonl")
    n_keep = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for n, (i, (source, b)) in enumerate(cands.items(), 1):
            try:
                body = EMAIL.sub("[이메일]", first_comment(i)).strip()
            except Exception as e:
                print(f"  id {i} 실패: {e}", flush=True)
                continue
            lo = 300 if source == "perf" else 80
            if not (lo <= len(body) <= 1200):
                continue
            row = {"id": i, "url": f"https://bugzilla.mozilla.org/show_bug.cgi?id={i}", "source": source,
                   "product": b.get("product"), "component": b.get("component"), "op_sys": b.get("op_sys"),
                   "platform": b.get("platform"), "keywords": b.get("keywords", []),
                   "creation_time": b.get("creation_time"), "resolution": b.get("resolution"),
                   "summary": EMAIL.sub("[이메일]", b.get("summary", "")).strip(), "body": body}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_keep += 1
            if n % 40 == 0:
                print(f"  진행 {n}/{len(cands)}, 저장 {n_keep}", flush=True)
            time.sleep(0.12)
    print(f"저장 완료: {n_keep}건 -> {out_path}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
