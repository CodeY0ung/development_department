"""점수·추출 평가 (스크리닝 -> 후보 선정 -> 홀드아웃 -> 짝지어 비교). 분류의 cls_v2.py와 같은 절차를 과제 인자로 일반화했다.

- 데이터: 기존 Bugzilla 결함 290건에서, 정답이 의심스러워 버리기로 한 건(intent_suspects.py)을 뺀 건.
  점수(체크리스트)·추출(OS, 증상)의 정답은 결함 보고에만 있어서 개선 요청·작업 건은 쓸 수 없다.
- 스크리닝: 정답 분포를 맞춘 60건으로 모든 조합을 평가한다.
- 후보: 스크리닝 상위 12 + 파레토 전선 + 1등 조합에서 기법 하나만 바꾼 이웃 조합.
- 홀드아웃: 스크리닝에 쓰지 않은 나머지 건에서 후보를 평가하고, 짝지어 비교로 차이의 95% 구간을 낸다.
- 선정: 홀드아웃 최고와 구분되지 않는(차이 구간이 0을 포함하는) 조합 중 가장 싼 조합.

실행: python ablation/eval_select.py <scoring|extract> [screen|select|confirm|all]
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
from intent_suspects import SUSPECTS  # noqa: E402

TOP_N = 12
QUOTA = {
    "scoring": {0: 20, 1: 20, 2: 20},
    "extract": {"기타": 24, "화면오류": 16, "응답없음": 12, "연결문제": 4, "크래시": 4},
}


def gold_key(task, m):
    if task == "scoring":
        return R.to_score_real(sum(c == "1" for c in m["bits"]))
    return m["symptom_labels"][0] if m["symptom_labels"] else "없음"


def valid_idx(items):
    return [i for i, (_, m) in enumerate(items) if m["id"] not in SUSPECTS]


def screen_set(task, items, seed=20261125):
    path = os.path.join(F.FULL, f"screen_idx_{task}.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    rng = random.Random(seed)
    groups = {}
    for i in valid_idx(items):
        groups.setdefault(gold_key(task, items[i][1]), []).append(i)
    chosen = []
    for key, q in QUOTA[task].items():
        pool = groups.get(key, [])
        rng.shuffle(pool)
        chosen += pool[:q]
    S = sorted(chosen)
    json.dump(S, open(path, "w"))
    return S


def paired_ci(a, b, n=2000, seed=11):
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    k = len(d)
    means = sorted(statistics.mean(d[rng.randrange(k)] for _ in range(k)) for _ in range(n))
    return statistics.mean(d), means[int(0.025 * n)], means[int(0.975 * n)]


def neighbors(cid, cfgs):
    base = {c.cid: c for c in cfgs}[cid].factors
    return [c.cid for c in cfgs if len([k for k in base if str(c.factors[k]) != str(base[k])]) == 1]


def screen(task, items, S):
    cfgs = grid.configs(task)
    print(f"[{task}] {len(cfgs)}개 조합 스크리닝 ({len(S)}건)", flush=True)
    for n, cfg in enumerate(cfgs, 1):
        F.ensure(task, cfg, S, items)
        if n % 4 == 0 or n == len(cfgs):
            print(f"  {n}/{len(cfgs)} 완료", flush=True)


def screen_summaries(task, items, S):
    primary = R.PRIMARY[task]
    sums = []
    for cfg in grid.configs(task):
        rows = [r for r in (F.load_store(task, cfg.cid).get(i) for i in S) if r is not None]
        sums.append(F.summarize(task, cfg, rows, items))
    front = F.pareto(sums, primary)
    for s in sums:
        s["pareto"] = int(s["config_id"] in front)
    return sorted(sums, key=lambda s: (-s[primary], s["cost_idx"])), front


def select(task, items, S):
    primary = R.PRIMARY[task]
    sums, front = screen_summaries(task, items, S)
    F.write_csv(os.path.join(F.CSV, f"{task}_screen_summary.csv"), sums)
    F.write_csv(os.path.join(F.CSV, f"{task}_screen_factor_effects.csv"), F.factor_effects(task, sums, primary))
    cfgs = grid.configs(task)
    top = [s["config_id"] for s in sums[:TOP_N]]
    nb = neighbors(top[0], cfgs)
    cand = list(dict.fromkeys(top + sorted(front) + nb))
    plan = {"top": top, "pareto": sorted(front), "neighbors_of": top[0], "neighbors": nb, "candidates": cand}
    json.dump(plan, open(os.path.join(F.FULL, f"{task}_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[{task}] 상위 {TOP_N} + 파레토 {len(front)} + 이웃 {len(nb)}({top[0]}) -> 후보 {len(cand)}개", flush=True)


def confirm(task, items, S):
    primary = R.PRIMARY[task]
    plan_path = os.path.join(F.FULL, f"{task}_plan.json")
    plan = json.load(open(plan_path, encoding="utf-8"))
    sset = set(S)
    H = [i for i in valid_idx(items) if i not in sset]
    cfgs = {c.cid: c for c in grid.configs(task)}
    sums_s = {s["config_id"]: s for s in screen_summaries(task, items, S)[0]}
    res = {}
    for n, cid in enumerate(plan["candidates"], 1):
        rows_h = F.ensure(task, cfgs[cid], H, items)
        res[cid] = {"sum": F.summarize(task, cfgs[cid], rows_h, items),
                    "ok": [F.item_correct(task, r, items) for r in rows_h]}
        print(f"  [{task}] 홀드아웃 {n}/{len(plan['candidates'])} {cid} {res[cid]['sum'][primary]:.3f}", flush=True)

    best = max(res, key=lambda c: (res[c]["sum"][primary], -res[c]["sum"]["cost_idx"]))
    out = []
    for cid, r in res.items():
        lo, hi = F.boot_ci(r["ok"])
        d, dlo, dhi = paired_ci(res[best]["ok"], r["ok"])
        out.append({"task": task, "config_id": cid, "n_screen": len(S), "n_holdout": len(H), "primary_metric": primary,
                    "screen_primary": sums_s[cid][primary], "holdout_primary": r["sum"][primary],
                    "holdout_item_acc": statistics.mean(r["ok"]), "holdout_ci_lo": lo, "holdout_ci_hi": hi,
                    "holdout_cost_idx": r["sum"]["cost_idx"], "holdout_parse_fail": r["sum"]["parse_fail"],
                    "diff_vs_best": -d, "diff_ci_lo": -dhi, "diff_ci_hi": -dlo,
                    "indistinguishable_from_best": int(dlo <= 0 <= dhi), "is_best": int(cid == best),
                    "role": ",".join(k for k, v in [("top", cid in plan["top"]), ("pareto", cid in plan["pareto"]),
                                                    ("neighbor", cid in plan["neighbors"])] if v)})
    out.sort(key=lambda r: (-r["holdout_primary"], r["holdout_cost_idx"]))
    pick = min((r for r in out if r["indistinguishable_from_best"]), key=lambda r: r["holdout_cost_idx"])
    for r in out:
        r["selected"] = int(r["config_id"] == pick["config_id"])
    F.write_csv(os.path.join(F.CSV, f"{task}_holdout_candidates.csv"), out)

    base = plan["neighbors_of"]
    paired = []
    for nb in plan["neighbors"]:
        d, dlo, dhi = paired_ci(res[nb]["ok"], res[base]["ok"])
        fac = [k for k in cfgs[base].factors if str(cfgs[nb].factors[k]) != str(cfgs[base].factors[k])][0]
        paired.append({"base": base, "variant": nb, "factor": fac, "base_value": cfgs[base].factors[fac],
                       "variant_value": cfgs[nb].factors[fac], "acc_base": statistics.mean(res[base]["ok"]),
                       "acc_variant": statistics.mean(res[nb]["ok"]), "diff": d, "diff_ci_lo": dlo, "diff_ci_hi": dhi,
                       "significant": int(dlo > 0 or dhi < 0), "cost_base": res[base]["sum"]["cost_idx"],
                       "cost_variant": res[nb]["sum"]["cost_idx"]})
    F.write_csv(os.path.join(F.CSV, f"{task}_paired_neighbors.csv"), paired)

    path = os.path.join(F.CSV, "finalists_screen_vs_holdout.csv")
    keep = []
    if os.path.exists(path):
        keep = [r for r in csv.DictReader(open(path, encoding="utf-8-sig")) if r["task"] != task]
    common = ["task", "config_id", "n_screen", "n_holdout", "primary_metric", "screen_primary", "holdout_primary",
              "holdout_item_acc", "holdout_ci_lo", "holdout_ci_hi", "holdout_cost_idx", "holdout_parse_fail"]
    merged = [{k: r.get(k, "") for k in common} for r in keep] + [{k: r[k] for k in common} for r in out[:8]]
    F.write_csv(path, merged, common)
    json.dump(plan | {"best": best, "selected": pick["config_id"]}, open(plan_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[{task}] 홀드아웃 최고 {best} ({res[best]['sum'][primary]:.3f}), 선정 {pick['config_id']}", flush=True)


def main(task, mode):
    items = R.load_items()  # 기존 Bugzilla 결함 290건(정답: 체크리스트, OS, 증상)
    S = screen_set(task, items)
    print(f"[{task}] 사용 {len(valid_idx(items))}건(의심 건 제외), 스크리닝 {len(S)}건", flush=True)
    if mode in ("screen", "all"):
        screen(task, items, S)
    if mode in ("select", "all"):
        select(task, items, S)
    if mode in ("confirm", "all"):
        confirm(task, items, S)


if __name__ == "__main__":
    tasks = [sys.argv[1]] if len(sys.argv) > 1 and sys.argv[1] in ("scoring", "extract") else ["scoring", "extract"]
    mode = sys.argv[2] if len(sys.argv) > 2 else "all"
    for t in tasks:
        main(t, mode)
