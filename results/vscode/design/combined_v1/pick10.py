"""통합 확인(분류·증상·점수) 10건을 한 번만 뽑는다. 사용법: python pick10.py <GitHub API 응답을 저장할 폴더>

네 유형이 나오도록 GitHub 라벨로 묶음을 만들고 묶음 안에서 무작위로 뽑는다. 라벨은 화면에 보이지 않는다.
따라서 이 10건의 일치율은 전체 글의 일치율이 아니다. 번역을 충실히 하려고 정리한 본문이 150~3500자인 글만 쓴다.
첨부는 지우지 않고 표시로 남긴다(근거 자료 항목을 판정해야 한다). 신고 도구가 자동으로 붙이는 접힌 영역도 표시만 남긴다.
"""
import json
import random
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data_build.collect_vscode import mask  # noqa: E402

FETCH = {"feature-request": [1, 3], "*question": [1, 2], "accessibility": [1, 3], "info-needed": [2]}
BOT = re.compile(r"on behalf of|Authored (with|by)|Written by GitHub Copilot|🤖|^\s*Testing #\d+", re.M)
AUTO = re.compile(r"System Info|Extensions|A/B Experiments|Process Info|Workspace Info", re.I)
SKIP = {"testplan-item", "plan-item", "iteration-plan", "debt", "engineering", "error-telemetry"}
SECURITY_WORDS = r"\b(vulnerab\w+|bypass\w*|leak(s|ed)? (token|secret|credential)\w*|without (asking|permission|confirmation|approval)|outside the (workspace|sandbox)|exposes? (a |the )?(token|secret|password|api key))"
BUCKETS = [("bug", 3), ("feature-request", 2), ("*question", 2), ("accessibility", 1), ("info-needed", 1), ("security_words", 1)]


def clean(raw: str) -> str:
    def details(m):
        block = m.group(0)
        title = re.search(r"<summary>(.*?)</summary>", block, re.S)
        name = re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else ""
        if AUTO.search(name) or AUTO.search(block[:200]):
            return f"[신고 도구가 자동으로 붙인 접힌 영역: {name or '정보'}]"
        return block
    t = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    t = re.sub(r"<details>.*?</details>", details, t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "[이미지 첨부]", t)
    t = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "[첨부 데이터]", t)
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", t.replace("\r", "")).strip()


def fetch(cache: Path) -> None:
    for label, pages in FETCH.items():
        for p in pages:
            path = cache / f"{label.replace('*', 'x')}_c{p}.json"
            if path.exists():
                continue
            q = urllib.parse.urlencode({"state": "all", "per_page": 100, "page": p, "sort": "created", "direction": "desc", "labels": label})
            res = subprocess.run(["curl", "-sS", "--fail", "--max-time", "60", "-H", "User-Agent: eval-dataset-research/1.0",
                                  "-H", "Accept: application/vnd.github+json",
                                  "https://api.github.com/repos/microsoft/vscode/issues?" + q], capture_output=True)
            if res.returncode:
                print("fetch failed", label, p, res.stderr.decode(errors="replace")[:120])
                continue
            path.write_bytes(res.stdout)


def main(cache_dir: str) -> None:
    out = HERE / "human_items.jsonl"
    if out.exists():
        print("이미 뽑았다:", out)
        return
    cache = Path(cache_dir)
    fetch(cache)
    excl_path = ROOT / "results/vscode/design/excluded_from_test.json"
    excl = json.loads(excl_path.read_text(encoding="utf-8"))
    used, cand = set(excl["ids"]), {}
    for f in sorted(cache.glob("*.json")):
        for i in json.loads(f.read_text(encoding="utf-8")):
            names = {l["name"] for l in i["labels"]}
            raw = mask(i.get("body"))
            if ("pull_request" in i or i["number"] in used or i["user"]["type"] == "Bot" or names & SKIP or BOT.search(raw)
                    or i.get("author_association") not in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER")):
                continue
            body = clean(raw)
            if 150 <= len(body) <= 3500 and re.search(r"[A-Za-z]{3}", body):
                cand[i["number"]] = {"id": i["number"], "url": i["html_url"], "title": mask(i["title"]), "body": body, "labels": sorted(names)}
    rng = random.Random(20261129)
    picked = []
    for name, n in BUCKETS:
        if name == "security_words":
            pool = sorted(k for k, v in cand.items() if re.search(SECURITY_WORDS, v["title"] + "\n" + v["body"], re.I))
        else:
            pool = sorted(k for k, v in cand.items() if name in v["labels"])
        chosen = rng.sample(pool, min(n, len(pool)))
        print(name, "candidates", len(pool), "picked", len(chosen))
        picked += [{**cand.pop(k), "bucket": name} for k in chosen]
    rng.shuffle(picked)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in picked), encoding="utf-8")
    excl["ids"] = sorted(used | {r["id"] for r in picked})
    excl_path.write_text(json.dumps(excl, ensure_ascii=False), encoding="utf-8")
    print("total", len(picked))


if __name__ == "__main__":
    main(sys.argv[1])
