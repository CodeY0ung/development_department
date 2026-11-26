"""기법 조합 평가 실행기 (스크리닝 60건 -> 상위 5개 -> 홀드아웃 140건 -> 선정).

실행: EVAL_WORKERS=32 python -m eval.runner <v0|screen|confirm|select|all|compose|cache_probe|smoke|sources>
  v0           기법 없는 프롬프트를 200건 전체에서 잰다(참고 수치)
  sources    문서별 추천 케이스(eval/candidates.py)를 골든셋 200건 전체에서 평가해 문서별 비교표(sources_comparison.csv)를 만든다. 응답은 results/vscode/lit/에 저장.
  screen       과제별 128개 조합(총 384개)을 스크리닝 60건으로 평가하고 상위 5개를 finalists.json에 저장
  confirm      상위 5개를 나머지 140건(홀드아웃)에서 확인(신뢰구간 포함)
  select       홀드아웃에서 가장 좋은 조합과 짝지은 비교로 구분이 안 되는 것 중 가장 싼 조합을 과제별로 선정(--apply면 config/selected.json 갱신)
  all          screen + confirm + select
  compose      호출 묶기 비교: 선정(또는 기본) 조합의 separate vs merged를 스크리닝 60건에서 비교
  cache_probe  같은 시스템 프롬프트로 연속 호출해 prefix cache 읽기 토큰을 확인
  smoke        작은 규모(조합 2개 x 4건)로 배선만 확인. 결과는 results/vscode/_smoke에 쓰고 평가 기록으로 치지 않는다.
응답은 results/vscode/v1/{task}_{조합ID}.json에 저장되고, 이미 저장된 응답은 다시 호출하지 않는다.
이 모듈은 서비스와 같은 service.tasks.run_task를 호출한다(서비스와 평가가 같은 코드 경로).
"""
import csv
import json
import os
import random
import re
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval import data as D  # noqa: E402
from eval import metrics as M  # noqa: E402
from llm_config import get_client  # noqa: E402
from service import prompts as P  # noqa: E402
from service.tasks import run_task  # noqa: E402

TOP_N = 5
PERF_KEYS = ("in_tok", "out_tok", "cost_idx", "usd_per_1k", "calls", "latency", "latency_p50", "latency_p95")
TASKS = P.TASKS


def specs_for(task):
    return P.all_specs(task)


OUT = Path(os.environ.get("EVAL_OUT") or D.RESULTS / "v1")
CSV = OUT / "csv"
WORKERS = int(os.environ.get("EVAL_WORKERS", "32"))


# ------------------------------------------------------------------ 응답 저장소

def _path(task, cid):
    return OUT / f"{task}_{cid}.json"


def load_store(task, cid):
    p = _path(task, cid)
    if p.exists():
        return {r["idx"]: r for r in json.loads(p.read_text(encoding="utf-8"))["rows"]}
    return {}


