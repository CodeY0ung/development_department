"""분류 새 시험 데이터(TEST2) 만들기. 첫 시험 데이터(TEST1), 평가셋, 알려진 이슈 DB, 의심 76건과 겹치지 않는 건만 쓴다.

- 개선 요청·작업: bugzilla_intent_pool.jsonl의 남은 건 + bugzilla_intent_pool2.jsonl(추가 수집)
- 결함: bugzilla_pool.jsonl의 남은 건
- 클래스당 최대 100건, 양식 머리글은 build_intent_dataset.normalize와 같은 규칙으로 제거. 정답은 Bugzilla type 그대로.
출력: ablation/prompt_opt/data/cls_test2.jsonl, cls_test2_labels.jsonl
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.dirname(HERE)
ROOT = os.path.dirname(AB)
sys.path.insert(0, AB)
from build_intent_dataset import normalize  # noqa: E402

D = os.path.join(AB, "data_raw")
KO = {"defect": "결함", "enhancement": "개선 요청", "task": "작업"}


def jl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")] if os.path.exists(path) else []


def main(n=100, seed=20261128):
    used = set()
    for name in ("bugzilla_intent.jsonl", "bugzilla_eval_all.jsonl", os.path.join("archive_suspects", "bugzilla_intent_with_suspects.jsonl")):
        used |= {r["id"] for r in jl(os.path.join(D, name))}
    used |= {r["id"] for r in jl(os.path.join(HERE, "data", "cls_test.jsonl"))}
    used |= {i["id"] for i in json.load(open(os.path.join(ROOT, "data", "known_issues.json"), encoding="utf-8"))["issues"]}
    cand = {"enhancement": [], "task": [], "defect": []}
    seen = set()
    for r in jl(os.path.join(D, "bugzilla_intent_pool.jsonl")) + jl(os.path.join(D, "bugzilla_intent_pool2.jsonl")):
        if r["id"] not in used and r["id"] not in seen and r["type"] in ("enhancement", "task"):
            cand[r["type"]].append(r); seen.add(r["id"])
    for r in jl(os.path.join(D, "bugzilla_pool.jsonl")):
        if r["id"] not in used and r["id"] not in seen:
            cand["defect"].append(r); seen.add(r["id"])
    print({k: len(v) for k, v in cand.items()})
    rng = random.Random(seed)
    items, labels = [], []
    for typ in ("defect", "enhancement", "task"):
        rows = cand[typ][:]
        rng.shuffle(rows)
        k = 0
        for r in rows:
            body = normalize(r["body"])
            if len(body) < 100 or len(body) > 1600:
                continue
            items.append({"id": r["id"], "type": typ, "summary": r["summary"], "body": body})
            k += 1
            if k >= n:
                break
    rng.shuffle(items)
    with open(os.path.join(HERE, "data", "cls_test2.jsonl"), "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(HERE, "data", "cls_test2_labels.jsonl"), "w", encoding="utf-8") as f:
        for i, r in enumerate(items):
            f.write(json.dumps({"idx": i, "id": r["id"], "unresolved": False, "cls_labels": [KO[r["type"]]], "type": r["type"]}, ensure_ascii=False) + "\n")
    from collections import Counter
    print(len(items), Counter(r["type"] for r in items))


if __name__ == "__main__":
    main()
