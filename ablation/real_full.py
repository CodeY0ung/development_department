"""실데이터 전체 조합 평가 (스크리닝 60건 → 상위 조합을 나머지 190건에서 확인).

모든 조합: 분류 48, 점수 17, 추출 64 = 129개 (기법 켜기/끄기 전수).
- 1단계(스크리닝): 라벨 비율을 맞춘 60건으로 129개 조합 전부 평가.
- 2단계(확인): 스크리닝 상위 N개 조합을 선정에 쓰지 않은 나머지 190건(홀드아웃)에서 다시 평가하고
  신뢰구간을 계산한다. 60건에서 뽑힌 1등이 우연인지 가려내기 위함이다.
- 이미 250건으로 돌린 조합(results/real)은 결과를 재사용한다.

실행: python ablation/real_full.py [screen|confirm|all]   (기본 all)
결과: ablation/results/real_full/{task}_{cid}.json, ablation/results/real_full/csv/*.csv
"""
import csv
import json
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import real_eval as R  # noqa: E402
import grid  # noqa: E402
from common import parallel  # noqa: E402

FULL = os.path.join(HERE, "results", "real_full")
CSV = os.path.join(FULL, "csv")
OLD = os.path.join(HERE, "results", "real")
os.makedirs(CSV, exist_ok=True)

TOP_N = 5
PRIMARY = R.PRIMARY
FACTOR_ORDER = {"cls": ["R", "E", "F", "M", "C"], "scoring": ["CL", "SEC", "FEW", "EVID", "MD"],
                "extract": ["R", "A", "F", "EV", "C", "M"]}


def stratified_screen(items, n_target=60, seed=20260601):
    """분류 라벨 비율을 맞춘 스크리닝 집합. 소수 라벨(성능 저하, 빈값)은 전부 포함한다."""
    rng = random.Random(seed)
    groups = {}
    for i, (_, m) in enumerate(items):
        key = m["cls_labels"][0] if m["cls_labels"] else "빈값"
        groups.setdefault(key, []).append(i)
    quota = {"기능 오류": 24, "UI/표시": 16, "기타": 10, "성능 저하": 9, "빈값": 2}
    chosen = []
    for key, q in quota.items():
        pool = groups.get(key, [])
        rng.shuffle(pool)
        chosen += pool[:q]
    return sorted(chosen)


def load_store(task, cid):
    path = os.path.join(FULL, f"{task}_{cid}.json")
    if os.path.exists(path):
        return {r["idx"]: r for r in json.load(open(path, encoding="utf-8"))["rows"]}
    old = os.path.join(OLD, f"{task}_{cid}.json")  # 250건 결과 재사용 (분류는 라벨이 바뀌어 재사용하지 않는다)
    if False and os.path.exists(old):  # API 키 시절 결과는 재사용하지 않는다(헤드리스로 모두 다시 측정)
        return {r["idx"]: r for r in json.load(open(old, encoding="utf-8"))["rows"]}
    return {}