def save_store(task, cid, store):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [store[i] for i in sorted(store)]
    _path(task, cid).write_text(json.dumps({"task": task, "config_id": cid, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


def _one(spec, items, i, client):
    try:
        r = run_task(spec, items[i][0], client)
        return {"idx": i, "id": items[i][1]["id"], "pred": r.pred, "met": r.met, "in_tok": r.in_tok, "out_tok": r.out_tok,
                "cache_read_tok": r.cache_read_tok, "latency": r.latency, "calls": r.calls, "workers": WORKERS}
    except Exception as e:  # noqa: BLE001
        return {"idx": i, "id": items[i][1]["id"], "pred": "ERR", "met": None, "in_tok": 0, "out_tok": 0,
                "cache_read_tok": 0, "latency": 0.0, "calls": 0, "error": f"{type(e).__name__}: {e}"}


def ensure(spec, idx_list, items, client):
    """idx_list에 해당하는 응답이 없거나 오류였으면 호출해서 채운다."""
    store = load_store(spec.task, spec.cid)
    missing = [i for i in idx_list if i not in store or store[i]["pred"] == "ERR"]
    if missing:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            outs = list(ex.map(lambda i: _one(spec, items, i, client), missing))
        for o in outs:
            store[o["idx"]] = o
        save_store(spec.task, spec.cid, store)
    return [store[i] for i in idx_list]


# ------------------------------------------------------------------ 요약·분석

def summarize(spec, rows, items):
    metas = [items[r["idx"]][1] for r in rows]
    s = {"task": spec.task, "config_id": spec.cid, **spec.factors, "n": len(rows)}
    s.update(M.METRICS[spec.task](rows, metas))
    s.update(M.cost_of(rows))
    s["errors"] = sum(r["pred"] == "ERR" for r in rows)
    return s


def _round(v):
    return round(v, 4) if isinstance(v, float) else v


def write_csv(path, rows):
    if not rows:
        return
    CSV.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: _round(r.get(k, "")) for k in keys})


def pareto(sums, primary):
    out = set()
    for s in sums:
        dominated = any(o[primary] >= s[primary] and o["cost_idx"] <= s["cost_idx"] and o["latency_p50"] <= s["latency_p50"] and
                        (o[primary] > s[primary] or o["cost_idx"] < s["cost_idx"] or o["latency_p50"] < s["latency_p50"])
                        for o in sums if o is not s)
        if not dominated:
            out.add(s["config_id"])
    return out


def factor_effects(sums, primary):
    rows = []
    for name in P.FACTORS:
        for lv in (0, 1):
            sub = [s for s in sums if s[name] == lv]
            if sub:
                rows.append({"factor": name, "level": lv, "n_configs": len(sub),
                             f"mean_{primary}": statistics.mean(s[primary] for s in sub),
                             "mean_cost_idx": statistics.mean(s["cost_idx"] for s in sub),
                             "mean_latency_p50": statistics.mean(s["latency_p50"] for s in sub)})
    return rows


def screen(items, S, client, task_filter=None, spec_filter=None):
    for task in task_filter or TASKS:
        specs = spec_filter(specs_for(task)) if spec_filter else specs_for(task)
        print(f"[{task}] 조합 {len(specs)}개 스크리닝({len(S)}건)", flush=True)
        for n, spec in enumerate(specs, 1):
            ensure(spec, S, items, client)
            if n % 8 == 0 or n == len(specs):
                print(f"  {n}/{len(specs)} 완료", flush=True)


def analyze_screen(items, S, task_filter=None):
    top = {}
    for task in task_filter or TASKS:
        primary = M.PRIMARY[task]
        sums = []
        for spec in specs_for(task):
            st = load_store(task, spec.cid)
            rows = [st[i] for i in S if i in st]
            if len(rows) == len(S):
                sums.append(summarize(spec, rows, items))
        if not sums:
            continue
        front = pareto(sums, primary)
        for s in sums:
            s["pareto"] = int(s["config_id"] in front)
        ordered = sorted(sums, key=lambda s: (-s[primary], s["cost_idx"], s["latency_p50"]))
        write_csv(CSV / f"{task}_screen_summary.csv", ordered)
        write_csv(CSV / f"{task}_screen_factor_effects.csv", factor_effects(sums, primary))
        top[task] = [s["config_id"] for s in ordered[:TOP_N]]
        print(f"[{task}] 스크리닝 상위 {TOP_N}: {top[task]} | 파레토 {len(front)}개", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "finalists.json").write_text(json.dumps(top, ensure_ascii=False), encoding="utf-8")
    return top


def _spec_from_cid(task, cid):
    m = re.search(r"E(low|medium|high)$", cid)
    f = {k: int(v) for k, v in re.findall(r"([A-Z])(\d)", cid[:m.start()] if m else cid)}
    return P.make_spec(task, f, m.group(1) if m else None)


def boot_ci(vals, n=1000, seed=7):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(vals, k=len(vals))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def confirm(items, S, client):
    H = [i for i in range(len(items)) if i not in set(S)]
    top = json.loads((OUT / "finalists.json").read_text(encoding="utf-8"))
    out = []
    for task in TASKS:
        primary = M.PRIMARY[task]
        for cid in top.get(task, []):
            spec = _spec_from_cid(task, cid)
            rows_s = [load_store(task, cid)[i] for i in S]
            rows_h = ensure(spec, H, items, client)
            ss, sh = summarize(spec, rows_s, items), summarize(spec, rows_h, items)
            vals = [M.item_correct(task, r, items[r["idx"]][1]) for r in rows_h]
            lo, hi = boot_ci(vals)
            out.append({"task": task, "config_id": cid, "n_screen": len(rows_s), "n_holdout": len(rows_h),
                        "primary_metric": primary, "screen_primary": ss[primary], "holdout_primary": sh[primary],
                        "holdout_item_acc": statistics.mean(vals), "holdout_ci_lo": lo, "holdout_ci_hi": hi,
                        "holdout_cost_idx": sh["cost_idx"], "holdout_usd_per_1k": sh["usd_per_1k"],
                        "holdout_latency_p50": sh["latency_p50"], "holdout_latency_p95": sh["latency_p95"], "holdout_calls": sh["calls"], "holdout_errors": sh["errors"]})
            print(f"[{task}] {cid} 홀드아웃 완료", flush=True)
    write_csv(CSV / "finalists_screen_vs_holdout.csv", out)
    return out


def paired_diff_ci(a, b, n=1000, seed=11):
    rng = random.Random(seed)
    diffs = [x - y for x, y in zip(a, b)]
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def select(items, S, apply=False):
    """홀드아웃에서 가장 좋은 조합과 짝지은 차이의 95% 구간이 0을 포함하는(구분 안 되는) 조합 중 가장 싼 것."""
    H = [i for i in range(len(items)) if i not in set(S)]
    top = json.loads((OUT / "finalists.json").read_text(encoding="utf-8"))
    chosen = {}
    for task in TASKS:
        cands = []
        for cid in top.get(task, []):
            st = load_store(task, cid)
            rows = [st[i] for i in H]
            cands.append({"cid": cid, "vec": [M.item_correct(task, r, items[r["idx"]][1]) for r in rows],
                          "perf": M.cost_of(rows), "cost": M.cost_of(rows)["cost_idx"], "acc": statistics.mean(M.item_correct(task, r, items[r["idx"]][1]) for r in rows)})
        if not cands:
            continue
        best = max(cands, key=lambda c: c["acc"])
        tied = []
        for c in cands:
            lo, hi = paired_diff_ci(best["vec"], c["vec"]) if c is not best else (0, 0)
            if lo <= 0 <= hi:
                tied.append(c)
        within = [c for c in tied if c["perf"]["latency_p95"] <= M.SPEED_CAP_P95_SEC]  # 속도 상한을 지킨 것 중 가장 싼 것. 없으면 가장 빠른 것
        pick = min(within, key=lambda c: (c["cost"], c["perf"]["latency_p50"])) if within else min(tied, key=lambda c: c["perf"]["latency_p95"])
        chosen[task] = {"config_id": pick["cid"], "holdout_item_acc": pick["acc"], "cost_idx": pick["cost"],
                        "speed_cap_p95_sec": M.SPEED_CAP_P95_SEC, "speed_cap_met": bool(within),
                        "usd_per_1k": pick["perf"]["usd_per_1k"], "latency_p50": pick["perf"]["latency_p50"], "latency_p95": pick["perf"]["latency_p95"],
                        "best_config_id": best["cid"], "indistinguishable_from_best": [c["cid"] for c in tied]}
        print(f"[{task}] 선정 {pick['cid']} (최고 {best['cid']}와 구분 안 되는 후보 {len(tied)}개, 속도 상한 {'충족' if within else '충족 후보 없음'})", flush=True)
    (OUT / "selected.json").write_text(json.dumps(chosen, ensure_ascii=False, indent=1), encoding="utf-8")
    if apply:
        cfg_path = ROOT / "config" / "selected.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        for task, c in chosen.items():
            m = re.search(r"E(low|medium|high)$", c["config_id"])
            cfg["tasks"][task] = {k: int(v) for k, v in re.findall(r"([A-Z])(\d)", c["config_id"][:m.start()] if m else c["config_id"])}
            if m:
                cfg["tasks"][task]["effort"] = m.group(1)
        cfg["version"] = "selected-from-eval"
        cfg["note"] = "평가로 선정한 조합(results/vscode/v1/selected.json). merged는 평가 대상이 아니라 기본값 그대로다."
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print("config/selected.json 갱신", flush=True)
    return chosen


# ------------------------------------------------------------------ 호출 묶기 비교와 캐시 확인

def compose(items, S, client):
    """선정(또는 임시 기본) 조합으로 separate 3호출과 merged 1호출을 같은 스크리닝 60건에서 비교한다."""
    from service import config
    cfg = config.load()
    rows_out = []
    seps = {t: config.spec_for(t, cfg) for t in TASKS}
    for t, spec in seps.items():
        rows = ensure(spec, S, items, client)
        rows_out.append({"mode": "separate", "task": t, "config_id": spec.cid, **{k: v for k, v in summarize(spec, rows, items).items() if k in ("acc", "qwk", "acc_os_and_symptom", *PERF_KEYS)}})
    mspec = config.spec_for("merged", cfg)
    store = load_store("merged", mspec.cid)
    missing = [i for i in S if i not in store or store[i]["pred"] == "ERR"]
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for o in ex.map(lambda i: _one(mspec, items, i, client), missing):
            store[o["idx"]] = o
    save_store("merged", mspec.cid, store)
    mrows = [store[i] for i in S]
    metas = [items[i][1] for i in S]
    ok = [r for r in mrows if isinstance(r["pred"], dict)]

    def view(key):
        return [{**r, "pred": r["pred"][key]} if isinstance(r["pred"], dict) else {**r, "pred": "?" if key == "classify" else (-1 if key == "score" else {})} for r in mrows]
    cost = M.cost_of(mrows)
    for t in TASKS:
        mt = M.METRICS[t](view(t), metas)
        rows_out.append({"mode": "merged", "task": t, "config_id": mspec.cid, **{k: v for k, v in mt.items() if k in ("acc", "qwk", "acc_os_and_symptom")}, **{k: cost[k] for k in PERF_KEYS}})
    write_csv(CSV / "compose_separate_vs_merged.csv", rows_out)
    print(f"merged 유효 응답 {len(ok)}/{len(mrows)}", flush=True)
    return rows_out


def cache_probe(items, client):
    """같은 시스템 프롬프트로 이슈만 바꿔 연속 호출하며 캐시 읽기 토큰이 늘어나는지 본다(prefix cache 배치 확인)."""
    spec = P.make_spec("classify", P.factor_dict(R=1, F=1, C=0, A=1, M=1))
    from service import context
    rows = []
    for k in range(4):
        r = client.call(spec.system, context.render_user(items[k][0]), schema=spec.schema, task="classify")
        rows.append({"call": k + 1, "in_tok": r.in_tok, "cache_read_tok": r.cache_read_tok, "cache_write_tok": r.cache_write_tok})
        print(rows[-1], flush=True)
    write_csv(CSV / "cache_probe.csv", rows)
    return rows


def sources(items, client):
    """문서별 추천 케이스(eval/candidates.py)를 골든셋 200건 전체에서 평가해 문서별 비교표를 만든다.

    선정이 아니라 비교이므로 스크리닝/홀드아웃을 나누지 않는다. 같은 조합이 여러 문서에 나오면 한 번만 돌리고 결과를 공유한다.
    각 케이스는 같은 과제의 기법 없음 대조군(control)과 짝지어 비교한 차이 구간도 낸다.
    """
    from eval.candidates import RECIPES, SOURCES, recipe_cases
    idx = list(range(len(items)))
    cache, table = {}, []
    for task in TASKS:
        primary = M.PRIMARY[task]
        cases = recipe_cases(task)
        for src, case in cases:
            spec = P.make_spec(task, case["factors"], variant=case.get("variant"))
            key = (task, spec.cid)
            if key not in cache:
                print(f"[{task}] {spec.cid} ({src}) {len(idx)}건", flush=True)
                cache[key] = (spec, ensure(spec, idx, items, client))
        lean_case = RECIPES["control"][task]
        lean_spec, lean_rows = cache[(task, P.make_spec(task, lean_case["factors"], variant=lean_case.get("variant")).cid)]
        lean_vec = [M.item_correct(task, r, items[r["idx"]][1]) for r in lean_rows]
        for src, case in cases:
            spec, rows = cache[(task, P.make_spec(task, case["factors"], variant=case.get("variant")).cid)]
            vec = [M.item_correct(task, r, items[r["idx"]][1]) for r in rows]
            real = [r for r in rows if not items[r["idx"]][1]["synthetic"]]
            full, real_s = summarize(spec, rows, items), summarize(spec, real, items)
            lo, hi = boot_ci(vec)
            dlo, dhi = paired_diff_ci(vec, lean_vec) if src != "control" else (0.0, 0.0)
            table.append({
                "task": task, "source": src, "config_id": spec.cid, "note": case["note"],
                "n": len(rows), "primary_metric": primary, "primary_all": full[primary], "primary_real_only": real_s[primary],
                "item_acc": statistics.mean(vec), "item_acc_ci_lo": lo, "item_acc_ci_hi": hi,
                "diff_vs_lean": statistics.mean(vec) - statistics.mean(lean_vec), "diff_vs_lean_ci_lo": dlo, "diff_vs_lean_ci_hi": dhi,
                **{k: full[k] for k in PERF_KEYS}, "errors": full["errors"],
                "macro_f1": full.get("macro_f1", ""), "acc_symptom": full.get("acc_symptom", ""), "exact": full.get("exact", ""), "mae": full.get("mae", "")})
    write_csv(CSV / "sources_comparison.csv", table)
    print("저장: sources_comparison.csv", flush=True)
    return table


def smoke(items, client):
    """배선 확인: 과제별 조합 2개(가장 단순 / 모든 기법 켬) x 4건."""
    S = list(range(4))
    for task in TASKS:
        for f in (P.factor_dict(), P.factor_dict(R=1, F=1, D=1, P=1, C=1, A=1, M=1)):
            spec = P.make_spec(task, f)
            rows = ensure(spec, S, items, client)
            s = summarize(spec, rows, items)
            print(task, spec.cid, {k: _round(v) for k, v in s.items() if k in ("acc", "qwk", "acc_os_and_symptom", "errors", "calls", "cost_idx", "usd_per_1k", "latency_p50", "latency_p95")}, flush=True)


def v0(items, client):
    """기법을 하나도 쓰지 않은 프롬프트(마크다운도 끔)를 200건 전체에서 잰다. 전수 평가의 참고 수치이며 구조화 출력은 유지한다."""
    out = []
    for task in TASKS:
        spec = P.make_spec(task, P.factor_dict())
        rows = ensure(spec, list(range(len(items))), items, client)
        s = summarize(spec, rows, items)
        out.append(s)
        print(f"[v0:{task}] {spec.cid} {M.PRIMARY[task]}={s[M.PRIMARY[task]]:.4f} 오류 {s['errors']}", flush=True)
    keys = list(dict.fromkeys(k for r in out for k in r))
    write_csv(CSV / "v0_summary.csv", [{k: r.get(k, "") for k in keys} for r in out])


def main(mode, apply=False):
    global OUT, CSV
    if mode == "sources":
        OUT = D.RESULTS / "lit"  # 문서별 케이스는 이미 저장된 응답(results/vscode/lit)을 이어서 쓴다
        CSV = OUT / "csv"
    if mode == "smoke":
        OUT = D.RESULTS / "_smoke"
        CSV = OUT / "csv"
    items = D.load_items()
    S = D.screen_indices(items)
    client = get_client()
    print(f"골든셋 {len(items)}건, 스크리닝 {len(S)}건, 홀드아웃 {len(items) - len(S)}건", flush=True)
    if mode in ("screen", "all"):
        screen(items, S, client)
        analyze_screen(items, S)
    if mode in ("confirm", "all"):
        confirm(items, S, client)
    if mode in ("select", "all"):
        select(items, S, apply)
    if mode == "v0":
        v0(items, client)
    if mode == "compose":
        compose(items, S, client)
    if mode == "cache_probe":
        cache_probe(items, client)
    if mode == "smoke":
        smoke(items, client)
    if mode == "sources":
        sources(items, client)


if __name__ == "__main__":
    MODES = ("v0", "screen", "confirm", "select", "all", "compose", "cache_probe", "smoke", "sources")
    args = [a for a in sys.argv[1:] if a != "--apply"]
    if len(args) > 1 or (args and args[0] not in MODES):
        # 모르는 모드를 전체 평가(all)로 처리하면 대량 호출이 시작되므로 멈춘다.
        sys.exit(f"알 수 없는 인자: {args}. 사용 가능: {', '.join(MODES)}")
    main(args[0] if args else "all", apply="--apply" in sys.argv)
