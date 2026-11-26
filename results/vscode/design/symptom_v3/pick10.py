"""v3 재확인용 10건을 한 번만 뽑는다. 사용법: python pick10.py <저장해 둔 GitHub API 응답 폴더>

경계에 걸릴 만한 글을 넣으려고 원문 단어로 후보 묶음을 만들고 묶음 안에서는 무작위로 뽑는다(증상 판단 없음).
따라서 이 10건의 일치율은 전체 글의 일치율이 아니다. 번역을 충실히 하려고 본문 150~4000자 글만 쓴다.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data_build.collect_vscode import mask  # noqa: E402

SKIP = {"feature-request", "invalid", "testplan-item", "plan-item", "iteration-plan", "debt", "engineering", "error-telemetry"}
BOT = re.compile(r"on behalf of|Authored (with|by)|Written by GitHub Copilot|🤖|^\s*Testing #\d+", re.M)
NOISE = re.compile(r"<!--.*?-->|<details>.*?</details>|!\[[^\]]*\]\([^)]*\)|<img[^>]*>|data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", re.S)
BUCKETS = [  # (이름, 뽑을 수, 원문에서 찾을 단어)
    ("loss_words", 3, r"\b(lost|lose|loses|deleted|deletes|overwrit\w+|disappear\w*|wiped|gone|reverted)\b"),
    ("display_words", 3, r"\b(not (shown|showing|visible|displayed)|missing|blank|empty|overlap\w*|flicker\w*|invisible|cut off)\b"),
    ("behavior_words", 2, r"\b(instead|incorrect\w*|wrong\w*|ignor\w+|unexpected\w*|automatically)\b"),
    ("random", 2, r""),
]


def main(raw_dir: str) -> None:
    out = HERE / "human_items.jsonl"
    if out.exists():
        print("이미 뽑았다:", out)
        return
    excl_path = ROOT / "results/vscode/design/excluded_from_test.json"
    excl = json.loads(excl_path.read_text(encoding="utf-8"))
    used, cand = set(excl["ids"]), {}
    for f in sorted(Path(raw_dir).glob("*.json")):
        for i in json.loads(f.read_text(encoding="utf-8")):
            raw = mask(i.get("body"))
            if ("pull_request" in i or i["number"] in used or i["user"]["type"] == "Bot"
                    or i.get("author_association") not in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER")
                    or BOT.search(raw) or SKIP & {l["name"] for l in i["labels"]}):
                continue
            body = re.sub(r"\n\s*\n\s*\n+", "\n\n", NOISE.sub("", raw).replace("\r", "")).strip()
            if 150 <= len(body) <= 4000 and re.search(r"[A-Za-z]{3}", body):
                cand[i["number"]] = {"id": i["number"], "url": i["html_url"], "title": mask(i["title"]), "body": body}
    rng = random.Random(20261128)
    picked = []
    for name, n, pattern in BUCKETS:
        pool = sorted(k for k, v in cand.items() if not pattern or re.search(pattern, v["title"] + "\n" + v["body"], re.I))
        chosen = rng.sample(pool, min(n, len(pool)))
        print(name, "candidates", len(pool), "picked", len(chosen))
        picked += [{**cand.pop(k), "bucket": name} for k in chosen]
    rng.shuffle(picked)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in picked), encoding="utf-8")
    excl["ids"] = sorted(used | {r["id"] for r in picked})
    excl_path.write_text(json.dumps(excl, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
