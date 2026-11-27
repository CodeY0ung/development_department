"""새 기능 요청 경계 글(boundary_feature_v2: v1의 글, 점수 지침 v5의 정답)에서 score_feature v2와 v3를 세 번씩 잰다. 기능 점수만 잰다.

실행: python -m eval.feature_new run | report
v3를 확정한 뒤에 만든 글이다. 합성 글이고 정답은 Sonnet 판정자 두 명의 일치이며 사람이 확인하지 않았다.
분류(classify_v1)는 글마다 한 번만 부르고 그 출력을 모든 표본의 앞 단계 입력으로 쓴다.
구간은 글을 다시 뽑을 때의 흔들림(글마다 표본 3개의 정답 비율을 짝지어 부트스트랩)만 반영한다.
결과: results/vscode/rules/variance/feature_new/ (rep1~3의 응답과 result.json)
"""
import json
import random
import shutil
import sys

from eval import feature_repeat as F
from eval import rules_eval as E
from service import triage_rules as T

TASK = F.TASK
GOLD = "boundary_feature_v2"
VERSIONS = {v: F.VERSIONS[v] for v in ("v2", "v3", "v4", "v5", "v6", "v7")}
REPS = ("rep1", "rep2", "rep3")
OUT = E.OUT / "variance" / "feature_new"
# 소유자 판정 12건: 처음 보는 글이 아니다(규칙을 이 글에서 만들었다). 같은 방식으로 잰다.
OWNER_GOLD = "boundary_feature_owner_v2"
OWNER_VERSIONS = ("v3", "v4", "v5", "v6", "v7")


def run_owner():
    import llm_config
    client = llm_config.get_client()
    gold = E.load_gold(OWNER_GOLD)
    first = "variance/feature_owner/rep1"
    source = E.response_path("classify", F.VERSIONS["v4"], first)
    for rep in REPS:
        target = f"variance/feature_owner/{rep}"
        (E.OUT / target).mkdir(parents=True, exist_ok=True)
        if rep != "rep1":
            shutil.copyfile(source, E.response_path("classify", F.VERSIONS["v4"], target))
        for ver in OWNER_VERSIONS:
            print(f"== 소유자 {rep} {ver}", flush=True)
            E.run_task(TASK, F.VERSIONS[ver], gold, client, target)


def folder(rep):
    return f"variance/feature_new/{rep}"


def run():
    import llm_config
    client = llm_config.get_client()
    gold = E.load_gold(GOLD)
    E.run_task("classify", VERSIONS["v3"], gold, client, folder("rep1"))
    source = E.response_path("classify", VERSIONS["v3"], folder("rep1"))
    for rep in REPS:
        (E.OUT / folder(rep)).mkdir(parents=True, exist_ok=True)
        if rep != "rep1":
            shutil.copyfile(source, E.response_path("classify", VERSIONS["v3"], folder(rep)))
        for ver, prompts in VERSIONS.items():
            print(f"== {rep} {ver}", flush=True)
            E.run_task(TASK, prompts, gold, client, folder(rep))


def paired_ci(a, b, n=10000, seed=11):
    """글마다 (b의 정답 비율 - a의 정답 비율)을 다시 뽑아 평균 차이(글 수 단위가 아니라 비율)의 95% 구간을 낸다."""
    rng = random.Random(seed)
    diffs = [y - x for x, y in zip(a, b)]
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def report():
    gold = E.load_gold(GOLD)
    cls = E.load_store("classify", VERSIONS["v3"], folder("rep1"))
    out = {"gold": GOLD, "n": len(gold), "versions": {},
           "classified_as_feature": sum(E.pred_type(cls, r["id"]) == "기능 요청" for r in gold)}
    rates = {}
    for ver, prompts in VERSIONS.items():
        stores = [E.load_store(TASK, prompts, folder(rep)) for rep in REPS]
        assert all(E.ok(s, r["id"]) for s in stores for r in gold), ver
        preds = {r["id"]: [E.pred_items(s, r["id"], TASK) for s in stores] for r in gold}
        score_ok = lambda r, p: T.compute_score("기능 요청", p) == r["score"]  # noqa: E731
        flips = {name: {"over": 0, "miss": 0} for name in T.ITEM_NAMES[TASK].values()}
        for r in gold:
            for p in preds[r["id"]]:
                for name, g in r["labels"]["items"].items():
                    if p[name] != g:
                        flips[name]["over" if p[name] else "miss"] += 1
        wrong = {r["id"]: n for r in gold if (n := sum(p != r["labels"]["items"] for p in preds[r["id"]]))}
        calls = [s[r["id"]] for s in stores for r in gold]
        rates[ver] = [sum(p == r["labels"]["items"] for p in preds[r["id"]]) / 3 for r in gold]
        out["versions"][ver] = {
            "items_exact_by_sample": [sum(preds[r["id"]][i] == r["labels"]["items"] for r in gold) for i in range(3)],
            "score_by_sample": [sum(score_ok(r, preds[r["id"]][i]) for r in gold) for i in range(3)],
            "item_errors": flips, "wrong_samples_by_post": wrong,
            "wrong_samples_by_category": {c: sum(n for i, n in wrong.items() if next(r for r in gold if r["id"] == i)["category"] == c)
                                          for c in sorted({r["category"] for r in gold})},
            "cost_speed": E.cost_of(calls) if hasattr(E, "cost_of") else None,
        }
    out["items_exact_rate"] = {v: sum(x) / len(x) for v, x in rates.items()}
    out["diff_v3_minus_v2"] = out["items_exact_rate"]["v3"] - out["items_exact_rate"]["v2"]
    out["diff_ci"] = paired_ci(rates["v2"], rates["v3"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("run", "report"):
        sys.exit("사용법: python -m eval.feature_new run | report")
    if mode == "run":
        run()
        run_owner()
    print(json.dumps(report(), ensure_ascii=False))
