"""소유자가 직접 판정한 기능 요청 12건을 평가 파일로 만든다. 모델 호출 없음.

실행: python tools/data_build/v2/build_owner_feature_set.py
읽는 것: results/vscode/design/feature_boundary_v1/ 의 written.jsonl, owner_labels.jsonl
결과: data/vscode/v2/boundary_feature_owner_v1.jsonl
정답은 소유자(사람 1명)의 판정이다. 판정하기 전에 어떤 모델의 답도 만들지 않았다.
접근성·보안 태그는 판정하지 않았으므로 기능 점수에만 쓴다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from service import triage_rules as T  # noqa: E402

DIR = ROOT / "results" / "vscode" / "design" / "feature_boundary_v1"
OUT = ROOT / "data" / "vscode" / "v2" / "boundary_feature_owner_v1.jsonl"


def read(name):
    return {r["id"]: r for r in (json.loads(line) for line in open(DIR / name, encoding="utf-8") if line.strip())}


def main():
    written, owner = read("written.jsonl"), read("owner_labels.jsonl")
    assert set(owner) == {i for i, r in written.items() if r["intended"] is None} and len(owner) == 12
    rows = []
    for i in sorted(owner):
        items = {n: owner[i]["items"][n] for n in T.ITEM_NAMES["score_feature"].values()}
        rows.append({"id": i, "title": written[i]["title"], "body": written[i]["body"],
                     "labels": {"type": "기능 요청", "tags": [], "symptoms": [], "items": items},
                     "score": T.compute_score("기능 요청", items), "difficulty": "경계", "synthetic": True,
                     "category": written[i]["category"], "intent": written[i]["intent_note"], "labeler": "owner",
                     "guides": "classification_v5, score_v4"})
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(OUT.name, len(rows), "건 | 있음:", {n: sum(r["labels"]["items"][n] for r in rows) for n in rows[0]["labels"]["items"]},
          "| 점수:", {s: sum(r["score"] == s for r in rows) for s in (0, 1, 2)})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
