"""버전을 하나씩 쌓는 평가. v0(기법 없음)를 기준으로 새 버전을 200건에서 재고 짝지어 비교한다.

실행: python -m eval.ladder run v1 --note "변경 내용"    (저장된 응답은 다시 호출하지 않는다)
      python -m eval.ladder report v1                   (저장된 응답으로 비교만 다시 계산)
      python -m eval.ladder run v0repeat --note "..."   (v0를 같은 조건으로 한 번 더 실행해 반복 실행 변동을 잰다)
v1 = 과제 간 체이닝(분류 -> 추출 -> 점수). 분류는 v0와 같아서 v0 응답을 그대로 쓴다.
속도를 v0와 비교할 수 있게 동시 실행 수를 v0 실행과 같은 8로 고정한다. 오류가 20%를 넘으면 중단한다.
결과: results/vscode/ladder/{task}_{ver}.json, experiments.csv(날짜·변경 내용·지표 누적), {ver}_summary.json
"""
import csv
import datetime
import hashlib
import json
import random
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval import data as D  # noqa: E402
from eval import metrics as M  # noqa: E402
from llm_config import get_client  # noqa: E402
from service import chain  # noqa: E402
from service import prompts as P  # noqa: E402
from service.tasks import run_task  # noqa: E402

OUT = D.RESULTS / "ladder"
V0_DIR = D.RESULTS / "v1"  # v0 응답이 저장된 곳(폴더 이름은 전체 조합 평가의 v1이다)
V0_ID = "R0F0D0P0C0A0M0"
VERSIONS = ["v1", "v0repeat", "guide", "v2", "v3", "v3repeat", "v4", "v5", "v6"]
REUSED = {"v1": {"classify"}}  # v0 응답을 그대로 쓰는 단계
WORKERS = 8
CHUNK = 40
MAX_ERROR_RATE = 0.2
N = 200


def v0_rows(task):
    st = {r["idx"]: r for r in json.loads((V0_DIR / f"{task}_{V0_ID}.json").read_text(encoding="utf-8"))["rows"]}
    return [st[i] for i in range(N)]


def _path(task, ver):
    return OUT / f"{task}_{ver}.json"


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_rows(task, ver):
    if task in REUSED.get(ver, ()):
        return v0_rows(task)  # v1의 분류는 v0와 같다
    st = {r["idx"]: r for r in json.loads(_path(task, ver).read_text(encoding="utf-8"))["rows"]}
    return [st[i] for i in range(N)]


