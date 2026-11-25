"""microsoft/vscode 이슈를 라벨별로 수집한다(키 없는 GitHub API, 시간당 60회 한도에 맞춰 대기).

분류 클래스 5개와 정답 규칙(라벨 우선순위, 위가 우선):
  보안        = security
  성능·안정성 = perf 또는 freeze-slow-crash-leak
  접근성      = accessibility
  결함        = bug
  개선 요청   = feature-request
정답은 팀이 붙인 라벨에서 정해지는 외부 값이다. 우선순위가 높은 특수 라벨이 있으면 bug/feature-request보다 그 클래스를 따른다.
bug와 feature-request가 같이 붙은 이슈, *duplicate·invalid, PR, 본문이 너무 짧은 이슈는 쓰지 않는다.
원본 응답은 data/vscode/raw/에 캐시해서 같은 호출을 반복하지 않는다.
출력: data/vscode/pool.jsonl (클래스별 후보)
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "vscode")
RAW = os.path.join(DATA, "raw")
OUT = os.path.join(DATA, "pool.jsonl")
BASE = "https://api.github.com/repos/microsoft/vscode/issues"
PER_LABEL_PAGES = {"security": 1, "perf": 3, "freeze-slow-crash-leak": 3, "accessibility": 2, "bug": 3, "feature-request": 3}
PRIORITY = [("security", "보안"), ("perf", "성능·안정성"), ("freeze-slow-crash-leak", "성능·안정성"),
            ("accessibility", "접근성"), ("bug", "결함"), ("feature-request", "개선 요청")]
EXCLUDE = {"*duplicate", "invalid", "*question", "*out-of-scope", "*as-designed", "*dev-question"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
MENTION = re.compile(r"(?<![\w`])@[A-Za-z0-9][A-Za-z0-9-]{0,38}")


def fetch(label, page):
    path = os.path.join(RAW, f"{label.replace('*', 'x')}_p{page}.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    url = BASE + "?" + urllib.parse.urlencode({"state": "all", "per_page": 100, "page": page, "labels": label, "sort": "created", "direction": "desc"})
    while True:
        req = urllib.request.Request(url, headers={"User-Agent": "eval-dataset-research/1.0", "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
                left = int(r.headers.get("X-RateLimit-Remaining", "1"))
                reset = int(r.headers.get("X-RateLimit-Reset", "0"))
            json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
            if left <= 1:
                wait = max(reset - time.time(), 0) + 5
                print(f"호출 한도 소진, {int(wait)}초 대기", flush=True)
                time.sleep(wait)
            return data
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                reset = int(e.headers.get("X-RateLimit-Reset", "0"))
                wait = max(reset - time.time(), 60) + 5
                print(f"제한 응답 {e.code}, {int(wait)}초 대기", flush=True)
                time.sleep(wait)
                continue
            raise


def mask(t):
    return MENTION.sub("@user", EMAIL.sub("user@example.com", t or ""))


def label_class(names):
    s = set(names)
    if "bug" in s and "feature-request" in s:
        return None
    for lab, cls in PRIORITY:
        if lab in s:
            return cls
    return None


def main():
    seen, rows = set(), []
    for label, pages in PER_LABEL_PAGES.items():
        for p in range(1, pages + 1):
            data = fetch(label, p)
            print(label, p, len(data), flush=True)
            for i in data:
                if "pull_request" in i or i["number"] in seen:
                    continue
                names = [l["name"] for l in i["labels"]]
                if EXCLUDE & set(names):
                    continue
                cls = label_class(names)
                body = mask(i.get("body"))
                if cls is None or len(body.strip()) < 100:
                    continue
                seen.add(i["number"])
                rows.append({"id": i["number"], "url": i["html_url"], "cls": cls, "labels": names, "summary": i["title"],
                             "body": body, "state": i["state"], "created": i["created_at"]})
            if len(data) < 100:
                break
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print("저장", len(rows), dict(Counter(r["cls"] for r in rows)))


if __name__ == "__main__":
    main()
