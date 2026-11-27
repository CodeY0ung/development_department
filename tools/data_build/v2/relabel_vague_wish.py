"""분류 지침 v5(막연한 개선 요청은 기능 요청)에 따른 정답 새 버전을 만든다. 원본 파일은 고치지 않는다.

validation_v4 -> validation_v5, boundary_v1 -> boundary_v2. 모델 호출 없음.
바꾸는 글은 셋(V040, B006, B013)이다. 유형은 소유자가 정한 규칙(2026-11-27, A안)에 따른 것이다.
기능 요청 항목 3개의 값은 Claude 세션이 글을 읽고 정했고 사람의 확인은 없다.
정하기 전에 모델(score_feature v2)의 답을 본 상태였다.
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "data" / "vscode" / "v2"
GUIDES = "classification_v5, symptom_v5, score_v4"
ITEMS = {"원하는 동작": False, "이유·사용 상황": True, "예시·방식": False}
# 글 id -> 이유·사용 상황의 근거(원문)
CHANGES = {
    "V040": "With my low vision the Problems panel is a real struggle for me during daily work",
    "B006": "I've got a monorepo at work and every day it's a struggle",
    "B013": "I rebuild a few times a day when we bump dependencies and it always annoys me",
}


def build(source: str, target: str):
    rows = [json.loads(line) for line in open(DATA / f"{source}.jsonl", encoding="utf-8") if line.strip()]
    changed = []
    for row in rows:
        row["guides"] = GUIDES
        if row["id"] not in CHANGES:
            continue
        assert row["labels"]["type"] == "판단 불가" and not row["labels"]["items"], row["id"]
        assert CHANGES[row["id"]] in row["body"], row["id"]
        row["labels"] = {**row["labels"], "type": "기능 요청", "items": dict(ITEMS)}
        row["score"] = 0  # 원하는 동작이 없으면 0점
        changed.append(row["id"])
    path = DATA / f"{target}.jsonl"
    assert not path.exists(), f"{path}가 이미 있다"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{target}: {len(rows)}건, 정답을 바꾼 글 {changed}")
    return changed


if __name__ == "__main__":
    done = build("validation_v4", "validation_v5") + build("boundary_v1", "boundary_v2")
    assert sorted(done) == sorted(CHANGES)