def run_stage(task, ver, items, client):
    repeat = ver == "v0repeat"  # 반복 실행은 v0 프롬프트를 앞 단계 입력 없이 그대로 쓴다
    if ver in ("guide", "v2", "v3", "v3repeat", "v4", "v5", "v6"):  # v3repeat는 v3 프롬프트 그대로 처음부터 다시 실행한다
        spec = {"guide": chain.spec_guide, "v2": chain.spec_v2, "v3": chain.spec_v3, "v3repeat": chain.spec_v3, "v4": chain.spec_v4, "v5": chain.spec_v5, "v6": chain.spec_v6}[ver](task)
    else:
        spec = chain.spec_v0(task) if repeat else chain.spec_v1(task)
    no_up = repeat or task not in chain.UPSTREAM  # 분류는 첫 단계라 앞 단계가 없다
    upstream_task = None if no_up else chain.UPSTREAM[task]
    prev = [{"pred": None}] * N if no_up else load_rows(upstream_task, ver)
    path, sha = _path(task, ver), _sha(spec.system)
    store = {}
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["system_sha"] != sha:
            sys.exit(f"{path.name}: 저장된 응답과 시스템 프롬프트가 다릅니다. 프롬프트를 바꿨으면 새 버전을 만드세요.")
        store = {r["idx"]: r for r in saved["rows"]}

    def fresh(i):
        return i in store and store[i]["pred"] != "ERR" and store[i]["upstream"] == prev[i]["pred"]

    def one(i):
        base = {"idx": i, "id": items[i][1]["id"], "upstream": prev[i]["pred"], "workers": WORKERS, "met": None}
        fail = {**base, "pred": "ERR", "in_tok": 0, "out_tok": 0, "cache_read_tok": 0, "latency": 0.0, "calls": 0}
        if prev[i]["pred"] == "ERR":
            return {**fail, "error": "앞 단계 실패"}
        try:
            r = run_task(spec, items[i][0], client, extras=None if repeat else chain.upstream_extras(task, prev[i]["pred"]))
        except Exception as e:  # noqa: BLE001
            return {**fail, "error": f"{type(e).__name__}: {e}"}
        return {**base, "pred": r.pred, "in_tok": r.in_tok, "out_tok": r.out_tok, "cache_read_tok": r.cache_read_tok,
                "latency": r.latency, "calls": r.calls, "met": r.met}

    todo = [i for i in range(N) if not fresh(i)]
    print(f"[{task} {ver}] 새 호출 {len(todo)}건", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for a in range(0, len(todo), CHUNK):
        part = todo[a:a + CHUNK]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            outs = list(ex.map(one, part))
        for o in outs:
            store[o["idx"]] = o
        path.write_text(json.dumps({"task": task, "version": ver, "system": spec.system, "system_sha": sha,
                                    "upstream_task": upstream_task, "workers": WORKERS,
                                    "rows": [store[i] for i in sorted(store)]}, ensure_ascii=False, indent=1), encoding="utf-8")
        bad = [o for o in outs if o["pred"] == "ERR"]
        print(f"  {min(a + CHUNK, len(todo))}/{len(todo)} 완료, 이번 묶음 오류 {len(bad)}건", flush=True)
        if len(bad) > MAX_ERROR_RATE * len(outs):
            sys.exit(f"오류가 {MAX_ERROR_RATE:.0%}를 넘어 중단합니다. 첫 오류: {bad[0].get('error')}")


def _clean(d):
    return {k: (None if isinstance(v, float) and v != v else v) for k, v in d.items()}


def paired_ci(task, key, a_rows, b_rows, metas, n=2000, seed=11):
    """같은 문항을 함께 다시 뽑아 지표 차이(b - a)의 95% 구간을 낸다."""
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        idx = rng.choices(range(len(metas)), k=len(metas))
        ms = [metas[i] for i in idx]
        diffs.append(M.METRICS[task]([b_rows[i] for i in idx], ms)[key] - M.METRICS[task]([a_rows[i] for i in idx], ms)[key])
    diffs.sort()
    return [diffs[int(0.025 * n)], diffs[int(0.975 * n)]]


def chain_totals(per_task_rows):
    """문항마다 세 단계의 토큰과 시간을 더한 전체 흐름의 비용·속도."""
    rows = []
    for i in range(N):
        parts = [per_task_rows[t][i] for t in chain.STAGES]
        rows.append({"pred": "ERR" if any(p["pred"] == "ERR" for p in parts) else "ok",
                     **{k: sum(p[k] for p in parts) for k in ("in_tok", "out_tok", "cache_read_tok", "latency", "calls")}})
    return M.cost_of(rows)


def report(ver, items):
    metas = [m for _, m in items]
    out = {"version": ver, "gold_version": D.GOLD_VERSION, "speed_cap_p95_sec": M.SPEED_CAP_P95_SEC, "tasks": {}}
    base = {t: v0_rows(t) for t in chain.STAGES}
    new = {t: load_rows(t, ver) for t in chain.STAGES}
    for task in chain.STAGES:
        a, b, key = base[task], new[task], M.PRIMARY[task]
        ma, mb = _clean(M.METRICS[task](a, metas)), _clean(M.METRICS[task](b, metas))
        va = [M.item_correct(task, r, m) for r, m in zip(a, metas)]
        vb = [M.item_correct(task, r, m) for r, m in zip(b, metas)]
        real = [i for i, m in enumerate(metas) if not m["synthetic"]]
        rm = [metas[i] for i in real]
        out["tasks"][task] = {
            "primary": key, "reused_v0": task in REUSED.get(ver, ()),
            "v0": ma, "new": mb,
            "v0_real": _clean(M.METRICS[task]([a[i] for i in real], rm)), "new_real": _clean(M.METRICS[task]([b[i] for i in real], rm)),
            "diff": mb[key] - ma[key], "diff_ci": [0.0, 0.0] if task in REUSED.get(ver, ()) else paired_ci(task, key, a, b, metas),
            "fixed": [i for i in range(N) if vb[i] and not va[i]], "broken": [i for i in range(N) if va[i] and not vb[i]],
            "changed_pred": sum(a[i]["pred"] != b[i]["pred"] for i in range(N)),
            "errors": sum(r["pred"] == "ERR" for r in b),
            "cost_v0": M.cost_of(a), "cost_new": M.cost_of(b),
        }
    parallel = [{**base["classify"][i], "pred": "ok",
                 **{k: sum(base[t][i][k] for t in chain.STAGES) for k in ("in_tok", "out_tok", "cache_read_tok", "calls")},
                 "latency": max(base[t][i]["latency"] for t in chain.STAGES)} for i in range(N)]
    out["flow_v0_parallel_estimate"] = M.cost_of(parallel)  # v0 세 호출을 병렬로 돌렸다고 가정한 추정(실제 병렬 실행 측정 아님)
    if ver == "v0repeat":  # 병렬 구조이므로 첫 실행과 같은 방식(가장 긴 시간)으로 추정한다
        out["flow_new"] = M.cost_of([{"pred": "ok", **{k: sum(new[t][i][k] for t in chain.STAGES) for k in ("in_tok", "out_tok", "cache_read_tok", "calls")},
                                      "latency": max(new[t][i]["latency"] for t in chain.STAGES)} for i in range(N)])
    else:
        out["flow_new"] = chain_totals(new)
    out["speed_cap_met"] = out["flow_new"]["latency_p95"] <= M.SPEED_CAP_P95_SEC
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{ver}_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def append_log(ver, note, s):
    """실험마다 날짜·변경 내용·지표를 한 줄씩 누적한다(덮어쓰지 않는다)."""
    now = datetime.datetime.now().isoformat(timespec="seconds")
    rows = []
    for task, t in s["tasks"].items():
        c, m = t["cost_new"], t["new"]
        rows.append({"date": now, "version": ver, "gold": s["gold_version"], "task": task, "change": note, "primary": t["primary"], "value": m[t["primary"]],
                     "v0_value": t["v0"][t["primary"]], "diff": t["diff"], "ci_lo": t["diff_ci"][0], "ci_hi": t["diff_ci"][1],
                     "accuracy": m.get("acc", m.get("exact", m.get("acc_os_and_symptom"))), "macro_f1": m.get("macro_f1", m.get("macro_f1_symptom", "")),
                     "usd_per_1k": c["usd_per_1k"], "cost_idx": c["cost_idx"], "latency_p50": c["latency_p50"], "latency_p95": c["latency_p95"],
                     "flow_usd_per_1k": s["flow_new"]["usd_per_1k"], "flow_p50": s["flow_new"]["latency_p50"], "flow_p95": s["flow_new"]["latency_p95"],
                     "fixed": len(t["fixed"]), "broken": len(t["broken"]), "errors": t["errors"]})
    path = OUT / "experiments.csv"
    is_new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8-sig" if is_new else "utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        if is_new:
            w.writeheader()
        w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)


