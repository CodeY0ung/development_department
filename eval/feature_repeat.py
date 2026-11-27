"""기능 점수의 실행 변동과 3번 다수결. score_feature의 버전마다(v1 체이닝 없음, v2·v3 체이닝) 같은 글에 두 번씩 더 부른다.

실행: python -m eval.feature_repeat run      (저장된 응답은 다시 부르지 않는다)
      python -m eval.feature_repeat report   (호출 없음)
앞 단계(분류) 응답은 저장된 것을 그대로 쓴다. 그래서 재는 것은 기능 점수 호출의 변동뿐이다.
표본 1은 처음 평가 때의 응답, 표본 2·3은 이 실행의 응답이다. 정답은 지금의 검증셋과 경계 글이다.
결과: results/vscode/rules/variance/feature_repeat/ (rep2, rep3의 응답과 result.json)
"""
import json
import shutil
import sys

from eval import rules_eval as E
from service import triage_rules as T

TASK = "score_feature"
BASE = {"classify": "v1", "symptom": "v2", "score_defect": "v3"}
VERSIONS = {v: {**BASE, TASK: v} for v in ("v1", "v2", "v3", "v4", "v5", "v6", "v7")}  # 표본 1은 평가 실행의 응답이 있어야 한다
SETS = {"validation": (E.GOLD_VERSION, "responses"), "boundary": (E.BOUNDARY, "responses_boundary")}
REPEATS = ("rep2", "rep3")
OUT = E.OUT / "variance" / "feature_repeat"


def folder(rep, name):
    return f"variance/feature_repeat/{rep}/{name}"


def items_of(name, ver):
    """처음 평가에서 이 버전을 부른 글과 같은 글."""
    version, source = SETS[name]
    original = E.load_store(TASK, VERSIONS[ver], source)
    return [r for r in E.load_gold(version) if r["id"] in original]


def run():
    import llm_config
    client = llm_config.get_client()
    for rep in REPEATS:
        for name, (_, source) in SETS.items():
            target = E.OUT / folder(rep, name)
            target.mkdir(parents=True, exist_ok=True)
            upstream = E.response_path("classify", VERSIONS["v2"], source)
            shutil.copyfile(upstream, target / upstream.name)  # v2가 받는 입력을 처음과 같게 둔다
            for ver, prompts in VERSIONS.items():
                print(f"== {rep} {name} {ver}", flush=True)
                E.run_task(TASK, prompts, items_of(name, ver), client, folder(rep, name))


def samples(name, ver):
    source = SETS[name][1]
    return [E.load_store(TASK, VERSIONS[ver], f) for f in [source] + [folder(rep, name) for rep in REPEATS]]


def majority(values):
    """값(항목 -> bool) 셋의 항목별 다수결."""
    return {k: sum(v[k] for v in values) * 2 > len(values) for k in values[0]}


def report():
    out = {"gold_versions": {k: v[0] for k, v in SETS.items()}, "sets": {}}
    for name, (version, _) in SETS.items():
        rows = [r for r in E.load_gold(version) if r["labels"]["type"] == "기능 요청"]
        block = {"n": len(rows), "versions": {}}
        for ver in VERSIONS:
            stores = samples(name, ver)
            assert all(E.ok(s, r["id"]) for s in stores for r in rows), (name, ver)
            preds = {r["id"]: [E.pred_items(s, r["id"], TASK) for s in stores] for r in rows}
            score_ok = lambda r, p: T.compute_score("기능 요청", p) == r["score"]  # noqa: E731
            calls = [s[r["id"]] for s in stores[1:] for r in rows]
            block["versions"][ver] = {
                "items_exact_by_sample": [sum(preds[r["id"]][i] == r["labels"]["items"] for r in rows) for i in range(3)],
                "score_by_sample": [sum(score_ok(r, preds[r["id"]][i]) for r in rows) for i in range(3)],
                "items_exact_majority": sum(majority(preds[r["id"]]) == r["labels"]["items"] for r in rows),
                "score_majority": sum(score_ok(r, majority(preds[r["id"]])) for r in rows),
                "wrong_samples_by_post": {r["id"]: n for r in rows
                                          if (n := sum(p != r["labels"]["items"] for p in preds[r["id"]]))},
                "posts_with_varying_answer": [r["id"] for r in rows if any(p != preds[r["id"]][0] for p in preds[r["id"]])],
                "new_call_errors": sum(c["pred"] == "ERR" for c in calls),
            }
        out["sets"][name] = block
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("run", "report"):
        sys.exit("사용법: python -m eval.feature_repeat run | report")
    if mode == "run":
        run()
    print(json.dumps(report(), ensure_ascii=False, indent=1))
