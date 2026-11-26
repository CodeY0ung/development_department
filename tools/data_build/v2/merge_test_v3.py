"""새 지침(분류 v3, 증상 v5, 점수 v3)으로 다시 단 평가셋 초안을 만든다.

사용법: python tools/data_build/v2/merge_test_v3.py <out_test_1.jsonl, out_test_2.jsonl이 있는 폴더> <ko_1..3.jsonl이 있는 폴더>
출력: data/vscode/v2/test_draft_v3.jsonl, data/vscode/v2/test_ko.jsonl
고른 100건과 검수 순서(order, blind20)는 test_draft.jsonl 그대로다. 정답은 여전히 초안이다.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "vscode" / "v2"
SYMPTOMS = ["비정상종료", "멈춤", "성능저하", "데이터손실", "표시·안내이상", "작업실패", "다르게동작", "기타", "판단불가"]
SOLO = {"기타", "판단불가"}
ITEMS = {"결함": ["환경", "재현 절차", "기대 대 실제", "근거 자료"], "기능 요청": ["원하는 동작", "이유·사용 상황", "예시·방식"],
         "질문·도움": [], "판단 불가": []}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def score(labels):
    items, n = labels["items"], sum(labels["items"].values())
    if labels["type"] == "결함":
        return 2 if items["재현 절차"] and n >= 3 else 1 if n >= 2 else 0
    if labels["type"] == "기능 요청":
        return 2 if items["원하는 동작"] and n == 3 else 1 if items["원하는 동작"] and n == 2 else 0
    return None


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def quotes(ev):
    for v in ev.values():
        if isinstance(v, dict):
            yield from (x for x in v.values() if x)
        elif v:
            yield v


def main(label_dir, ko_dir):
    sys.stdout.reconfigure(encoding="utf-8")
    old = load(V2 / "test_draft.jsonl")
    new = {r["id"]: r for k in (1, 2) for r in load(Path(label_dir) / f"out_test_{k}.jsonl")}
    assert set(new) == {r["id"] for r in old} and len(old) == 100
    out, problems, changed = [], [], Counter()
    for r in old:
        n = new[r["id"]]
        labels = {"type": n["type"], "tags": sorted(n.get("tags", [])), "symptoms": n.get("symptoms", []),
                  "items": {k: bool(n["items"][k]) for k in ITEMS[n["type"]]}}
        if labels["type"] == "결함":
            s = labels["symptoms"]
            if not s or any(x not in SYMPTOMS for x in s) or (SOLO & set(s) and len(s) > 1):
                problems.append((r["id"], "symptoms", s))
        elif labels["symptoms"]:
            problems.append((r["id"], "symptoms_nondefect"))
        if any(t not in ("접근성", "보안") for t in labels["tags"]):
            problems.append((r["id"], "tags"))
        text = squash(r["title"] + "\n" + r["body"])
        bad_quotes = [q for q in quotes(n.get("evidence", {})) if squash(q) not in text]
        if bad_quotes:
            problems.append((r["id"], "quote", len(bad_quotes)))
        unsure = list(n.get("unsure", []))
        before = r["draft"]
        if before["type"] != labels["type"]:
            changed["type"] += 1
            if "유형" not in unsure:
                unsure.append("유형")  # 규칙이 바뀌며 유형이 달라진 글은 확인 대상으로 표시한다
        if sorted(before["tags"]) != labels["tags"]:
            changed["tags"] += 1
        for k, v in labels["items"].items():
            if k in before["items"] and before["items"][k] != v:
                changed[f"{k} {'있음→없음' if before['items'][k] else '없음→있음'}"] += 1
        out.append({"order": r["order"], "blind20": r["blind20"], "id": r["id"], "url": r["url"], "title": r["title"], "body": r["body"],
                    "created": r["created"], "hint": r["hint"], "draft": labels, "score": score(labels),
                    "evidence": n.get("evidence", {}), "why": n.get("why", ""), "unsure": unsure,
                    "previous_draft": before, "labeler": "claude-sonnet subagent (guides v3/v5/v3)", "reviewed": False})
    print("problems", len(problems), problems[:10])
    print("changed vs previous draft", dict(changed))
    print("type", dict(Counter(r["draft"]["type"] for r in out)))
    defects = [r for r in out if r["draft"]["type"] == "결함"]
    print("symptom counts (multi-label)", dict(Counter(s for r in defects for s in r["draft"]["symptoms"])))
    print("defects", len(defects), "with 2+ symptoms", sum(len(r["draft"]["symptoms"]) > 1 for r in defects),
          "with 3+", sum(len(r["draft"]["symptoms"]) > 2 for r in defects))
    print("tags", dict(Counter(t for r in out for t in r["draft"]["tags"])))
    for t in ("결함", "기능 요청"):
        sub = [r for r in out if r["draft"]["type"] == t]
        print(t, "score", dict(sorted(Counter(r["score"] for r in sub).items())),
              "item met", {k: f"{sum(r['draft']['items'][k] for r in sub)}/{len(sub)}" for k in ITEMS[t]})
    print("with unsure", sum(bool(r["unsure"]) for r in out))
    with open(V2 / "test_draft_v3.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in sorted(out, key=lambda r: r["order"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    ko, ko_files = {}, sorted(Path(ko_dir).glob("ko_*.jsonl"))
    for p in ko_files:
        for r in load(p):
            ko[r["id"]] = r
    missing = [r["id"] for r in old if r["id"] not in ko]
    print("translations", len(ko), "missing", missing)
    # 번역 점검: 첨부 표시와 버전 숫자가 빠지지 않았는지
    lost = []
    for r in old:
        k = ko.get(r["id"])
        if not k:
            continue
        src, dst = r["title"] + "\n" + r["body"], k["title_ko"] + "\n" + k["body_ko"]
        marks = src.count("[이미지 첨부]") - dst.count("[이미지 첨부]")
        versions = set(re.findall(r"\b\d+\.\d+\.\d+\b", src)) - set(re.findall(r"\d+\.\d+\.\d+", dst))
        if marks > 0 or (versions and not k.get("cut")):
            lost.append((r["id"], marks, sorted(versions)[:3]))
    print("translation checks: rows losing attachment marks or versions", len(lost), lost[:10])
    print("translations marked cut", sum(bool(k.get("cut")) for k in ko.values()))
    with open(V2 / "test_ko.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in sorted(old, key=lambda r: r["order"]):
            if r["id"] in ko:
                f.write(json.dumps(ko[r["id"]], ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