def show(s):
    for task, t in s["tasks"].items():
        c = t["cost_new"]
        print(f"[{task}] {t['primary']} {t['v0'][t['primary']]:.3f} -> {t['new'][t['primary']]:.3f} "
              f"차이 {t['diff']:+.3f} [{t['diff_ci'][0]:+.3f}, {t['diff_ci'][1]:+.3f}] 고침 {len(t['fixed'])} 새오답 {len(t['broken'])} 오류 {t['errors']} | "
              f"${c['usd_per_1k']:.3f}/1k p50 {c['latency_p50']:.1f}s p95 {c['latency_p95']:.1f}s")
    for name, key in ((f"전체 흐름({s['version']})", "flow_new"), ("v0 병렬 추정", "flow_v0_parallel_estimate")):
        c = s[key]
        print(f"{name}: ${c['usd_per_1k']:.3f}/1k p50 {c['latency_p50']:.1f}s p95 {c['latency_p95']:.1f}s 호출 {c['calls']}")
    print(f"속도 상한 p95 {s['speed_cap_p95_sec']}초: {'충족' if s['speed_cap_met'] else '초과'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    note = None
    if "--note" in args:
        k = args.index("--note")
        note = args[k + 1] if k + 1 < len(args) else None
        args = args[:k] + args[k + 2:]
    if args == ["sync"]:
        # 저장된 모든 버전의 결과를 게시판에 다시 올린다(호출 없음)
        from service import board_sync
        print("게시판 반영 줄 수:", board_sync.sync_all(), flush=True)
        sys.exit(0)
    if len(args) != 2 or args[0] not in ("run", "report") or args[1] not in VERSIONS or (args[0] == "run" and not note):
        sys.exit('사용법: python -m eval.ladder run v1 --note "변경 내용" | python -m eval.ladder report v1 | python -m eval.ladder sync')
    mode, ver = args
    items = D.load_items()
    assert len(items) == N
    if mode == "run":
        client = get_client()
        for task in [t for t in chain.STAGES if t not in REUSED.get(ver, ())]:
            run_stage(task, ver, items, client)
    summary = report(ver, items)
    if mode == "run":
        append_log(ver, note, summary)
    show(summary)
    # 게시판 자동 반영: 평가 결과가 바뀔 때마다 골든셋 글의 평가 결과를 함께 갱신한다
    from service import board_sync
    print("게시판 반영 줄 수:", board_sync.sync_version(ver), flush=True)
