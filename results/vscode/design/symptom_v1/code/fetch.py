"""증상 보기 설계용 이슈 수집(읽기 전용, 키 없는 GitHub API)."""
import json, os, random, re, subprocess, sys, time, urllib.parse, collections
ROOT, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, ROOT)
from service import context  # 서비스와 같은 본문 정리
from tools.data_build.collect_vscode import mask  # 이메일·멘션 가리기
PLAN = {"bug": [1, 3, 5, 8], "info-needed": [1, 3, 6], "freeze-slow-crash-leak": [1, 3], "": [2, 4, 6]}
BASE = "https://api.github.com/repos/microsoft/vscode/issues"
rows = {}
for label, pages in PLAN.items():
    for p in pages:
        path = f"{OUT}/raw/{label or 'all'}_p{p}.json"
        if not os.path.exists(path):
            q = {"state": "all", "per_page": 100, "page": p, "sort": "created", "direction": "desc"}
            if label: q["labels"] = label
            cmd = ["curl", "-sS", "--fail", "--max-time", "60", "-H", "User-Agent: eval-dataset-research/1.0", "-H", "Accept: application/vnd.github+json", BASE + "?" + urllib.parse.urlencode(q)]
            res = subprocess.run(cmd, capture_output=True)
            if res.returncode:
                print("FAIL", label, p, res.stderr.decode(errors="replace")[:150]); continue
            data = json.loads(res.stdout.decode("utf-8"))
            json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
            print(label or "all", p, len(data), flush=True)
            time.sleep(1)
        for i in json.load(open(path, encoding="utf-8")):
            if "pull_request" not in i:
                rows.setdefault(i["number"], (label or "all", i))
excl = {json.loads(l)["id"] for l in open(f"{ROOT}/data/vscode/golden_g1.jsonl", encoding="utf-8")}
seen_path = os.path.join(os.path.dirname(OUT), "pages", "issues.json")
excl |= {int(r["url"].rsplit("/", 1)[1]) for r in json.load(open(seen_path, encoding="utf-8"))}
BOT = re.compile(r"on behalf of|Authored (with|by)|Written by GitHub Copilot|🤖|^\s*Testing #\d+", re.M)
cand = collections.defaultdict(lambda: {"ext": [], "team": []})
for n, (grp, i) in rows.items():
    names = {l["name"] for l in i["labels"]}
    if n in excl or i["user"]["type"] == "Bot" or names & {"feature-request", "invalid", "testplan-item", "plan-item", "iteration-plan", "debt", "engineering", "error-telemetry"}:
        continue
    raw = mask(i.get("body"))
    body = context.clean(raw, 3000)
    if len((i["title"] + body).strip()) < 15:
        continue
    ext = i.get("author_association") in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER") and not BOT.search(raw)
    cand[grp]["ext" if ext else "team"].append({"id": n, "title": mask(i["title"]), "body": body, "cut": len(raw) > 3000, "labels": sorted(names), "group": grp, "external": ext, "created": i["created_at"][:10]})
for g, v in cand.items(): print("candidates", g, "external", len(v["ext"]), "team", len(v["team"]))
rng = random.Random(20261126)
QUOTA = {"bug": 170, "info-needed": 140, "freeze-slow-crash-leak": 84, "all": 56}
picked = []
for g, q in QUOTA.items():
    e, t = cand[g]["ext"][:], cand[g]["team"][:]
    rng.shuffle(e); rng.shuffle(t)
    take = e[: int(q * 0.9)]
    take += t[: q - len(take)]
    picked += take
rng.shuffle(picked)
opn, fit = picked[:300], picked[300:450]
def dump(name, items):
    with open(f"{OUT}/{name}.jsonl", "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps({"id": r["id"], "title": r["title"], "body": r["body"]}, ensure_ascii=False) + "\n")
for k in range(6): dump(f"open_{k+1}", opn[k::6])
for k in range(3): dump(f"fit_{k+1}", fit[k::3])
json.dump([{x: r[x] for x in ("id", "labels", "group", "external", "created", "cut")} | {"round": "open" if j < 300 else "fit"} for j, r in enumerate(picked[:450])], open(f"{OUT}/meta.json", "w"), ensure_ascii=False)
print("picked", len(picked), "open", len(opn), "fit", len(fit), "external", sum(r["external"] for r in picked[:450]), "cut", sum(r["cut"] for r in picked[:450]))
print("created", min(r["created"] for r in picked), max(r["created"] for r in picked))
for f in sorted(os.listdir(OUT)):
    if f.endswith(".jsonl"): print(f, os.path.getsize(f"{OUT}/{f}"))
