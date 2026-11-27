"""증상 추출의 두 버전을 표본 3개씩 비교한다. 표본 1은 평가 실행의 저장 응답, 표본 2·3은 이 실행의 응답이다.

실행: python -m eval.symptom_repeat run v2 v3     (저장된 응답은 다시 부르지 않는다)
      python -m eval.symptom_repeat report v2 v3  (호출 없음)
글: 검증셋과 경계 글에서 표본 1이 부른 글. 앞 단계(classify) 응답은 저장된 것을 그대로 입력한다.
지표: 정답 결함 글의 증상 목록 완전 일치. 구간은 글마다 표본 3개의 정답 비율을 짝지어 다시 뽑은 것이다(글의 흔들림만).
결과: results/vscode/rules/variance/symptom_repeat/ (rep2, rep3의 응답과 result_<기준>_<새 버전>.json)
"""
import json
import random
import shutil
import sys

from eval import rules_eval as E
from service import triage_rules as T

TASK = "symptom"
BASE = {"classify": "v1", "score_defect": "v1", "score_feature": "v4"}
SETS = {"validation": ("responses", lambda: E.GOLD_VERSION), "boundary": ("responses_boundary", lambda: E.BOUNDARY)}
REPEATS = ("rep2", "rep3")
OUT = E.OUT / "variance" / "symptom_repeat"


def prompts(ver):
    return {**BASE, TASK: ver}


def folder(rep, name):
    return f"variance/symptom_repeat/{rep}/{name}"


def items_of(name, ver):
    source, gold = SETS[name]
    original = E.load_store(TASK, prompts(ver), source)
    return [r for r in E.load_gold(gold()) if r["id"] in original]


def run(versions):
    import llm_config
    client = llm_config.get_client()
    for rep in REPEATS:
        for name, (source, _) in SETS.items():
            target = E.OUT / folder(rep, name)
            target.mkdir(parents=True, exist_ok=True)
            upstream = E.response_path("classify", prompts(versions[0]), source)
            shutil.copyfile(upstream, target / upstream.name)
            for ver in versions:
                print(f"== {rep} {name} {ver}", flush=True)
                E.run_task(TASK, prompts(ver), items_of(name, ver), client, folder(rep, name))


def boot(diffs, n=10000, seed=11):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def report(versions):
    base, new = versions
    out = {"versions": versions, "sets": {}}
    pooled = []
    for name, (source, gold) in SETS.items():
        rows = [r for r in E.load_gold(gold()) if r["labels"]["type"] == "결함"]
        block, rate = {"gold": gold(), "n": len(rows)}, {}
        for ver in versions:
            stores = [E.load_store(TASK, prompts(ver), f) for f in [source] + [folder(rep, name) for rep in REPEATS]]
            assert all(E.ok(s, r["id"]) for s in stores for r in rows), (name, ver)
            preds = {r["id"]: [set(E.pred_symptoms(s, r["id"])) for s in stores] for r in rows}
            gold_set = {r["id"]: set(r["labels"]["symptoms"]) for r in rows}
            calls = [s[r["id"]] for s in stores for r in rows]
            extra = sum(len(p - gold_set[i]) > 0 for i in preds for p in preds[i])
            missing = sum(len(gold_set[i] - p) > 0 for i in preds for p in preds[i])
            multi = [r["id"] for r in rows if len(gold_set[r["id"]]) > 1]
            block[ver] = {"exact_by_sample": [sum(preds[r["id"]][k] == gold_set[r["id"]] for r in rows) for k in range(3)],
                          "samples_with_extra": extra, "samples_with_missing": missing,
                          "multi_exact": sum(p == gold_set[i] for i in multi for p in preds[i]), "multi_total": 3 * len(multi),
                          "wrong_samples_by_post": {i: c for i in preds if (c := sum(p != gold_set[i] for p in preds[i]))},
                          "in_tok": sum(c["in_tok"] for c in calls) / len(calls), "out_tok": sum(c["out_tok"] for c in calls) / len(calls)}
            rate[ver] = [sum(p == gold_set[r["id"]] for p in preds[r["id"]]) / 3 for r in rows]
        diffs = [b - a for a, b in zip(rate[base], rate[new])]
        pooled += diffs
        block["diff"], block["ci"] = sum(diffs) / len(diffs), boot(diffs)
        out["sets"][name] = block
    out["pooled"] = {"posts": len(pooled), "diff": sum(pooled) / len(pooled), "ci": boot(pooled)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"result_{base}_{new}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 4 or sys.argv[1] not in ("run", "report"):
        sys.exit("사용법: python -m eval.symptom_repeat run|report <기준 버전> <새 버전>")
    mode, versions = sys.argv[1], sys.argv[2:]
    if mode == "run":
        run(versions)
    print(json.dumps(report(versions), ensure_ascii=False, indent=1))
