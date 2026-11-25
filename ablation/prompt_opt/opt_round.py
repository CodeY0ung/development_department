"""점수·추출 라운드 실행: python ablation/prompt_opt/opt_round.py <scoring|extract> <버전> [dev|test]

dev : 후보 5개를 해당 조각 버전으로 DEV에서 평가한다 (태그 'base'는 원래 프롬프트).
test: TEST(홀드아웃 홀수 idx)에서 최종 1회 측정한다. DEV 선택이 끝난 뒤에만 쓴다.
"""
import csv
import sys

import lib
import scoring_pieces
import extract_pieces

CANDS = {
    "scoring": ["CL1SEC1FEW1EVID0M1", "CL1SEC1FEW0EVID0M1", "CL1SEC0FEW0EVID0M1", "CL1SEC0FEW0EVID0M0", "CL1SEC1FEW0EVID0M0"],
    "extract": ["R1A1F0EV1C1M1", "R1A1F0EV0C1M1", "R1A1F0EV0C1M0", "R1A1F0EV0C0M1", "R1A1F0EV0C0M0"],
}  # 마지막이 현재 선정 조합. 5번째 원래 후보(점수 CL1SEC1FEW1EVID0M0, 추출 R1A1F1EV0C1M1)는 선정 조합으로 대체했다
PIECES = {"scoring": scoring_pieces.PIECES, "extract": extract_pieces.PIECES}
KEYM = {"scoring": ("qwk", "exact", "mae", "item_acc(5항목)"), "extract": ("acc_os_and_symptom", "acc_os", "acc_symptom", "macro_f1_symptom")}


def run(task, ver, mode):
    items, dev, S, He, Ho = lib.split_idx(task)
    idxs = dev if mode == "dev" else Ho
    split = "dev" if mode == "dev" else "test"
    P = None if ver == "base" else PIECES[task][ver]
    out = []
    for cid in CANDS[task]:
        rows = lib.evaluate(task, cid, P, ver, items, idxs, split)
        m = lib.summarize(task, rows, items)
        rec = {"task": task, "version": ver, "split": split, "config_id": cid, "n": len(rows)}
        rec.update({k: round(m[k], 4) for k in KEYM[task]})
        rec.update({"cost_idx": int(m["cost_idx"]), "parse_fail": m["parse_fail"]})
        out.append(rec)
        print(task, ver, split, cid, {k: rec[k] for k in KEYM[task][:2]}, "cost", rec["cost_idx"], "pf", rec["parse_fail"], flush=True)
    with open(f"{lib.RES}/{task}_{split}_{ver}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "dev")
