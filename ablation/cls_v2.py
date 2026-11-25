"""분류 평가 (클래스 6개 + 빈값, 353건): 스크리닝 -> 홀드아웃 확인 -> 짝지어 비교.

1) 스크리닝: 라벨 비율을 맞춘 60건으로 48개 조합 전부 평가한다.
2) 후보 선정: 스크리닝 상위 12개 + 파레토 전선 + 1등 조합에서 기법 하나만 바꾼 이웃 조합.
3) 홀드아웃: 스크리닝에 쓰지 않은 나머지 건에서 후보를 평가한다.
4) 짝지어 비교: 같은 문항에서 두 조합의 정오 차이를 부트스트랩해 차이의 95% 구간을 낸다.
5) 선정: 홀드아웃 최고 조합과 차이를 구분할 수 없는(차이 구간이 0을 포함하는) 조합 중 가장 싼 조합.

실행: python ablation/cls_v2.py [screen|select|confirm|all]
결과: results/real_full/cls_{cid}.json, results/real_full/csv/cls_*.csv, finalists_screen_vs_holdout.csv(분류 행 교체)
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
import real_full as F  # noqa: E402
import grid  # noqa: E402

TASK = "cls"
PRIMARY = R.PRIMARY[TASK]
TOP_N = 12
QUOTA = {"결함": 20, "개선 요청": 20, "작업": 20}
SCREEN_FILE = os.path.join(F.FULL, "screen_idx_cls.json")
PLAN_FILE = os.path.join(F.FULL, "cls_plan.json")


def make_screen(items, seed=20261125):
    rng = random.Random(seed)
    groups = {}
    for i, (_, m) in enumerate(items):
        if m.get("quarantine"):  # 검수 대상은 선정에 쓰지 않는다
            continue
        groups.setdefault(m["cls_labels"][0] if m["cls_labels"] else "빈값", []).append(i)
    chosen = []
    for key, q in QUOTA.items():
        pool = groups.get(key, [])
        rng.shuffle(pool)
        chosen += pool[:q]
    return sorted(chosen)


def screen_set(items):
    if os.path.exists(SCREEN_FILE):  # 한 번 정한 스크리닝 표본은 바꾸지 않는다
        return json.load(open(SCREEN_FILE, encoding="utf-8"))
    S = make_screen(items)
    json.dump(S, open(SCREEN_FILE, "w"))
    return S


def screen(items, S):
    cfgs = grid.configs(TASK)
    print(f"[cls] {len(cfgs)}개 조합 스크리닝 ({len(S)}건)", flush=True)
    for n, cfg in enumerate(cfgs, 1):
        F.ensure(TASK, cfg, S, items)
        if n % 4 == 0 or n == len(cfgs):
            print(f"  {n}/{len(cfgs)} 완료", flush=True)


def screen_summaries(items, S):
    sums = []
    for cfg in grid.configs(TASK):
        rows = [r for r in (F.load_store(TASK, cfg.cid).get(i) for i in S) if r is not None]
        sums.append(F.summarize(TASK, cfg, rows, items))
    front = F.pareto(sums, PRIMARY)
    for s in sums:
        s["pareto"] = int(s["config_id"] in front)
    return sorted(sums, key=lambda s: (-s[PRIMARY], s["cost_idx"])), front


def neighbors(cid, cfgs):
    """기준 조합에서 기법 하나만 다른 조합."""
    base = {c.cid: c for c in cfgs}[cid].factors
    out = []
    for c in cfgs:
        diff = [k for k in base if str(c.factors[k]) != str(base[k])]
        if len(diff) == 1:
            out.append(c.cid)
    return out


def select(items, S):
    sums, front = screen_summaries(items, S)
    F.write_csv(os.path.join(F.CSV, "cls_screen_summary.csv"), sums)
    F.write_csv(os.path.join(F.CSV, "cls_screen_factor_effects.csv"), F.factor_effects(TASK, sums, PRIMARY))
    cfgs = grid.configs(TASK)
    top = [s["config_id"] for s in sums[:TOP_N]]
    nb = neighbors(top[0], cfgs)
    cand = list(dict.fromkeys(top + sorted(front) + nb))
    plan = {"top": top, "pareto": sorted(front), "neighbors_of": top[0], "neighbors": nb, "candidates": cand}
    json.dump(plan, open(PLAN_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[cls] 상위 {TOP_N} + 파레토 {len(front)} + 이웃 {len(nb)}({top[0]}) -> 후보 {len(cand)}개", flush=True)
    return plan


def paired_ci(a, b, n=2000, seed=11):
    """같은 문항의 정오(0/1) 차이 a-b의 평균과 95% 구간."""
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    k = len(d)
    means = sorted(statistics.mean(d[rng.randrange(k)] for _ in range(k)) for _ in range(n))
    return statistics.mean(d), means[int(0.025 * n)], means[int(0.975 * n)]


def confirm(items, S):
    plan = json.load(open(PLAN_FILE, encoding="utf-8"))
    H = [i for i in range(len(items)) if i not in set(S) and not items[i][1].get("quarantine")]
    cfgs = {c.cid: c for c in grid.configs(TASK)}
    sums_s = {s["config_id"]: s for s in screen_summaries(items, S)[0]}
    res = {}
    for n, cid in enumerate(plan["candidates"], 1):
        rows_h = F.ensure(TASK, cfgs[cid], H, items)
        res[cid] = {"rows": rows_h, "sum": F.summarize(TASK, cfgs[cid], rows_h, items),
                    "ok": [F.item_correct(TASK, r, items) for r in rows_h]}
        print(f"  홀드아웃 {n}/{len(plan['candidates'])} {cid} {res[cid]['sum'][PRIMARY]:.3f}", flush=True)

    best = max(res, key=lambda c: (res[c]["sum"][PRIMARY], -res[c]["sum"]["cost_idx"]))
    out, paired = [], []
    for cid, r in res.items():
        lo, hi = F.boot_ci(r["ok"])
        d, dlo, dhi = paired_ci(res[best]["ok"], r["ok"])
        indist = int(dlo <= 0 <= dhi)
        out.append({"task": TASK, "config_id": cid, "n_screen": len(S), "n_holdout": len(H), "primary_metric": PRIMARY,
                    "screen_primary": sums_s[cid][PRIMARY], "holdout_primary": r["sum"][PRIMARY],
                    "holdout_item_acc": statistics.mean(r["ok"]), "holdout_ci_lo": lo, "holdout_ci_hi": hi,
                    "holdout_cost_idx": r["sum"]["cost_idx"], "holdout_parse_fail": r["sum"]["parse_fail"],
                    "diff_vs_best": -d, "diff_ci_lo": -dhi, "diff_ci_hi": -dlo, "indistinguishable_from_best": indist,
                    "is_best": int(cid == best), "role": ",".join(
                        k for k, v in [("top", cid in plan["top"]), ("pareto", cid in plan["pareto"]),
                                       ("neighbor", cid in plan["neighbors"])] if v)})
    out.sort(key=lambda r: (-r["holdout_primary"], r["holdout_cost_idx"]))
    pick = min((r for r in out if r["indistinguishable_from_best"]), key=lambda r: r["holdout_cost_idx"])
    for r in out:
        r["selected"] = int(r["config_id"] == pick["config_id"])
    F.write_csv(os.path.join(F.CSV, "cls_holdout_candidates.csv"), out)

    # 이웃 비교: 1등 스크리닝 조합에서 기법 하나만 바꿨을 때의 홀드아웃 차이 (짝지어 비교)
    base = plan["neighbors_of"]
    for nb in plan["neighbors"]:
        d, dlo, dhi = paired_ci(res[nb]["ok"], res[base]["ok"])
        diff = [k for k in cfgs[base].factors if str(cfgs[nb].factors[k]) != str(cfgs[base].factors[k])][0]
        paired.append({"base": base, "variant": nb, "factor": diff, "base_value": cfgs[base].factors[diff],
                       "variant_value": cfgs[nb].factors[diff], "acc_base": statistics.mean(res[base]["ok"]),
                       "acc_variant": statistics.mean(res[nb]["ok"]), "diff": d, "diff_ci_lo": dlo, "diff_ci_hi": dhi,
                       "significant": int(dlo > 0 or dhi < 0),
                       "cost_base": res[base]["sum"]["cost_idx"], "cost_variant": res[nb]["sum"]["cost_idx"]})
    F.write_csv(os.path.join(F.CSV, "cls_paired_neighbors.csv"), paired)

    # 분류 행만 교체해서 공통 파일(finalists_screen_vs_holdout.csv)에 합친다
    path = os.path.join(F.CSV, "finalists_screen_vs_holdout.csv")
    keep = []
    if os.path.exists(path):
        keep = [r for r in csv.DictReader(open(path, encoding="utf-8-sig")) if r["task"] != TASK]
    common = ["task", "config_id", "n_screen", "n_holdout", "primary_metric", "screen_primary", "holdout_primary",
              "holdout_item_acc", "holdout_ci_lo", "holdout_ci_hi", "holdout_cost_idx", "holdout_parse_fail"]
    merged = [{k: r.get(k, "") for k in common} for r in keep] + [{k: r[k] for k in common} for r in out[:8]]
    F.write_csv(path, merged, common)
    json.dump(plan | {"best": best, "selected": pick["config_id"]}, open(PLAN_FILE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[cls] 홀드아웃 최고 {best} ({res[best]['sum'][PRIMARY]:.3f}), 선정 {pick['config_id']}", flush=True)


def main(mode):
    items = R.load_items(TASK)
    S = screen_set(items)
    print(f"전체 {len(items)}건, 스크리닝 {len(S)}건, 홀드아웃 {len(items) - len(S)}건", flush=True)
    if mode in ("screen", "all"):
        screen(items, S)
    if mode in ("select", "all"):
        select(items, S)
    if mode in ("confirm", "all"):
        confirm(items, S)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
