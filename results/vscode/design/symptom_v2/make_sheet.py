"""사람이 증상을 라벨링하는 한글 퀴즈(로컬 HTML)를 만든다. 번역은 human_items_ko.json. 사용법: python make_sheet.py <저장해 둔 GitHub API 응답 폴더>"""
import collections
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data_build.collect_vscode import mask  # noqa: E402

QUOTA = {"bug": 15, "info-needed": 12, "freeze-slow-crash-leak": 8, "all": 5}
SKIP = {"feature-request", "invalid", "testplan-item", "plan-item", "iteration-plan", "debt", "engineering", "error-telemetry"}
BOT = re.compile(r"on behalf of|Authored (with|by)|Written by GitHub Copilot|🤖|^\s*Testing #\d+", re.M)
NOISE = re.compile(r"<!--.*?-->|!\[[^\]]*\]\([^)]*\)|<img[^>]*>|data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", re.S)


def main(raw_dir: str) -> None:
    out_items = HERE / "human_items.jsonl"
    if out_items.exists():  # 같은 40건을 유지한다(다시 뽑으면 저장한 라벨과 어긋난다)
        items = [json.loads(line) for line in out_items.read_text(encoding="utf-8").splitlines()]
    else:
        excl_path = ROOT / "results/vscode/design/excluded_from_test.json"
        excl = json.loads(excl_path.read_text(encoding="utf-8"))
        used = set(excl["ids"])
        cand, seen = collections.defaultdict(list), set()
        for group in QUOTA:
            for f in sorted(Path(raw_dir).glob(f"{group}_p*.json")):
                for i in json.loads(f.read_text(encoding="utf-8")):
                    n = i["number"]
                    raw = mask(i.get("body"))
                    external = i.get("author_association") in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER")
                    if ("pull_request" in i or n in used or n in seen or i["user"]["type"] == "Bot" or not external
                            or BOT.search(raw) or SKIP & {l["name"] for l in i["labels"]}):
                        continue
                    body = NOISE.sub("", raw).replace("\r", "")
                    body = re.sub(r"\n\s*\n\s*\n+", "\n\n", body).strip()
                    if len((i["title"] + body).strip()) < 15:
                        continue
                    seen.add(n)
                    cand[group].append({"id": n, "url": i["html_url"], "title": mask(i["title"]), "body": body})
        rng = random.Random(20261127)
        items = []
        for g, q in QUOTA.items():
            print(g, "candidates", len(cand[g]))
            items += rng.sample(cand[g], min(q, len(cand[g])))
        rng.shuffle(items)
        out_items.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items), encoding="utf-8")
        excl["ids"] = sorted(used | {r["id"] for r in items})
        excl_path.write_text(json.dumps(excl, ensure_ascii=False), encoding="utf-8")

    guide = (HERE / "guide_symptom_v2.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (?!값 \||---)(\S+) \| ([^|]+) \|", guide, re.M)
    options = [{"name": n, "def": d.strip().replace("**", "")} for n, d in rows]
    ko = json.loads((HERE / "human_items_ko.json").read_text(encoding="utf-8"))
    shown = [{**r, "title_ko": ko[str(r["id"])]["t"], "body_ko": ko[str(r["id"])]["b"], "cut": ko[str(r["id"])]["cut"]} for r in items]
    data = json.dumps({"items": shown, "options": options, "guide": guide}, ensure_ascii=False).replace("<", "\\u003c")  # 본문의 태그가 script를 끊지 않게
    page = (HERE / "sheet_template.html").read_text(encoding="utf-8").replace("__DATA__", data)
    (HERE / "labeling_sheet.html").write_text(page, encoding="utf-8")
    print("items", len(shown), "options", len(options), [o["name"] for o in options])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