def save_store(task, cid, store):
    path = os.path.join(FULL, f"{task}_{cid}.json")
    rows = [store[i] for i in sorted(store)]
    json.dump({"task": task, "config_id": cid, "rows": rows}, open(path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


def ensure(task, cfg, idx_list, items):
    """idx_list에 해당하는 응답이 없으면 호출해서 채운다."""
    store = load_store(task, cfg.cid)
    missing = [i for i in idx_list if i not in store or store[i].get("pred") == "ERR"]
    if missing:
        outs = parallel(lambda i: R._safe(cfg, items[i][0]), missing)
        for i, out in zip(missing, outs):
            store[i] = {"idx": i, "id": items[i][1]["id"], **out}
        save_store(task, cfg.cid, store)
    return [store[i] for i in idx_list]


def item_correct(task, r, items):
    m = items[r["idx"]][1]
    if task == "cls":
        p_set, _ = R.cls_pred_set(r["pred"])
        return float(p_set == set(m["cls_labels"]))
    if task == "scoring":
        g, p = R.score_pair(r, items)
        return float(g == p)
    g_os, g_sym = R.extract_gold(m)
    p = r["pred"] if isinstance(r["pred"], dict) else {}
    return float(p.get("os") == g_os and p.get("symptom") == g_sym)


def boot_ci(vals, n=1000, seed=7):
    rng = random.Random(seed)
    k = len(vals)
    means = sorted(statistics.mean(rng.choice(vals) for _ in range(k)) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def summarize(task, cfg, rows, items):
    m = R.METRICS[task](rows, items)
    m.update(R.cost_of(rows))
    return {"task": task, "config_id": cfg.cid, **cfg.factors, "n": len(rows), **m}


def _round(v):
    return round(v, 4) if isinstance(v, float) else v


def write_csv(path, rows, keys=None):
    if not rows:
        return
    keys = keys or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: _round(r.get(k, "")) for k in keys})


def pareto(summaries, primary):
    out = set()
    for s in summaries:
        dom = any((o[primary] >= s[primary] and o["cost_idx"] <= s["cost_idx"]) and
                  (o[primary] > s[primary] or o["cost_idx"] < s["cost_idx"]) for o in summaries if o is not s)
        if not dom:
            out.add(s["config_id"])
    return out


def factor_effects(task, summaries, primary):
    rows = []
    for name in FACTOR_ORDER[task]:
        levels = sorted({str(s[name]) for s in summaries})
        for lv in levels:
            sub = [s for s in summaries if str(s[name]) == lv]
            rows.append({"factor": name, "level": lv, "n_configs": len(sub),
                         f"mean_{primary}": statistics.mean(s[primary] for s in sub),
                         "mean_cost_idx": statistics.mean(s["cost_idx"] for s in sub)})
    return rows


def screen(items, S):
    for task in ["cls", "scoring", "extract"]:
        cfgs = grid.configs(task)
        print(f"[{task}] 조합 {len(cfgs)}개 스크리닝({len(S)}건)", flush=True)
        for n, cfg in enumerate(cfgs, 1):
            ensure(task, cfg, S, items)
            if n % 8 == 0 or n == len(cfgs):
                print(f"  {n}/{len(cfgs)} 완료", flush=True)


def analyze_screen(items, S):
    top = {}
    for task in ["cls", "scoring", "extract"]:
        primary = PRIMARY[task]
        sums, rows_by = [], {}
        for cfg in grid.configs(task):
            rows = [r for r in (load_store(task, cfg.cid).get(i) for i in S) if r is not None]
            rows_by[cfg.cid] = rows
            sums.append(summarize(task, cfg, rows, items))
        front = pareto(sums, primary)
        for s in sums:
            s["pareto"] = int(s["config_id"] in front)
        sums_sorted = sorted(sums, key=lambda s: (-s[primary], s["cost_idx"]))
        write_csv(os.path.join(CSV, f"{task}_screen_summary.csv"), sums_sorted)
        write_csv(os.path.join(CSV, f"{task}_screen_factor_effects.csv"), factor_effects(task, sums, primary))
        top[task] = [s["config_id"] for s in sums_sorted[:TOP_N]]
        print(f"[{task}] 스크리닝 상위 {TOP_N}: {top[task]} | 파레토 {len(front)}개", flush=True)
    json.dump(top, open(os.path.join(FULL, "finalists.json"), "w"), ensure_ascii=False)
    return top


def confirm(items, S):
    H = [i for i in range(len(items)) if i not in set(S)]
    top = json.load(open(os.path.join(FULL, "finalists.json"), encoding="utf-8"))
    out_rows = []
    for task in ["cls", "scoring", "extract"]:
        primary = PRIMARY[task]
        cfgs = {c.cid: c for c in grid.configs(task)}
        for cid in top[task]:
            cfg = cfgs[cid]
            rows_s = [load_store(task, cid)[i] for i in S]
            rows_h = ensure(task, cfg, H, items)
            ss, sh = summarize(task, cfg, rows_s, items), summarize(task, cfg, rows_h, items)
            vals = [item_correct(task, r, items) for r in rows_h]
            lo, hi = boot_ci(vals)
            out_rows.append({
                "task": task, "config_id": cid, "n_screen": len(rows_s), "n_holdout": len(rows_h),
                "primary_metric": primary, "screen_primary": ss[primary], "holdout_primary": sh[primary],
                "holdout_item_acc": statistics.mean(vals), "holdout_ci_lo": lo, "holdout_ci_hi": hi,
                "holdout_cost_idx": sh["cost_idx"], "holdout_parse_fail": sh["parse_fail"],
            })
            print(f"[{task}] {cid} 홀드아웃 완료", flush=True)
    write_csv(os.path.join(CSV, "finalists_screen_vs_holdout.csv"), out_rows)
    return out_rows


def main(mode):
    items = R.load_items()
    frozen = os.path.join(FULL, "screen_idx.json")
    if os.path.exists(frozen):  # 이미 정한 스크리닝 표본은 바꾸지 않는다 (결과 재사용, 홀드아웃 분리 유지)
        S = json.load(open(frozen, encoding="utf-8"))
    else:
        S = stratified_screen(items)
        json.dump(S, open(frozen, "w"))
    print(f"스크리닝 {len(S)}건, 홀드아웃 {len(items) - len(S)}건", flush=True)
    if mode in ("screen", "all"):
        screen(items, S)
        analyze_screen(items, S)
    if mode in ("confirm", "all"):
        confirm(items, S)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
