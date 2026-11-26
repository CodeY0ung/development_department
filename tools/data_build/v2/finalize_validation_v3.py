"""새 지침(분류 v3, 증상 v5 멀티 라벨, 점수 v3)의 검증셋 확정본을 만든다.

사용법: python tools/data_build/v2/finalize_validation_v3.py
입력: data/vscode/v2/validation.jsonl(글과 설계 정보), results/vscode/design/validation_v3/{rater_A,rater_B,augment,augment_verify}.jsonl
출력: data/vscode/v2/validation_v3.jsonl
정답: 정답을 모르는 두 검증자(A, B)의 답. 갈린 곳은 아래 ADJUDICATE의 판정. 증상을 덧붙인 글은 덧붙인 의도와
세 번째 검증자의 답이 같을 때만 그대로 쓰고, 다르면 REVIEW에 판정을 적어야 한다. 사람의 확인은 거치지 않았다.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "vscode" / "v2"
DIR = ROOT / "results" / "vscode" / "design" / "validation_v3"
ADJUDICATE = {
    ("V017", "재현 절차"): (True, "설정을 켜고 바꾸기를 한다. 점수 지침 v3이 설정 켜기를 따라 할 행동으로 센다"),
    ("V040", "type"): ("기능 요청", "문제 패널을 더 낫게 해 달라는 청이다. 설계값, B와 같다"),
}
ADDED = {"V003": "표시·안내이상", "V005": "데이터손실", "V033": "표시·안내이상", "V036": "다르게동작", "V042": "작업실패",
         "V056": "표시·안내이상", "V060": "데이터손실", "V065": "성능저하", "V076": "데이터손실", "V081": "작업실패", "V085": "성능저하"}
REVIEW = {}  # 덧붙인 글에서 검증이 의도와 다를 때의 판정: id -> (labels 일부, 이유)


def load(path):
    return {r["id"]: r for r in (json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip())}


def score(labels):
    items, n = labels["items"], sum(labels["items"].values())
    if labels["type"] == "결함":
        return 2 if items["재현 절차"] and n >= 3 else 1 if n >= 2 else 0
    if labels["type"] == "기능 요청":
        return 2 if items["원하는 동작"] and n == 3 else 1 if items["원하는 동작"] and n == 2 else 0
    return None


def labels_of(r):
    return {"type": r["type"], "tags": sorted(r.get("tags", [])), "symptoms": sorted(r.get("symptoms", [])),
            "items": {k: bool(v) for k, v in r.get("items", {}).items()}}


def main():
    val = load(V2 / "validation.jsonl")
    a, b = load(DIR / "rater_A.jsonl"), load(DIR / "rater_B.jsonl")
    aug, aug_ver = load(DIR / "augment.jsonl"), load(DIR / "augment_verify.jsonl")
    assert set(a) == set(b) == set(val) and set(aug) == set(aug_ver) == set(ADDED)
    rows, mismatches = [], []
    for i, old in val.items():
        x, y = labels_of(a[i]), labels_of(b[i])
        notes = []
        if (i, "type") in ADJUDICATE:
            value, why = ADJUDICATE[(i, "type")]
            x = x if x["type"] == value else y
            assert x["type"] == value
            y = x
            notes.append("유형 판정: " + why)
        for name in list(x["items"]):
            if (i, name) in ADJUDICATE:
                value, why = ADJUDICATE[(i, name)]
                x["items"][name] = y["items"][name] = value
                notes.append(f"{name} 판정: {why}")
        assert x == y, ("A와 B가 갈렸는데 판정이 없다", i, x, y)
        labels, title, body = x, old["title"], old["body"]
        if i in ADDED:
            title, body = aug[i]["title"], aug[i]["body"]
            intended = {**labels, "symptoms": sorted(set(labels["symptoms"]) | {ADDED[i]})}
            seen = labels_of(aug_ver[i])
            if seen != intended and i not in REVIEW:
                mismatches.append((i, {k: (intended[k], seen[k]) for k in intended if intended[k] != seen[k]}))
            labels = intended
            if i in REVIEW:
                labels.update(REVIEW[i][0])
                notes.append("덧붙인 글 판정: " + REVIEW[i][1])
            notes.append(f"두 번째 증상 '{ADDED[i]}' 문장을 덧붙였다: {aug[i]['added']}")
        rows.append({"id": i, "title": title, "body": body, "labels": labels, "score": score(labels), "difficulty": old["difficulty"],
                     "shape": old["shape"], "area": old["area"], "synthetic": True, "notes": notes,
                     "guides": "classification_v3, symptom_v5, score_v3"})
    if mismatches:
        print("덧붙인 글에서 검증이 의도와 다르다. REVIEW에 판정을 적고 다시 실행한다:")
        for m in mismatches:
            print(" ", m)
        raise SystemExit(1)
    with open(V2 / "validation_v3.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    defects = [r for r in rows if r["labels"]["type"] == "결함"]
    print("rows", len(rows), "type", dict(Counter(r["labels"]["type"] for r in rows)))
    print("symptoms", dict(Counter(s for r in defects for s in r["labels"]["symptoms"])))
    print("defects with 2+ symptoms", sum(len(r["labels"]["symptoms"]) > 1 for r in defects), "/", len(defects))
    print("tags", dict(Counter(t for r in rows for t in r["labels"]["tags"])))
    for t in ("결함", "기능 요청"):
        sub = [r for r in rows if r["labels"]["type"] == t]
        print(t, "score", dict(sorted(Counter(r["score"] for r in sub).items())),
              "item met", {k: f"{sum(r['labels']['items'][k] for r in sub)}/{len(sub)}" for k in sub[0]["labels"]["items"]})


if __name__ == "__main__":
    main()
