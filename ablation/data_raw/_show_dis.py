import json, sys
rows = [json.loads(l) for l in open("data_raw/bugzilla_eval_250.jsonl", encoding="utf-8")]
multi = [json.loads(l) for l in open("data_raw/labels_250_multi_def1.jsonl", encoding="utf-8")]
d = json.load(open("results/real_archive_def1/scoring_CL1SEC0FEW0EVID0M0.json", encoding="utf-8"))["rows"]
dis = json.load(open("data_raw/_disagree_def1.json"))
keys = ["env", "steps", "expected", "timing", "error"]
ids = sorted(int(k) for k in dis)
a, b = int(sys.argv[1]), int(sys.argv[2])
for i in ids[a:b]:
    r = d[i]; gold = multi[i]["bits"]
    fl = []
    for k in dis[str(i)]:
        k_i = keys.index(k)
        fl.append(f"{k}:정답{gold[k_i]}→모델{int(bool(r['met'].get(k)))}")
    body = (rows[i]["summary"] + " || " + rows[i]["body"]).replace("\n", " ")
    print(f"#{i} [{' '.join(fl)}] {body[:430]}")
