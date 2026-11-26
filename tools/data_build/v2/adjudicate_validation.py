"""블라인드 검증 결과를 반영해 검증셋 확정본을 만든다.

사용법: python tools/data_build/v2/adjudicate_validation.py
입력: data/vscode/v2/validation_draft.jsonl, results/vscode/design/validation_v2/blind_verify.jsonl
출력: data/vscode/v2/validation.jsonl (원래 설계값은 design_labels에 남긴다)
판정 근거는 아래 상수에 적는다. 사람의 확인은 거치지 않았다.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "vscode" / "v2"
VERIFY = ROOT / "results" / "vscode" / "design" / "validation_v2" / "blind_verify.jsonl"
EXPECT = "기대 대 실제"
# 검증과 갈린 항목 중 지침(애매하면 충족)을 적용해 있음으로 바꾸는 것. 기대 대 실제는 갈린 것을 모두 있음으로 바꾼다.
TO_TRUE = {("V012", "재현 절차"): "설정 값과 받아쓰기 행동의 두 단계가 서술돼 있다",
           ("V095", "재현 절차"): "키 지정과 입력의 두 단계가 서술돼 있다",
           ("V026", "이유·사용 상황"): "새 터미널과 검색의 시작 위치라는 사용 상황이 있다",
           ("V057", "예시·방식"): "프로젝트 종류별 적용이라는 사용 흐름이 있다",
           ("V068", "예시·방식"): "활성 편집기 기준의 순위라는 방식이 있다"}
# 검증과 갈렸지만 설계값(없음)을 유지: 오류 원문, 로그, 코드, 첨부가 없다
KEEP_FALSE = {("V055", "근거 자료"), ("V069", "근거 자료")}
# 설계와 다르게 읽히게 쓴 글을 고친다(정답은 그대로)
REWRITE = {
    "V013": [("accessible view takes forever to open now", "output panel takes forever to open now"),
             ("about the accessible view??", "about the output panel??")],
    "V035": [(None, ("Explorer: announce how many items a folder contains",
                     "Please have screen readers announce the number of items inside a folder when it is expanded in the file Explorer. (Linux)"))],
    "V040": [("please do something about it.", "please make it better.")],
}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def score(labels):
    items, n = labels["items"], sum(labels["items"].values())
    if labels["type"] == "결함":
        return 2 if items["재현 절차"] and n >= 3 else 1 if n >= 2 else 0
    if labels["type"] == "기능 요청":
        return 2 if items["원하는 동작"] and n == 3 else 1 if items["원하는 동작"] and n == 2 else 0
    return None


def main():
    rows = load(V2 / "validation_draft.jsonl")
    ver = {r["id"]: r for r in load(VERIFY)}
    changed = Counter()
    for r in rows:
        v = ver[r["id"]]
        labels = r["labels"]
        design = json.loads(json.dumps(labels, ensure_ascii=False))
        notes = []
        if labels["type"] == v["type"]:
            for name, value in labels["items"].items():
                other = bool(v["items"].get(name))
                if value is False and other and (name == EXPECT or (r["id"], name) in TO_TRUE):
                    labels["items"][name] = True
                    changed[name] += 1
                    notes.append(f"{name} 없음→있음: " + TO_TRUE.get((r["id"], name), "문장에서 기대가 드러난다(승인 규칙), 블라인드 검증도 있음"))
        for edit in REWRITE.get(r["id"], []):
            if edit[0] is None:
                r["title"], r["body"] = edit[1]
            else:
                assert edit[0] in r["title"] + r["body"], (r["id"], edit[0])
                r["title"] = r["title"].replace(edit[0], edit[1])
                r["body"] = r["body"].replace(edit[0], edit[1])
            notes.append("검증 뒤 글 수정(재검증 안 함)")
        r["design_labels"] = design
        r["adjudication"] = sorted(set(notes))
        r["score"] = score(labels)
        r["verify_agreed"] = (labels["type"] == v["type"] and labels["symptom"] == v["symptom"]
                              and sorted(labels["tags"]) == sorted(v.get("tags", []))
                              and all(labels["items"][k] == bool(v["items"].get(k)) for k in labels["items"]))
    with open(V2 / "validation.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("rows", len(rows), "items changed", dict(changed))
    for kind in ("결함", "기능 요청"):
        sub = [r for r in rows if r["labels"]["type"] == kind]
        print(kind, "score", dict(sorted(Counter(r["score"] for r in sub).items())),
              "item met", {k: f"{sum(r['labels']['items'][k] for r in sub)}/{len(sub)}" for k in sub[0]["labels"]["items"]})
    print("agreed with blind verify (before re-verifying rewrites):", sum(r["verify_agreed"] for r in rows))
    print("keep-false exceptions", sorted(KEEP_FALSE))


if __name__ == "__main__":
    main()
