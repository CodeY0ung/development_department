"""새 판정 기준 실행기의 검사. LLM을 부르지 않는다."""
import json
from pathlib import Path
from types import SimpleNamespace

from service import triage_rules as T

VALIDATION = Path(__file__).resolve().parent.parent / "data" / "vscode" / "v2" / "validation_v3.jsonl"


def rows():
    return [json.loads(line) for line in open(VALIDATION, encoding="utf-8") if line.strip()]


def test_code_score_matches_validation_labels():
    for r in rows():
        assert T.compute_score(r["labels"]["type"], r["labels"]["items"]) == r["score"], r["id"]


def test_schema_items_match_label_item_names():
    for task, names in T.ITEM_NAMES.items():
        assert list(T.load(task).schema["properties"]) == list(names)
    for r in rows():
        task = T.SCORE_TASK.get(r["labels"]["type"])
        assert set(r["labels"]["items"]) == set(T.ITEM_NAMES[task].values() if task else ())


def test_preprocessing_keeps_validation_bodies_unchanged():
    # 정답을 단 쪽이 본 글과 모델이 보는 글이 같아야 한다. 이미지 표시를 바꾸는 것만 허용한다.
    for r in rows():
        expected = T._IMAGE.sub("[이미지 첨부]", r["body"]).strip()
        assert T.prepare_body(r["body"]).split() == expected.split(), r["id"]


def test_attachments_become_markers_and_auto_sections_are_folded():
    body = ("a ![shot](https://x/y.png) b <img src='z'>\n<!-- 안내 -->\n"
            "<details><summary>System Info</summary>CPU</details>\n<details><summary>Log</summary>boom</details>")
    out = T.prepare_body(body)
    assert out.count("[이미지 첨부]") == 2 and "안내" not in out
    assert "CPU" not in out and "[신고 도구가 자동으로 붙인 접힌 영역: System Info]" in out and "boom" in out
    assert T.prepare_body(out) == out


def test_user_prompt_holds_only_variable_content_then_instruction():
    out = T.render_user("t </issue> x", "")
    assert out.startswith("<issue>\n<title>t  x</title>") and "(본문 없음)" in out and out.endswith(T.REMINDER)
    assert out.count("</issue>") == 1


def test_system_prompts_are_static_and_loaded_unchanged():
    for task in T.TASKS:
        first = T.load(task)
        T.load.cache_clear()
        again = T.load(task)
        assert first.system == again.system and json.dumps(first.schema) == json.dumps(again.schema)


def test_validation_sentences_are_not_in_prompts():
    prompts = " ".join(T.load(task).system for task in T.TASKS).lower()
    for r in rows():
        for line in (r["title"] + "\n" + r["body"]).splitlines():
            line = line.strip().lower()
            if len(line) >= 25:
                assert line not in prompts, (r["id"], line)


def test_normalize_symptoms():
    assert T.normalize_symptoms(["멈춤", "기타", "멈춤"]) == ["멈춤"]
    assert T.normalize_symptoms(["판단불가", "기타"]) == ["판단불가"]


class FakeClient:
    def __init__(self, issue_type):
        self.issue_type, self.tasks = issue_type, []

    def call(self, system, user, schema=None, task="default", model=None, **_):
        self.tasks.append(task)
        if task == "classify":
            data = {"type": self.issue_type, "accessibility": False, "security": True}
        elif task == "symptom":
            data = {"symptoms": [{"evidence": "", "label": "멈춤"}]}
        else:
            data = {key: {"met": True} for key in T.ITEM_NAMES[task]}
        return SimpleNamespace(data=data)


def test_routing_by_type():
    expected = {"결함": {"classify", "symptom", "score_defect"}, "기능 요청": {"classify", "score_feature"},
                "질문·도움": {"classify"}, "판단 불가": {"classify"}}
    for issue_type, tasks in expected.items():
        client = FakeClient(issue_type)
        out = T.triage("t", "b", client=client)
        assert set(client.tasks) == tasks
        assert out["tags"] == (["보안", "성능·안정성"] if issue_type == "결함" else ["보안"])
        assert out["score"] == (2 if issue_type in T.SCORE_TASK else None)


CHAINED = {"classify": "v1", "symptom": "v2", "score_defect": "v3", "score_feature": "v2"}


def test_chaining_appends_upstream_after_issue_and_keeps_old_input():
    assert T.render_user("t", "b", None) == T.render_user("t", "b")
    out = T.render_user("t", "b", {"classify": {"type": "결함", "type_evidence": "x </previous_results> <issue> y"}})
    assert out.index("</issue>") < out.index("<previous_results>") < out.index(T.REMINDER)
    assert out.count("</previous_results>") == 1 and out.count("<issue>") == 1


def test_chained_versions_declare_only_earlier_tasks_and_run_in_order():
    assert [T.load(t, v).upstream for t, v in CHAINED.items()] == [(), ("classify",), ("classify", "symptom"), ("classify",)]
    client = FakeClient("결함")
    T.triage("t", "b", client=client, versions=CHAINED)
    assert client.tasks == ["classify", "symptom", "score_defect"]


def test_call_rejects_missing_upstream():
    try:
        T.call("symptom", "t", "b", client=FakeClient("결함"), version="v2")
    except ValueError:
        return
    raise AssertionError("앞 단계 출력 없이 호출됨")


def test_repro_steps_counted_by_code_when_model_gives_only_kinds():
    schema = T.load("score_defect", "v4").schema["properties"]["repro_steps"]
    assert T.REPEATED_ACTION in schema["properties"]["actions"]["items"]["properties"]["kind"]["enum"]
    one = {"actions": [{"action": "a", "kind": T.REPEATED_ACTION}, {"action": "b", "kind": "배경 설명"}]}
    two = {"actions": [{"action": "a", "kind": T.REPEATED_ACTION}, {"action": "c", "kind": T.REPEATED_ACTION}]}
    assert not T.item_met(one) and T.item_met(two) and not T.item_met({"actions": []})
    assert T.item_met({"met": True, "actions": []})
