"""라벨 초안이 붙은 후보에서 평가셋 100건을 분포에 맞춰 고른다.

사용법: python tools/data_build/v2/select_test.py <out_1.jsonl ... 이 있는 폴더>
출력: data/vscode/v2/test_prelabels.jsonl (후보 전체의 초안), data/vscode/v2/test_draft.jsonl (고른 100건)
정답은 **초안**이다. 소유자가 전부 검수해야 골든셋이 된다. 앞의 20건은 초안을 가리고 검수한다(blind20).
분포를 못 채우면 합성하지 않고 부족한 칸을 알린 뒤, 다른 결함으로 100건을 채운다.
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "vscode" / "v2"
SEED = 20261127
SYMPTOMS = ["비정상종료", "멈춤", "성능저하", "데이터손실", "표시·안내이상", "작업실패", "다르게동작", "기타"]
ITEMS = {"결함": ["환경", "재현 절차", "기대 대 실제", "근거 자료"], "기능 요청": ["원하는 동작", "이유·사용 상황", "예시·방식"],
         "질문·도움": [], "판단 불가": []}
TARGET = {"결함": 64, "기능 요청": 18, "질문·도움": 12, "판단 불가": 6}
PER_SYMPTOM, MIN_A11Y, MIN_SEC = 8, 12, 8
DIFF_TARGET = {"쉬움": 40, "보통": 35, "경계": 25}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip()]


def score(r):
    items, n = r["items"], sum(r["items"].values())
    if r["type"] == "결함":
        return 2 if items["재현 절차"] and n >= 3 else 1 if n >= 2 else 0
    if r["type"] == "기능 요청":
        return 2 if items["원하는 동작"] and n == 3 else 1 if items["원하는 동작"] and n == 2 else 0
    return None


def validate(r, src):
    errs = []
    if r.get("type") not in TARGET:
        errs.append("type")
        return errs
    if r["type"] == "결함":
        if r.get("symptom") not in SYMPTOMS + ["판단불가"]:
            errs.append("symptom")
    elif r.get("symptom") != "없음":
        errs.append("symptom_nondefect")
    if sorted(r.get("items", {})) != sorted(ITEMS[r["type"]]):
        errs.append("items")
    if any(t not in ("접근성", "보안") for t in r.get("tags", [])):
        errs.append("tags")
    return errs


def main(folder):
    cands = {r["id"]: r for r in load(V2 / "test_candidates.jsonl")}
    labels, bad, quote_bad = {}, [], []
    for k in range(1, 7):
        for r in load(Path(folder) / f"out_{k}.jsonl"):
            i = r.get("id")
            if i not in cands or i in labels:
                bad.append((k, i, "unknown_or_duplicate"))
                continue
            errs = validate(r, cands[i])
            if errs:
                bad.append((k, i, errs))
                continue
            text = cands[i]["title"] + "\n" + cands[i]["body"]
            squash = lambda s: re.sub(r"\s+", " ", s).strip()
            r["evidence_found"] = bool(r.get("evidence")) and squash(r["evidence"]) in squash(text)
            if not r["evidence_found"]:
                quote_bad.append(i)
            r["items"] = {name: bool(r["items"][name]) for name in ITEMS[r["type"]]}
            r["labeler"] = f"claude-sonnet subagent {k}"
            labels[i] = r
    missing = sorted(set(cands) - set(labels))
    sys.stdout.reconfigure(encoding="utf-8")
    print("candidates", len(cands), "labeled", len(labels), "invalid", len(bad), bad[:8], "missing", len(missing), missing[:10])
    print("evidence not found verbatim", len(quote_bad), quote_bad[:10])

    usable = [r for i, r in labels.items() if r.get("usable", True)]
    print("usable", len(usable), "unusable", len(labels) - len(usable))
    pool = lambda t, s=None: [r for r in usable if r["type"] == t and (s is None or r["symptom"] == s)]
    print("pool by type", {t: len(pool(t)) for t in TARGET})
    print("pool by symptom", {s: len(pool("결함", s)) for s in SYMPTOMS + ["판단불가"]})
    print("pool tags", dict(Counter(t for r in usable for t in r.get("tags", []))))

    rng = random.Random(SEED)
    chosen, tags, diffs, scores = [], Counter(), Counter(), Counter()
    ids = set()

    def value(r):
        """아직 모자란 태그를 채우고, 난이도와 점수가 한쪽에 몰리지 않는 글을 먼저 고른다."""
        v = 0.0
        if "보안" in r.get("tags", []) and tags["보안"] < MIN_SEC:
            v += 5
        if "접근성" in r.get("tags", []) and tags["접근성"] < MIN_A11Y:
            v += 3
        if "접근성" in r.get("tags", []) and tags["접근성"] >= MIN_A11Y + 4:
            v -= 4
        if "보안" in r.get("tags", []) and tags["보안"] >= MIN_SEC + 4:
            v -= 4
        d = r.get("difficulty", "보통")
        v += 2 * (1 - diffs[d] / DIFF_TARGET.get(d, 35))
        if score(r) is not None:
            v -= scores[(r["type"], score(r))] / 8
        return v + rng.random() * 0.5

    def take(candidates, n):
        got = 0
        while got < n:
            left = [r for r in candidates if r["id"] not in ids]
            if not left:
                break
            r = max(left, key=value)
            chosen.append(r)
            ids.add(r["id"])
            tags.update(r.get("tags", []))
            diffs[r.get("difficulty", "보통")] += 1
            if score(r) is not None:
                scores[(r["type"], score(r))] += 1
            got += 1
        return got

    shortfall = {}
    for s in sorted(SYMPTOMS, key=lambda s: len(pool("결함", s))):  # 드문 증상부터
        got = take(pool("결함", s), PER_SYMPTOM)
        if got < PER_SYMPTOM:
            shortfall[s] = PER_SYMPTOM - got
    for t in ("판단 불가", "질문·도움", "기능 요청"):
        got = take(pool(t), TARGET[t])
        if got < TARGET[t]:
            shortfall[t] = TARGET[t] - got
    fill = 100 - len(chosen)
    if fill:  # 모자란 만큼 다른 결함으로 고르게 채운다
        while len(chosen) < 100:
            counts = Counter(r["symptom"] for r in chosen if r["type"] == "결함")
            options = [s for s in SYMPTOMS + ["판단불가"] if any(r["id"] not in ids for r in pool("결함", s))]
            if not options:
                break
            s = min(options, key=lambda s: (counts[s], s))
            take(pool("결함", s), 1)

    # 가리고 검수할 20건: 유형 비율에 맞춰 무작위
    quota = {"결함": 13, "기능 요청": 4, "질문·도움": 2, "판단 불가": 1}
    blind = []
    for t, n in quota.items():
        sub = sorted((r["id"] for r in chosen if r["type"] == t))
        blind += rng.sample(sub, min(n, len(sub)))
    while len(blind) < 20:
        blind.append(rng.choice(sorted(ids - set(blind))))
    rest = sorted(ids - set(blind))
    rng.shuffle(blind)
    rng.shuffle(rest)
    order = blind + rest

    by_id = {r["id"]: r for r in chosen}
    with open(V2 / "test_prelabels.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for i in sorted(labels):
            f.write(json.dumps(labels[i], ensure_ascii=False) + "\n")
    with open(V2 / "test_draft.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for n, i in enumerate(order, 1):
            r, c = by_id[i], cands[i]
            f.write(json.dumps({"order": n, "blind20": n <= 20, "id": i, "url": c["url"], "title": c["title"], "body": c["body"],
                                "created": c["created"], "hint": c["hint"],
                                "draft": {k: r[k] for k in ("type", "tags", "symptom", "items")}, "score": score(r),
                                "evidence": r.get("evidence", ""), "evidence_found": r["evidence_found"], "why": r.get("why", ""),
                                "unsure": r.get("unsure", []), "small_boundary": bool(r.get("small_boundary")),
                                "difficulty": r.get("difficulty", ""), "labeler": r["labeler"], "reviewed": False},
                               ensure_ascii=False) + "\n")
    print("\nselected", len(chosen), "shortfall", shortfall)
    print("type", dict(Counter(r["type"] for r in chosen)))
    print("symptom", dict(Counter(r["symptom"] for r in chosen if r["type"] == "결함")))
    print("tags", dict(tags))
    print("difficulty", dict(diffs))
    for t in ("결함", "기능 요청"):
        sub = [r for r in chosen if r["type"] == t]
        print(t, "score", dict(sorted(Counter(score(r) for r in sub).items())),
              "item met", {k: f"{sum(r['items'][k] for r in sub)}/{len(sub)}" for k in ITEMS[t]})
    print("with unsure", sum(bool(r.get("unsure")) for r in chosen), "| small boundary", sum(bool(r.get("small_boundary")) for r in chosen))
    lens = sorted(len(cands[i]["body"]) for i in ids)
    print("body chars median", lens[50], "max", lens[-1], "total", sum(lens))
    print("hint of selected", dict(Counter(cands[i]["hint"] for i in ids)))
    print("created before 2025", sum(cands[i]["created"] < "2025" for i in ids))


if __name__ == "__main__":
    main(sys.argv[1])
