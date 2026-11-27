"""시스템 프롬프트 언어(한국어 score_feature v4, 영어 v5)의 속도·토큰·비용을 짝지어 잰다.

실행: python -m eval.lang_timing run | report
같은 글을 두 프롬프트로 번갈아, 한 번에 하나씩 부른다(동시 호출 1). 글마다 먼저 부르는 쪽을 바꾼다.
재기 전에 프롬프트마다 한 번씩 불러 캐시를 만든다(그 두 번은 통계에서 뺀다).
글: 검증셋과 경계 글의 기능 요청(저장된 score_feature v4 응답이 있는 글). 분류 출력은 저장된 것을 입력한다.
시간은 헤드리스 호출 하나가 끝날 때까지이며 프로그램 시작 시간이 들어간다.
결과: results/vscode/rules/variance/lang_en/timing.json
"""
import json
import random
import statistics
import sys

from eval import rules_eval as E
from eval.metrics import cost_of
from service import triage_rules as T

TASK = "score_feature"
ARMS = {"ko": "v4", "en": "v5"}
OUT = E.OUT / "variance" / "lang_en" / "timing.json"


def posts():
    out = []
    for gold, folder in ((E.GOLD_VERSION, "responses"), (E.BOUNDARY, "responses_boundary")):
        prompts = {"classify": "v1", "symptom": "v2", "score_defect": "v3", TASK: "v4"}
        stored, cls = E.load_store(TASK, prompts, folder), E.load_store("classify", prompts, folder)
        out += [(r, cls[r["id"]]["data"]) for r in E.load_gold(gold) if r["id"] in stored]
    return out


def one(client, row, upstream, arm):
    r = T.call(TASK, row["title"], row["body"], client, ARMS[arm], upstream={"classify": upstream})
    return {"id": row["id"], "arm": arm, "in_tok": r.in_tok, "out_tok": r.out_tok, "cache_read_tok": r.cache_read_tok,
            "cache_write_tok": r.cache_write_tok, "latency": r.latency, "calls": 1, "pred": "ok", "data": r.data}


def run():
    import llm_config
    client = llm_config.get_client()
    items = posts()
    random.Random(7).shuffle(items)
    warm = [one(client, *items[0], arm) for arm in ARMS]
    rows = []
    OUT.parent.mkdir(parents=True, exist_ok=True)
    for n, (row, upstream) in enumerate(items):
        for arm in (("ko", "en") if n % 2 == 0 else ("en", "ko")):
            rows.append(one(client, row, upstream, arm))
        OUT.write_text(json.dumps({"prompts": ARMS, "model": llm_config.MODEL, "workers": 1, "warmup": warm, "rows": rows},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        if (n + 1) % 8 == 0 or n + 1 == len(items):
            print(f"  {n + 1}/{len(items)}글", flush=True)


def paired_ci(diffs, n=10000, seed=11):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def report():
    saved = json.loads(OUT.read_text(encoding="utf-8"))
    by = {a: {r["id"]: r for r in saved["rows"] if r["arm"] == a} for a in ARMS}
    ids = sorted(by["ko"])
    out = {"n_posts": len(ids), "arms": {}, "diff_en_minus_ko": {}}
    for a in ARMS:
        rows = [by[a][i] for i in ids]
        c = cost_of(rows)
        out["arms"][a] = {k: statistics.mean(r[k] for r in rows) for k in ("in_tok", "out_tok", "cache_read_tok", "cache_write_tok", "latency")}
        out["arms"][a].update(latency_p50=c["latency_p50"], latency_p95=c["latency_p95"], usd_per_1k=c["usd_per_1k"])
    for k in ("in_tok", "out_tok", "latency"):
        d = [by["en"][i][k] - by["ko"][i][k] for i in ids]
        out["diff_en_minus_ko"][k] = {"mean": statistics.mean(d), "ci": paired_ci(d), "en_lower": sum(x < 0 for x in d)}
    (OUT.parent / "timing_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("run", "report"):
        sys.exit("사용법: python -m eval.lang_timing run | report")
    if mode == "run":
        run()
    print(json.dumps(report(), ensure_ascii=False, indent=1))
