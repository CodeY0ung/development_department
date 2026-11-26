"""지침 v4(분류, 점수)와 증상 지침 v5에 따른 검증셋 v4와 경계 글 세트 v1을 만든다.

사용법: python tools/data_build/v2/merge_v4.py <rater_A/B_{validation,boundary}.jsonl과 boundary_written.jsonl이 있는 폴더>
출력: data/vscode/v2/validation_v4.jsonl, data/vscode/v2/boundary_v1.jsonl, results/vscode/design/validation_v4/(근거)
규칙(사람이나 프롬프트를 쓴 세션이 개별 판정을 고르지 않는다):
  검증셋: 검증자 둘이 같은 값을 냈고 그 값이 v3과 다를 때만 그 항목을 바꾼다. 둘이 갈리면 v3을 그대로 둔다.
          유형이 바뀌면 증상과 항목은 유형에 딸리므로, 둘의 유형·증상·항목이 모두 같을 때만 함께 바꾼다.
  경계 글: 둘의 유형, 태그, 증상, 항목이 모두 같은 글만 넣는다. 작성 의도는 정답으로 쓰지 않는다.
성능·안정성 태그와 점수는 코드가 만든다. 모두 모델의 판정이며 사람의 확인은 없다.
"""
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from service import triage_rules as T  # noqa: E402

V2 = ROOT / "data" / "vscode" / "v2"
OUT = ROOT / "results" / "vscode" / "design" / "validation_v4"


def load(path):
    return {r["id"]: r for r in (json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip())}


def clean(r):
    """검증자 답을 정답 모양으로. 허용하지 않은 값이 있으면 멈춘다."""
    kind = r["type"]
    task = T.SCORE_TASK.get(kind)
    names = list(T.ITEM_NAMES[task].values()) if task else []
    assert set(r.get("items", {})) == set(names), (r["id"], r.get("items"))
    symptoms = sorted(r.get("symptoms", []))
    assert (kind == "결함") == bool(symptoms), (r["id"], kind, symptoms)
    assert set(r.get("tags", [])) <= {"접근성", "보안"}, (r["id"], r.get("tags"))
    return {"type": kind, "tags": sorted(r.get("tags", [])), "symptoms": symptoms, "items": {k: bool(r["items"][k]) for k in names}}


def merge_validation(old, a, b):
    """v3 정답에 두 검증자가 일치한 변경만 적용한다. (새 정답, 변경 목록)을 돌려준다."""
    base = {**old, "tags": sorted(t for t in old["tags"] if t != "성능·안정성"), "symptoms": sorted(old["symptoms"])}
    new, changes = dict(base, items=dict(base["items"])), []

    def change(field, value):
        changes.append({"field": field, "old": new[field] if field in new else new["items"][field], "new": value})

    if a["type"] == b["type"] != base["type"]:
        if (a["symptoms"], a["items"]) == (b["symptoms"], b["items"]):
            change("type", a["type"])
            new.update(type=a["type"], symptoms=a["symptoms"], items=dict(a["items"]))
    elif a["type"] == b["type"] == base["type"]:
        if a["symptoms"] == b["symptoms"] != base["symptoms"]:
            change("symptoms", a["symptoms"])
            new["symptoms"] = a["symptoms"]
        for name in base["items"]:
            if a["items"][name] == b["items"][name] != base["items"][name]:
                changes.append({"field": name, "old": base["items"][name], "new": a["items"][name]})
                new["items"][name] = a["items"][name]
    for tag in ("접근성", "보안"):
        x, y, was = tag in a["tags"], tag in b["tags"], tag in base["tags"]
        if x == y != was:
            new["tags"] = sorted(set(new["tags"]) ^ {tag})
            changes.append({"field": tag, "old": was, "new": x})
    return new, changes


def main(folder):
    sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(folder)
    raters = {(who, ds): load(folder / f"rater_{who}_{ds}.jsonl") for who in "AB" for ds in ("validation", "boundary")}
    old = load(V2 / "validation_v3.jsonl")
    assert set(old) == set(raters["A", "validation"]) == set(raters["B", "validation"])
    rows, log, agree = [], [], 0
    for i, r in old.items():
        a, b = clean(raters["A", "validation"][i]), clean(raters["B", "validation"][i])
        agree += a == b
        labels, changes = merge_validation(r["labels"], a, b)
        log += [{"id": i, **c} for c in changes]
        rows.append({**r, "labels": labels, "score": T.compute_score(labels["type"], labels["items"]),
                     "guides": "classification_v4, symptom_v5, score_v4"})
    written = load(folder / "boundary_written.jsonl")
    assert set(written) == set(raters["A", "boundary"]) == set(raters["B", "boundary"])
    kept, dropped = [], []
    for i, r in sorted(written.items()):
        a, b = clean(raters["A", "boundary"][i]), clean(raters["B", "boundary"][i])
        if a != b:
            dropped.append({"id": i, "group": r["group"], "differs": [k for k in a if a[k] != b[k]], "A": a, "B": b, "intent": r["intent"]})
            continue
        kept.append({"id": i, "title": r["title"], "body": r["body"], "labels": a, "score": T.compute_score(a["type"], a["items"]),
                     "difficulty": r["group"], "synthetic": True, "intent": r["intent"], "guides": "classification_v4, symptom_v5, score_v4"})
    for name, data in (("validation_v4", rows), ("boundary_v1", kept)):
        path = V2 / f"{name}.jsonl"
        assert not path.exists(), path
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8", newline="\n")
    OUT.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("rater_*.jsonl"):
        shutil.copy(f, OUT / f.name)
    shutil.copy(folder / "boundary_written.jsonl", OUT / "boundary_written.jsonl")
    (OUT / "changes.json").write_text(json.dumps({"validation_changes": log, "validation_full_agreement": agree,
                                                  "boundary_dropped": dropped}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("validation: raters fully agree", agree, "/ 100; label changes", len(log))
    for c in log:
        print("  ", c["id"], c["field"], c["old"], "->", c["new"])
    print("boundary kept", len(kept), "/", len(written), "by group", dict(Counter(r["difficulty"] for r in kept)),
          "types", dict(Counter(r["labels"]["type"] for r in kept)))
    print("boundary dropped", [(d["id"], d["group"], d["differs"]) for d in dropped])


if __name__ == "__main__":
    main(sys.argv[1])
