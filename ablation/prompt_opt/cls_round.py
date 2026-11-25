"""분류 라운드 실행: python ablation/prompt_opt/cls_round.py <버전> [dev|test]

dev : 후보 5개를 해당 조각 버전으로 DEV(197건)에서 평가한다. 오류 목록(_dev_errors_<버전>.txt)도 만든다.
test: 새 시험 데이터(300건)에서 원래 프롬프트('base')와 해당 버전을 최종 1회 측정한다. DEV 선택이 끝난 뒤에만 쓴다.
"""
import csv
import re
import sys
import collections

import lib
from cls_pieces import PIECES

CANDS = ["R1E0F0M0Cfull", "R1E1F1M0Cfull", "R1E0F1M0Cfull", "R1E1F0M0Cshort", "R1E0F1M0Cnone"]  # 마지막이 현재 선정 조합


def pred_label(r):
    return r["pred"][0] if isinstance(r["pred"], list) and r["pred"] else str(r["pred"])


def run_dev(ver):
    items, dev, S, He, Ho = lib.split_idx("cls")
    P = None if ver == "base" else PIECES[ver]
    out = []
    allrows = {}
    for cid in CANDS:
        rows = lib.evaluate("cls", cid, P, ver, items, dev, "dev")
        m = lib.summarize("cls", rows, items)
        allrows[cid] = rows
        out.append({"version": ver, "config_id": cid, "n": len(rows), "acc": round(m["exact_set_acc"], 4),
                    "macro_f1": round(m["macro_f1"], 4), "cost_idx": int(m["cost_idx"]), "parse_fail": m["parse_fail"]})
        print(ver, cid, "DEV acc %.3f" % m["exact_set_acc"], "cost", int(m["cost_idx"]), "parse_fail", m["parse_fail"], flush=True)
    with open(f"{lib.RES}/cls_dev_{ver}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    # 오류 유형 요약과 사례 파일
    c = collections.Counter()
    lines = []
    for i in dev:
        preds = {cid: pred_label(next(r for r in allrows[cid] if r["idx"] == i)) for cid in CANDS}
        g = items[i][1]["cls_labels"][0]
        if all(p == g for p in preds.values()):
            continue
        t = items[i][0]
        summ, body = (t.split("\n", 1) + [""])[:2]
        lines.append(f"#{i} id{items[i][1]['id']} 정답:{g} | " + " | ".join(f"{cid[:9]}:{p}" for cid, p in preds.items()) +
                     f"\n  제목: {summ}\n  본문: {re.sub(chr(92)+'s+', ' ', body)[:300]}\n")
    for cid in CANDS:
        for r in allrows[cid]:
            g = items[r["idx"]][1]["cls_labels"][0]
            p = pred_label(r)
            if g != p:
                c[(cid, g, p)] += 1
    with open(f"{__import__('os').path.dirname(__file__)}/_dev_errors_{ver}.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    agg = collections.Counter()
    for (cid, g, p), n in c.items():
        agg[(g, p)] += n
    print("오답 유형(5개 후보 합계):", dict(agg.most_common()))


def run_test(ver):
    items = lib.load_fresh_cls()
    idxs = list(range(len(items)))
    P = None if ver == "base" else PIECES[ver]
    out = []
    for cid in CANDS:
        rows = lib.evaluate("cls", cid, P, ver, items, idxs, "fresh")
        m = lib.summarize("cls", rows, items)
        vec = lib.correct_vec("cls", rows, items)
        out.append({"version": ver, "config_id": cid, "n": len(rows), "acc": round(m["exact_set_acc"], 4),
                    "cost_idx": int(m["cost_idx"]), "parse_fail": m["parse_fail"]})
        print(ver, cid, "TEST acc %.3f" % m["exact_set_acc"], "cost", int(m["cost_idx"]), flush=True)
    with open(f"{lib.RES}/cls_test_{ver}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)


if __name__ == "__main__":
    ver, mode = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "dev")
    (run_dev if mode == "dev" else run_test)(ver)
