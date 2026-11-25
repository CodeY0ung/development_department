"""기준선(기법 없음) 조합이 홀드아웃 후보에 없으면, 홀드아웃에서 따로 측정해 {task}_holdout_candidates.csv에 추가한다.
개선 전/후를 같은 데이터(홀드아웃)로 비교하기 위함이다. 선정에는 영향을 주지 않는다(역할 baseline).
실행: python ablation/add_baseline.py <cls|scoring|extract>
"""
import csv
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import real_eval as R  # noqa: E402
import real_full as F  # noqa: E402
import grid  # noqa: E402
import eval_select as E  # noqa: E402

BASE = {"cls": "R0E0F0M0Cnone", "scoring": "base", "extract": "R0A0F0EV0C0M0"}


def main(task):
    items = R.load_items("cls") if task == "cls" else R.load_items()
    S = json.load(open(os.path.join(F.FULL, f"screen_idx_{task}.json" if task != "cls" else "screen_idx_cls.json")))
    sset = set(S)
    valid = [i for i, (_, m) in enumerate(items) if not m.get("quarantine")] if task == "cls" else E.valid_idx(items)
    H = [i for i in valid if i not in sset]
    path = os.path.join(F.CSV, f"{task}_holdout_candidates.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    cid = BASE[task]
    if any(r["config_id"] == cid for r in rows):
        print("이미 있음"); return
    cfgs = {c.cid: c for c in grid.configs(task)}
    rows_h = F.ensure(task, cfgs[cid], H, items)
    ok = [F.item_correct(task, r, items) for r in rows_h]
    s = F.summarize(task, cfgs[cid], rows_h, items)
    best_id = next(r["config_id"] for r in rows if r["is_best"] == "1")
    best_ok = [F.item_correct(task, r, items) for r in F.ensure(task, cfgs[best_id], H, items)]
    lo, hi = F.boot_ci(ok)
    d, dlo, dhi = E.paired_ci(best_ok, ok)
    primary = R.PRIMARY[task]
    scr = next(x for x in E.screen_summaries(task, items, S)[0] if x["config_id"] == cid) if task != "cls" else None
    new = {"task": task, "config_id": cid, "n_screen": rows[0]["n_screen"], "n_holdout": len(H), "primary_metric": primary,
           "screen_primary": scr[primary] if scr else "", "holdout_primary": s[primary], "holdout_item_acc": statistics.mean(ok),
           "holdout_ci_lo": lo, "holdout_ci_hi": hi, "holdout_cost_idx": s["cost_idx"], "holdout_parse_fail": s["parse_fail"],
           "diff_vs_best": -d, "diff_ci_lo": -dhi, "diff_ci_hi": -dlo, "indistinguishable_from_best": int(dlo <= 0 <= dhi),
           "is_best": 0, "selected": 0, "role": "baseline"}
    rows.append({k: new.get(k, "") for k in rows[0].keys()})
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(task, "기준선", cid, "홀드아웃", round(s[primary], 3), "CI", round(lo, 3), round(hi, 3), "비용", int(s["cost_idx"]))


if __name__ == "__main__":
    main(sys.argv[1])
