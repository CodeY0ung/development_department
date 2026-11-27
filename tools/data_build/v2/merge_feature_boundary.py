"""기능 요청 경계 글: 블라인드 판정 두 개가 세 항목 모두 일치한 글만 평가 파일에 넣는다. 모델 호출 없음.

실행: python tools/data_build/v2/merge_feature_boundary.py
읽는 것: results/vscode/design/feature_boundary_v1/ 의 written.jsonl, rater_a.jsonl, rater_b.jsonl
결과: data/vscode/v2/boundary_feature_v1.jsonl, 같은 폴더의 merge.json(일치 현황)
작성자·판정자는 Claude Sonnet이다. 사람의 확인은 없다. 같은 모델의 일치는 정확도가 아니다.
접근성·보안 태그는 판정하지 않았으므로 이 파일은 기능 점수에만 쓴다(분류·전체 흐름 지표에 쓰지 않는다).
constraint, short_context 12건은 소유자가 판정할 글이라 넣지 않는다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from service import triage_rules as T  # noqa: E402

DIR = ROOT / "results" / "vscode" / "design" / "feature_boundary_v1"
OUT = ROOT / "data" / "vscode" / "v2" / "boundary_feature_v1.jsonl"
NAMES = list(T.ITEM_NAMES["score_feature"].values())


def read(name):
    return {r["id"]: r for r in (json.loads(line) for line in open(DIR / name, encoding="utf-8") if line.strip())}


def main():
    written, a, b = read("written.jsonl"), read("rater_a.jsonl"), read("rater_b.jsonl")
    rated = [i for i, r in written.items() if r["intended"] is not None]
    assert set(a) == set(b) == set(rated) and len(rated) == 30
    assert all(set(x[i]["items"]) == set(NAMES) for x in (a, b) for i in rated)
    agreed = sorted(i for i in rated if a[i]["items"] == b[i]["items"])
    rows = []
    for i in agreed:
        w, items = written[i], {n: a[i]["items"][n] for n in NAMES}
        rows.append({"id": i, "title": w["title"], "body": w["body"],
                     "labels": {"type": "기능 요청", "tags": [], "symptoms": [], "items": items},
                     "score": T.compute_score("기능 요청", items), "difficulty": "경계", "synthetic": True,
                     "category": w["category"], "intent": w["intent_note"],
                     "unsure": sorted(set(a[i]["unsure"]) | set(b[i]["unsure"])), "guides": "classification_v5, score_v4"})
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    summary = {
        "rated": len(rated), "agreed_posts": len(agreed),
        "item_agreement": {n: sum(a[i]["items"][n] == b[i]["items"][n] for i in rated) for n in NAMES},
        "disagreed": {i: {"category": written[i]["category"], "a": a[i]["items"], "b": b[i]["items"]} for i in rated if i not in agreed},
        "agreed_but_differs_from_writer": [i for i in agreed if a[i]["items"] != written[i]["intended"]],
        "agreed_by_category": {c: sum(written[i]["category"] == c for i in agreed) for c in sorted({written[i]["category"] for i in rated})},
        "met_in_agreed": {n: sum(r["labels"]["items"][n] for r in rows) for n in NAMES},
        "scores_in_agreed": {s: sum(r["score"] == s for r in rows) for s in (0, 1, 2)},
        "agreed_posts_with_unsure": [r["id"] for r in rows if r["unsure"]],
    }
    (DIR / "merge.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "disagreed"}, ensure_ascii=False))
    for i, d in summary["disagreed"].items():
        print(i, d["category"], "A", [int(v) for v in d["a"].values()], "B", [int(v) for v in d["b"].values()])


if __name__ == "__main__":
    main()
