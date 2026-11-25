"""분류 최종 시험(TEST) 데이터: 아직 어떤 평가·프롬프트에도 쓰지 않은 새 Bugzilla 건.

- 개선 요청(enhancement), 작업(task): data_raw/bugzilla_intent_pool.jsonl 중 현재 평가셋·보관된 의심 건에 없는 것
- 결함(defect): data_raw/bugzilla_pool.jsonl 중 기존 평가셋(290), 의도 평가셋, 알려진 이슈 DB, 클래스 확장 평가셋에 없는 것
- 정답은 Bugzilla type 그대로(검수하지 않음. 라벨 노이즈가 있다). 본문은 build_intent_dataset.normalize와 같은 규칙으로 정리한다.

실행: python ablation/prompt_opt/build_fresh_cls.py  → prompt_opt/data/cls_test.jsonl, cls_test_labels.jsonl
"""
import json
import os
import random
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
AB = os.path.dirname(HERE)
ROOT = os.path.dirname(AB)
sys.path.insert(0, AB)
sys.path.insert(0, ROOT)
from build_intent_dataset import normalize, KO  # noqa: E402
from intent_suspects import SUSPECTS  # noqa: E402

D = os.path.join(AB, "data_raw")
OUT = os.path.join(HERE, "data")
os.makedirs(OUT, exist_ok=True)
N = 100
SEED = 20261128


def jl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")] if os.path.exists(path) else []


def main():
    used = set(SUSPECTS)
    for name in ("bugzilla_eval_all.jsonl", "bugzilla_intent.jsonl", "bugzilla_cls_v2.jsonl",
                 os.path.join("archive_suspects", "bugzilla_intent_with_suspects.jsonl")):
        used |= {r["id"] for r in jl(os.path.join(D, name))}
    ki = os.path.join(ROOT, "data", "known_issues.json")
    if os.path.exists(ki):
        used |= {i["id"] for i in json.load(open(ki, encoding="utf-8"))["issues"]}

    pool = jl(os.path.join(D, "bugzilla_intent_pool.jsonl"))
    by_type = {"enhancement": [], "task": [], "defect": []}
    for r in pool:
        if r["id"] not in used and r["type"] in by_type:
            by_type[r["type"]].append(r)
    by_type["defect"] = [dict(r, type="defect") for r in jl(os.path.join(D, "bugzilla_pool.jsonl")) if r["id"] not in used]
    print({k: len(v) for k, v in by_type.items()}, "사용 불가 id", len(used))

    rng = random.Random(SEED)
    items, labels = [], []
    for typ in ("defect", "enhancement", "task"):
        rows = by_type[typ][:]
        rng.shuffle(rows)
        got = 0
        for r in rows:
            body = normalize(r["body"])
            if len(body) < 100:
                continue
            items.append({"id": r["id"], "url": r["url"], "type": typ, "product": r.get("product"),
                          "summary": r["summary"], "body": body})
            got += 1
            if got >= N:
                break
    rng.shuffle(items)
    for i, r in enumerate(items):
        labels.append({"idx": i, "id": r["id"], "unresolved": False, "cls_labels": [KO[r["type"]]], "type": r["type"]})
    with open(os.path.join(OUT, "cls_test.jsonl"), "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "cls_test_labels.jsonl"), "w", encoding="utf-8") as f:
        for m in labels:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    print(len(items), "건", Counter(m["type"] for m in labels))


if __name__ == "__main__":
    main()
