"""결함 점수의 체이닝을 풀기 전(순차)과 후(병렬)의 실제 처리 시간. 서비스 함수 triage()를 그대로 실행한다.

실행: python -m eval.chain_timing run | report
  before: classify_v1 -> symptom_v2 -> score_defect_v3 (결함 점수가 증상 출력을 받아 순차)
  after : classify_v1 -> (symptom_v2, score_defect_v1 동시)
검증셋의 정답 결함 글에서 무작위 20건(시드 고정). 글은 한 번에 하나씩 처리하고, 글마다 먼저 실행하는 쪽을 바꾼다.
재기 전에 다른 글 하나를 두 방식으로 실행해 캐시를 만든다(통계에서 뺀다).
wall은 triage() 하나가 끝날 때까지의 실제 시간이다. 헤드리스 프로그램 시작 시간과 재시도가 들어간다.
결과: results/vscode/rules/variance/chain_timing/ (timing.json, timing_summary.json). summary.json은 변동 측정(rules_eval repeat)만 쓰는 이름이다
"""
import json
import random
import statistics as st
import sys
import time

from eval import rules_eval as E
from eval.metrics import cost_of
from service import triage_rules as T

ARMS = {"before": {"classify": "v1", "symptom": "v2", "score_defect": "v3", "score_feature": "v4"},
        "after": {"classify": "v1", "symptom": "v2", "score_defect": "v1", "score_feature": "v4"}}
N = 20
SEED = 31
OUT = E.OUT / "variance" / "chain_timing"


def posts():
    rows = [r for r in E.load_gold() if r["labels"]["type"] == "결함"]
    random.Random(SEED).shuffle(rows)
    return rows[N], rows[:N]  # 캐시 준비용 한 건, 측정 20건


def one(client, row, arm):
    start = time.perf_counter()
    out = T.triage(row["title"], row["body"], client=client, versions=ARMS[arm])
    wall = time.perf_counter() - start
    calls = {t: {"latency": r.latency, "in_tok": r.in_tok, "out_tok": r.out_tok, "cache_read_tok": r.cache_read_tok,
                 "cache_write_tok": r.cache_write_tok} for t, r in out["calls"].items()}
    return {"id": row["id"], "arm": arm, "wall": wall, "calls": calls, "type": out["type"], "symptoms": out["symptoms"],
            "items": out["items"], "score": out["score"]}


def run():
    import llm_config
    client = llm_config.get_client()
    warm_row, items = posts()
    OUT.mkdir(parents=True, exist_ok=True)
    warm = [one(client, warm_row, arm) for arm in ARMS]
    rows = []
    for n, row in enumerate(items):
        for arm in (("before", "after") if n % 2 == 0 else ("after", "before")):
            rows.append(one(client, row, arm))
        (OUT / "timing.json").write_text(json.dumps({"arms": ARMS, "model": llm_config.MODEL, "seed": SEED, "warmup": warm, "rows": rows},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
        if (n + 1) % 5 == 0:
            print(f"  {n + 1}/{N}글", flush=True)


def paired_ci(diffs, n=10000, seed=11):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def report():
    saved = json.loads((OUT / "timing.json").read_text(encoding="utf-8"))
    by = {a: {r["id"]: r for r in saved["rows"] if r["arm"] == a} for a in ARMS}
    ids = sorted(by["before"])
    gold = {r["id"]: r for r in E.load_gold()}
    defect = [i for i in ids if all(by[a][i]["type"] == "결함" for a in ARMS)]
    out = {"n_posts": len(ids), "both_routed_as_defect": len(defect), "calls": sum(len(r["calls"]) for r in saved["rows"]), "arms": {}}
    for a in ARMS:
        rows = [by[a][i] for i in ids]
        walls = sorted(r["wall"] for r in rows)
        flow = [{"pred": "ok", "latency": r["wall"], "calls": len(r["calls"]),
                 **{k: sum(c[k] for c in r["calls"].values()) for k in ("in_tok", "out_tok", "cache_read_tok")}} for r in rows]
        c = cost_of(flow)
        out["arms"][a] = {
            "wall_mean": st.mean(walls), "wall_p50": st.median(walls), "wall_p95": c["latency_p95"], "wall_max": walls[-1],
            "within_10s": sum(w <= 10 for w in walls),
            "in_tok": c["in_tok"], "out_tok": c["out_tok"], "cache_read_tok": c["cache_read_tok"], "usd_per_1k": c["usd_per_1k"],
            "per_call_latency_mean": {t: st.mean(r["calls"][t]["latency"] for r in rows if t in r["calls"]) for t in ("classify", "symptom", "score_defect")},
            "symptoms_exact": sum(set(by[a][i]["symptoms"]) == set(gold[i]["labels"]["symptoms"]) for i in ids),
            "defect_items_exact": sum(by[a][i]["items"] == gold[i]["labels"]["items"] for i in ids),
            "score_exact": sum(by[a][i]["score"] == gold[i]["score"] for i in ids),
        }
    diffs = [by["after"][i]["wall"] - by["before"][i]["wall"] for i in ids]
    out["wall_diff_after_minus_before"] = {"mean": st.mean(diffs), "median": st.median(diffs), "ci": paired_ci(diffs),
                                           "after_faster": sum(d < 0 for d in diffs)}
    out["per_post"] = [{"id": i, "before": by["before"][i]["wall"], "after": by["after"][i]["wall"]} for i in ids]
    (OUT / "timing_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("run", "report"):
        sys.exit("사용법: python -m eval.chain_timing run | report")
    if mode == "run":
        run()
    result = report()
    print(json.dumps({k: v for k, v in result.items() if k != "per_post"}, ensure_ascii=False, indent=1))
    for p in result["per_post"]:
        print(f"  {p['id']} 풀기 전 {p['before']:5.1f}s  푼 후 {p['after']:5.1f}s  차이 {p['after'] - p['before']:+5.1f}s")
