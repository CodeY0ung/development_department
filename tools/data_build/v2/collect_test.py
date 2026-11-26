"""평가셋(골든셋) 후보를 모은다. 가져오기와 거르기만 코드가 하고 라벨은 붙이지 않는다.

사용법: python tools/data_build/v2/collect_test.py [추가로 읽을 API 응답 폴더 ...]
출력: data/vscode/v2/test_candidates.jsonl (이미 있으면 덮어쓰지 않는다)
- GitHub 목록 API와 검색 API를 키 없이 curl로 부른다(이 PC의 파이썬은 GitHub 인증서 검증에 실패한다). 응답은 data/vscode/raw/v2/에 저장한다.
- 제외: 설계·퀴즈에 쓴 이슈, 예전 골든셋과 수집 풀, 팀원·봇이 쓴 글, AI가 팀 대신 쓴 글, 본문이 6000자를 넘는 글(검수할 수 있는 길이).
- 첨부는 표시로 남기고 신고 도구가 자동으로 붙인 접힌 영역도 표시만 남긴다. 이메일과 멘션은 가린다.
- 묶음(hint)은 라벨과 원문 단어로 만든 후보 분류일 뿐 정답이 아니다. 라벨러에게 주지 않는다.
"""
import json
import random
import re
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.data_build.collect_vscode import mask  # noqa: E402

OUT = ROOT / "data" / "vscode" / "v2" / "test_candidates.jsonl"
CACHE = ROOT / "data" / "vscode" / "raw" / "v2"
SEED = 20261127
EXTERNAL = ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER")
BOT = re.compile(r"on behalf of|Authored (with|by) (GitHub )?Copilot|Written by GitHub Copilot|🤖|^\s*Testing #\d+", re.M)
AUTO = re.compile(r"System Info|Extensions|A/B Experiments|Process Info|Workspace Info", re.I)
SKIP = {"testplan-item", "plan-item", "iteration-plan", "debt", "engineering", "error-telemetry", "invalid"}
LISTS = {"bug": [9, 10], "feature-request": [2, 4], "*question": [3], "freeze-slow-crash-leak": [2, 4], "perf": [1, 3]}
SEARCH = ["crash in:title", "crashes in:title", "freeze in:title", "hangs in:title", "stuck loading in:title", "slow in:title",
          "high CPU in:title", "memory in:title", "lost my in:body", "deleted my files in:body", "disappeared in:title",
          "overwritten in:body", "without approval in:body", "bypass in:title", "token exposed in:body", "not showing in:title",
          "blank in:title", "failed to in:title"]
# (묶음, 후보 수, 조건 종류, 값). 드문 묶음부터 채운다.
BUCKETS = [
    ("loss", 30, "words", r"\b(lost|lose|losing|deleted|deletes|wiped|overwr\w+|gone|reverted|disappear\w*)\b"),
    ("security", 26, "words", r"\b(security|vulnerab\w+|bypass\w*|without (asking|permission|confirmation|approval)|leak(s|ed)? (token|secret|credential|api key)\w*|token\w* (exposed|visible)|outside (of )?the (workspace|sandbox))"),
    ("crash", 28, "words", r"\b(crash\w*|terminated unexpectedly|segfault|closes by itself|shuts down)\b"),
    ("freeze", 28, "words", r"\b(freez\w+|frozen|hangs?|hanging|stuck|unresponsive|not responding|spinner|loading forever)\b"),
    ("slow", 28, "words", r"\b(slow\w*|lag\w*|high cpu|memory (usage|leak|consum\w+)|takes? (forever|too long|\d+ ?(s|sec|seconds|minutes)))\b"),
    ("a11y", 30, "label", "accessibility"),
    ("feature", 55, "label", "feature-request"),
    ("question", 38, "label", "*question"),
    ("vague", 28, "short", 350),
    ("display", 28, "words", r"\b(not (shown|showing|visible|displayed)|missing|blank|empty|overlap\w*|flicker\w*|invisible|cut off|misaligned)\b"),
    ("fail", 24, "words", r"\b(fails?|failed|failure|cannot|can't|unable|error|not working|doesn't work)\b"),
    ("behavior", 24, "words", r"\b(instead|incorrect\w*|wrong\w*|ignor\w+|unexpected\w*)\b"),
    ("any", 20, "any", None),
]


