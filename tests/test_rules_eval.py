"""새 기준 평가의 지표 검사. 정답을 그대로 응답으로 넣으면 모든 지표가 1이어야 한다. LLM을 부르지 않는다."""
import json

from eval import rules_eval as E
from service import triage_rules as T


def perfect_stores(gold):
    stores = {t: {} for t in T.TASKS}
    base = {"pred": "ok", "in_tok": 100, "out_tok": 10, "cache_read_tok": 50, "cache_write_tok": 40, "calls": 1}
    for r in gold:
        lab, i = r["labels"], r["id"]
        stores["classify"][i] = {**base, "latency": 2.0, "data": {
            "type": lab["type"], "type_evidence": "", "accessibility": "접근성" in lab["tags"], "accessibility_evidence": "",
            "security": "보안" in lab["tags"], "security_evidence": ""}}
        if lab["type"] == "결함":
            stores["symptom"][i] = {**base, "latency": 3.0, "data": {"symptoms": [{"label": s, "evidence": ""} for s in lab["symptoms"]]}}
        task = T.SCORE_TASK.get(lab["type"])
        if task:
            stores[task][i] = {**base, "latency": 5.0, "data": {k: {"met": lab["items"][n]} for k, n in T.ITEM_NAMES[task].items()}}
    return stores


def test_perfect_answers_score_one():
    gold = E.load_gold("validation_v3")
    stores = perfect_stores(gold)
    defects = [r for r in gold if r["labels"]["type"] == "결함"]
    assert E.classify_metrics(gold, stores["classify"])["type_and_tags_exact"]["value"] == 1
    y = E.symptom_metrics(defects, {r["id"]: E.pred_symptoms(stores["symptom"], r["id"]) for r in defects})
    assert y["exact_set"]["value"] == 1 and y["exact_multi"]["n"] == 13 and y["micro"]["fp"] == 0
    assert E.score_metrics("score_defect", defects, stores["score_defect"])["score_accuracy"]["value"] == 1
    flow = E.flow_metrics(gold, stores)
    assert flow["whole_issue_exact"]["value"] == 1 and flow["stability_tag"]["fn"] == 0
    assert E.errors_of(gold, stores) == []
    speed = E.cost_speed(gold, stores)["flow"]
    assert speed["latency_p95"] == 7.0 and speed["n"] == 100  # 분류 2초 + 동시 호출 중 긴 쪽 5초


def test_wrong_type_breaks_the_flow_but_not_the_gold_routed_tasks():
    gold = E.load_gold()
    stores = perfect_stores(gold)
    first = next(r for r in gold if r["labels"]["type"] == "결함")
    stores["classify"][first["id"]]["data"]["type"] = "질문·도움"
    flow = E.flow_metrics(gold, stores)
    assert flow["whole_issue_exact"]["k"] == 99 and flow["score_accuracy_scored"]["k"] == flow["score_accuracy_scored"]["n"] - 1
    defects = [r for r in gold if r["labels"]["type"] == "결함"]
    assert E.score_metrics("score_defect", defects, stores["score_defect"])["items_exact"]["value"] == 1


def test_prf_and_wilson_edges():
    assert E.prf([])["precision"] is None and E.wilson(0, 0) == [0.0, 0.0]
    low, high = E.wilson(10, 10)
    assert 0.7 < low < 0.75 and high > 0.999


def test_each_task_version_changes_on_its_own():
    base = dict(T.CURRENT)
    assert E.combination(base, []) == base
    for task in T.TASKS:
        assert (T.PROMPT_DIR / f"{task}_{T.CURRENT[task]}.py").exists()
    for bad in (["classify=v999"], ["nope=v0"], ["classify=1"]):
        try:
            E.combination(base, bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_recorded_responses_match_their_prompt_files():
    for run in E.runs():
        prompts = E.read_run(run)["prompts"]
        for task, ver in prompts.items():
            saved = json.loads(E.response_path(task, prompts).read_text(encoding="utf-8"))
            assert saved["prompt_sha"] == E.sha(T.load(task, ver)), (run, task, ver)


def test_compare_counts_fixed_and_broken_posts():
    gold = E.load_gold()
    before, after = perfect_stores(gold), perfect_stores(gold)
    defects = [r["id"] for r in gold if r["labels"]["type"] == "결함"]
    for i in defects[:6]:  # 앞 실행은 6건을 틀렸고
        before["score_defect"][i]["data"]["repro_steps"]["met"] ^= True
    after["score_defect"][defects[10]]["data"]["environment"]["met"] ^= True  # 새 실행은 1건을 새로 틀렸다
    c = E.compare(gold, before, after)
    assert c["score_defect"]["fixed"] == defects[:6] and c["score_defect"]["broken"] == [defects[10]]
    assert c["score_defect:재현 절차"]["broken"] == [] and c["symptom"]["fixed"] == []
    assert E.exact_p(6, 0) == 0.03125 and E.exact_p(4, 0) == 0.125 and E.exact_p(0, 0) == 1.0


def test_recorded_params_match_current_settings():
    for run in E.runs():
        prompts = E.read_run(run)["prompts"]
        for task in prompts:
            saved = json.loads(E.response_path(task, prompts).read_text(encoding="utf-8"))
            assert saved["params"] == E.call_params(task)


def test_chained_responses_are_kept_apart_by_upstream_version():
    base = {"classify": "v1", "symptom": "v0", "score_defect": "v1", "score_feature": "v1"}
    chained = {**base, "symptom": "v2", "score_defect": "v3"}
    assert E.response_path("symptom", base).name == "symptom_v0.json"
    assert E.response_path("score_defect", chained).name == "score_defect_v3__classify-v1__symptom-v2.json"


def test_flow_time_follows_the_chain():
    parallel = {"classify": {"latency": 2.0}, "symptom": {"latency": 3.0}, "score_defect": {"latency": 5.0}}
    assert E.critical_path(parallel) == 7.0
    chain = {**parallel, "symptom": {"latency": 3.0, "upstream": {"classify": {}}},
             "score_defect": {"latency": 5.0, "upstream": {"classify": {}, "symptom": {}}}}
    assert E.critical_path(chain) == 10.0


def test_every_variance_summary_has_the_repeat_shape():
    """보고서와 평가 화면은 variance/*/summary.json을 모두 반복 측정으로 읽는다. 다른 측정은 다른 파일 이름을 써야 한다."""
    for path in (E.OUT / "variance").glob("*/summary.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert {"run", "changed_predictions", "tasks"} <= set(data), path
