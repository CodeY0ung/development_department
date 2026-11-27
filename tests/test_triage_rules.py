"""새 판정 기준 실행기의 검사. LLM을 부르지 않는다."""
import json
import re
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


# ---------------------------------------------------------------- 평가 글이 프롬프트에 섞이지 않았는지
# 평가셋(test_*)은 넣지 않는다. 프롬프트를 고치는 동안 열지 않는 글이고, 실패 메시지로 드러날 수 있다.
EVAL_SETS = ("validation_v3", "validation_v6", "boundary_v3", "boundary_feature_v2", "boundary_feature_owner_v2")
WRITTEN = Path("results") / "vscode" / "design" / "feature_boundary_v1" / "written.jsonl"  # 평가에서 뺀 글도 포함
# 글의 문장이 아니라 전처리 코드가 본문에 넣는 표시. 프롬프트가 이 표시를 설명한다.
PREPROCESSOR_MARKERS = ("신고 도구가 자동으로 붙인 접힌 영역",)
SHINGLE = 6  # 이어지는 낱말 수
MIN_LINE = 25  # 이 글자 수 이상의 줄이 통째로 들어 있으면 섞인 것으로 본다(낱말이 적은 글을 위한 검사)


def _normalized(text):
    text = text.lower()
    for marker in PREPROCESSOR_MARKERS:
        text = text.replace(marker.lower(), " | ")
    return " ".join(text.split())


def _shingles(text):
    words = re.findall(r"[^\W_]+", text)
    return {tuple(words[i:i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def leaked_ids(prompt_text, posts):
    """프롬프트에 제목·본문의 구절이 들어 있는 글의 id. 글자가 같은지만 본다(바꿔 쓴 문장은 잡지 못한다)."""
    prompt = _normalized(prompt_text)
    prompt_shingles = _shingles(prompt)
    out = []
    for post in posts:
        text = post["title"] + "\n" + post["body"]
        lines = (_normalized(line) for line in text.splitlines())
        if _shingles(_normalized(text)) & prompt_shingles or any(len(x) >= MIN_LINE and x in prompt for x in lines):
            out.append(post["id"])
    return out


def _eval_posts():
    root = VALIDATION.parents[3]
    paths = [VALIDATION.parent / f"{name}.jsonl" for name in EVAL_SETS] + [root / WRITTEN]
    return {p.stem: [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()] for p in paths}


def test_evaluation_posts_are_not_in_any_prompt():
    """모든 프롬프트 버전(앞으로 더할 few-shot 포함)의 시스템 프롬프트와 스키마를 검사한다."""
    sets = _eval_posts()
    files = sorted(T.PROMPT_DIR.glob("*_v*.py"))
    assert len(files) >= len(T.TASKS)
    found = []
    for path in files:
        task, _, version = path.stem.rpartition("_")
        prompt = T.load(task, version)
        text = prompt.system + "\n" + json.dumps(prompt.schema, ensure_ascii=False)
        found += [(path.stem, name, ids) for name, posts in sets.items() if (ids := leaked_ids(text, posts))]
    assert not found, f"평가 글의 구절이 프롬프트에 있다 (프롬프트, 데이터, 글 id): {found}"


def test_leak_check_catches_copied_phrases():
    posts = [{"id": "X1", "title": "Toolbar button vanishes", "body": "The save button disappears whenever I split the editor twice."},
             {"id": "X2", "title": "짧은 글", "body": "[신고 도구가 자동으로 붙인 접힌 영역: System Info]"}]
    assert leaked_ids("예: the save button disappears whenever I   split the editor → 결함", posts) == ["X1"]  # 줄의 일부, 공백·대소문자 차이
    assert leaked_ids("제목 예: Toolbar button vanishes", posts) == []  # 짧은 제목 한 줄은 잡지 않는다
    assert leaked_ids("\"[신고 도구가 자동으로 붙인 접힌 영역: …]\" 표시도 근거 자료가 아니다", posts) == []
    assert leaked_ids("완전히 다른 지시문이다. 글의 문장은 없다.", posts) == []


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
