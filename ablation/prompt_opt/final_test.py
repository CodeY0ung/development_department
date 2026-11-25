"""최종 시험: 선택한 버전을 시험 데이터에서 한 번 측정하고 개선 전(v1)과 짝지어 비교한다.

선택은 DEV 결과로 이미 정했다(분류 v4, 추출 v3, 점수 v2). 이 스크립트의 결과로 프롬프트를 다시 고치지 않는다.
- 분류: 새 시험 데이터 TEST2(cls_test2.jsonl)에서 v1, v2, v4를 후보 5개로 측정
- 추출: 기존 시험(홀드아웃 홀수 98건)에서 v1, v2(저장된 결과 재사용), v3 측정 (재사용 시험이라는 한계)
- 점수: 선택 버전 v2는 이미 같은 시험에서 측정되어 저장된 결과를 불러와 비교
python ablation/prompt_opt/final_test.py <cls|extract|scoring>
"""
import csv
import json
import os
import sys

import lib
import rr
import versions as V

CHOSEN = {"cls": "v4", "extract": "v3", "scoring": "v2"}
VERS = {"cls": ["v1", "v2", "v4"], "extract": ["v1", "v2", "v3"], "scoring": ["v1", "v2"]}


def load_test2():
    rows = [json.loads(l) for l in open(os.path.join(lib.DATA, "cls_test2.jsonl"), encoding="utf-8")]
    labels = [json.loads(l) for l in open(os.path.join(lib.DATA, "cls_test2_labels.jsonl"), encoding="utf-8")]
    return [(f"{r['summary']}\n{r['body']}", m) for r, m in zip(rows, labels)]


def main(task):
    if task == "cls":
        items = load_test2()
        idxs, split = list(range(len(items))), "fresh2"
    else:
        items, dev, S, He, Ho = lib.split_idx(task)
        idxs, split = Ho, "test"
    res = {}
    for ver in VERS[task]:
        P = rr.pieces_for(task, ver)
        for cid in rr.CANDS[task]:
            rows = lib.evaluate(task, cid, P, ver if ver != "v1" else "base", items, idxs, split)
            res[(ver, cid)] = {"rows": rows, "vec": lib.correct_vec(task, rows, items), "sum": lib.summarize(task, rows, items)}
            print(task, ver, cid, round(res[(ver, cid)]["sum"][rr.KEYM[task][0]], 4), flush=True)
    out = []
    for ver in VERS[task]:
        for cid in rr.CANDS[task]:
            a, b = res[("v1", cid)]["vec"], res[(ver, cid)]["vec"]
            d, lo, hi = lib.paired(b, a)
            s = res[(ver, cid)]["sum"]
            out.append({"task": task, "version": ver, "config_id": cid, "n": len(b), "acc": round(sum(b) / len(b), 4),
                        "primary": round(s[rr.KEYM[task][0]], 4), "diff_vs_v1": round(d, 4), "ci_lo": round(lo, 4), "ci_hi": round(hi, 4),
                        "significant": int(ver != "v1" and (lo > 0 or hi < 0)), "cost_idx": int(s["cost_idx"]), "parse_fail": s["parse_fail"]})
    os.makedirs(lib.RES, exist_ok=True)
    with open(os.path.join(lib.RES, f"final_{task}.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    for ver in VERS[task]:
        if ver == "v1":
            continue
        sub = {r["config_id"]: {k: r[k] for k in ("acc", "primary", "diff_vs_v1", "ci_lo", "ci_hi", "significant", "cost_idx")} for r in out if r["version"] == ver}
        V.log_result(task, ver, V.manifest(task, ver)["round"], "test_result", {"split": split, "n": len(idxs), **sub},
                     "최종 시험(한 번 측정). 선택 버전: " + CHOSEN[task] if ver == CHOSEN[task] else "최종 시험(참고, 선택 버전 아님)")
    V.render_md()
    for r in out:
        if r["version"] != "v1":
            print(task, r["version"], r["config_id"], f"{r['acc']:.3f}", f"차이 {r['diff_vs_v1']:+.3f} [{r['ci_lo']:+.3f},{r['ci_hi']:+.3f}]",
                  "유의" if r["significant"] else "구분불가", "비용", r["cost_idx"])


if __name__ == "__main__":
    main(sys.argv[1])
