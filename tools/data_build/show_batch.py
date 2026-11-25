import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "vscode")
rows = {json.loads(l)["idx"]: json.loads(l) for l in open(os.path.join(DATA, "golden_g1.jsonl"), encoding="utf-8")}
done = {json.loads(l)["idx"] for l in open(os.path.join(DATA, "labels_g1.jsonl"), encoding="utf-8")} if os.path.exists(os.path.join(DATA, "labels_g1.jsonl")) else set()
tgt = [i for i in json.load(open(os.path.join(DATA, "label_targets.json"))) if i not in done]
n, cap = int(sys.argv[1]), int(sys.argv[2])
print(len(tgt), "건 남음")
for i in tgt[:n]:
    r = rows[i]; b = r["body"]
    print(f"\n##### idx={i} [{r['cls']}] {r['summary'][:90]}\n{b[:cap]}" + (f"\n…(+{len(b)-cap}자: {b[cap:cap+500].replace(chr(10),' ')})" if len(b) > cap else ""))
