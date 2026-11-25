"""최종 시험(TEST) 결과: 개선 전(base) 대 개선 후(v2)를 같은 문항끼리 짝지어 비교한다. 호출 없이 저장된 응답만 쓴다."""
import csv
import lib
import cls_pieces, scoring_pieces, extract_pieces
import cls_round, opt_round

out = []
def paired_rows(task, cands, P, items, idxs, split):
    for cid in cands:
        rb = lib.evaluate(task, cid, None, "base", items, idxs, split)
        rv = lib.evaluate(task, cid, P, "v2", items, idxs, split)
        a, b = lib.correct_vec(task, rb, items), lib.correct_vec(task, rv, items)
        d, lo, hi = lib.paired(b, a)
        mb, mv = lib.summarize(task, rb, items), lib.summarize(task, rv, items)
        out.append({"task": task, "config_id": cid, "n": len(a), "acc_base": round(sum(a)/len(a), 4), "acc_v2": round(sum(b)/len(b), 4),
                    "diff": round(d, 4), "ci_lo": round(lo, 4), "ci_hi": round(hi, 4), "significant": int(lo > 0 or hi < 0),
                    "cost_base": int(mb["cost_idx"]), "cost_v2": int(mv["cost_idx"])})

items = lib.load_fresh_cls()
paired_rows("cls", cls_round.CANDS, cls_pieces.PIECES["v2"], items, list(range(len(items))), "fresh")
for t, P in (("scoring", scoring_pieces.PIECES["v2"]), ("extract", extract_pieces.PIECES["v2"])):
    items, dev, S, He, Ho = lib.split_idx(t)
    paired_rows(t, opt_round.CANDS[t], P, items, Ho, "test")
with open(f"{lib.RES}/final_paired.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
for r in out:
    print(r["task"], r["config_id"], f"{r['acc_base']:.3f} -> {r['acc_v2']:.3f}", f"차이 {r['diff']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}]", "유의" if r["significant"] else "구분불가", "비용", r["cost_base"], "->", r["cost_v2"])