def curl_json(url, name):
    path = CACHE / f"{name}.json"
    if not path.exists():
        res = subprocess.run(["curl", "-sS", "--fail", "--max-time", "60", "-H", "User-Agent: eval-dataset-research/1.0",
                              "-H", "Accept: application/vnd.github+json", url], capture_output=True)
        if res.returncode:
            print("fetch failed", name, res.stderr.decode(errors="replace").strip()[:120], flush=True)
            return []
        path.write_bytes(res.stdout)
        time.sleep(7 if "/search/" in url else 1)
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("items", []) if isinstance(data, dict) else data


def clean(raw):
    def details(m):
        block = m.group(0)
        title = re.search(r"<summary>(.*?)</summary>", block, re.S)
        name = re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else ""
        if AUTO.search(name) or (not name and AUTO.search(block[:200])):
            return f"[신고 도구가 자동으로 붙인 접힌 영역: {name or '정보'}]"
        return block
    t = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    t = re.sub(r"<details>.*?</details>", details, t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "[이미지 첨부]", t)
    t = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "[첨부 데이터]", t)
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", t.replace("\r", "")).strip()


def main(extra_dirs):
    if OUT.exists():
        print("이미 있다:", OUT)
        return
    CACHE.mkdir(parents=True, exist_ok=True)
    raw_items = []
    for d in extra_dirs:
        for f in sorted(Path(d).glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            raw_items += data.get("items", []) if isinstance(data, dict) else data
    base = "https://api.github.com/repos/microsoft/vscode/issues?"
    for label, pages in LISTS.items():
        for p in pages:
            q = urllib.parse.urlencode({"state": "all", "per_page": 100, "page": p, "sort": "created", "direction": "desc", "labels": label})
            raw_items += curl_json(base + q, f"list_{label.replace('*', 'x')}_p{p}")
    for n, term in enumerate(SEARCH):
        q = urllib.parse.urlencode({"q": f"repo:microsoft/vscode is:issue {term}", "per_page": 50, "sort": "created", "order": "desc"})
        raw_items += curl_json("https://api.github.com/search/issues?" + q, f"search_{n:02d}")

    excluded = set(json.loads((ROOT / "results/vscode/design/excluded_from_test.json").read_text(encoding="utf-8"))["ids"])
    for name in ("golden_g1", "pool"):
        excluded |= {json.loads(line)["id"] for line in open(ROOT / "data" / "vscode" / f"{name}.jsonl", encoding="utf-8")}
    cand = {}
    for i in raw_items:
        if not isinstance(i, dict) or "number" not in i or "pull_request" in i or i["number"] in excluded or i["number"] in cand:
            continue
        names = {label["name"] for label in i["labels"]}
        raw = mask(i.get("body"))
        if i["user"]["type"] == "Bot" or i.get("author_association") not in EXTERNAL or names & SKIP or BOT.search(raw):
            continue
        body = clean(raw)
        if not 40 <= len(body) + len(i["title"]) or len(body) > 6000:
            continue
        cand[i["number"]] = {"id": i["number"], "url": i["html_url"], "title": mask(i["title"]), "body": body,
                             "github_labels": sorted(names), "created": i["created_at"][:10]}
    print("eligible", len(cand))
    rng = random.Random(SEED)
    picked = []
    for name, n, kind, value in BUCKETS:
        def ok(r):
            if kind == "label":
                return value in r["github_labels"]
            if kind == "short":
                return len(r["body"]) < value
            if kind == "words":
                return "feature-request" not in r["github_labels"] and bool(re.search(value, r["title"] + "\n" + r["body"][:1500], re.I))
            return True
        pool = sorted(k for k, r in cand.items() if ok(r))
        if kind == "words":  # 제목에 단어가 있는 글을 먼저
            first = [k for k in pool if re.search(value, cand[k]["title"], re.I)]
            rest = [k for k in pool if k not in set(first)]
            rng.shuffle(first)
            rng.shuffle(rest)
            chosen = (first + rest)[:n]
        else:
            chosen = rng.sample(pool, min(n, len(pool)))
        print(f"{name}: pool {len(pool)} picked {len(chosen)}")
        picked += [{**cand.pop(k), "hint": name} for k in chosen]
    rng.shuffle(picked)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for r in picked:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    lens = sorted(len(r["body"]) for r in picked)
    print("picked", len(picked), "median chars", lens[len(lens) // 2], "total chars", sum(lens))
    print("created", min(r["created"] for r in picked), max(r["created"] for r in picked))


if __name__ == "__main__":
    main(sys.argv[1:])
