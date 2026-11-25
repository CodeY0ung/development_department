"""문의 의도 분류 평가셋: Bugzilla `type`(defect / enhancement / task)을 정답으로 쓴다.

- 결함(defect): 기존 평가셋 290건에서 무작위로 N건. 개선 요청(enhancement), 작업(task): 새로 수집한 건에서 N건.
- 정답은 제보자와 트리아지 담당자가 붙인 type 값 그대로다 (라벨링을 새로 하지 않는다).
- 본문 정규화: Bugzilla 결함 입력 양식의 머리글(Steps to reproduce, Actual results, User Agent 줄 등)은 결함 건에만
  자주 나타나서, 모델이 의도가 아니라 양식 흔적으로 맞히는 것을 막기 위해 모든 건에서 같은 규칙으로 지운다.
  머리글 줄만 지우고 내용은 그대로 둔다.

출력: ablation/data_raw/bugzilla_intent.jsonl, labels_intent.jsonl
실행: python ablation/build_intent_dataset.py
"""
import json
import os
import random
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data_raw")
N_PER_CLASS = 140
SEED = 20261126
KO = {"defect": "결함", "enhancement": "개선 요청", "task": "작업"}

# 머리글만 있는 줄 (마크다운 기호·콜론 허용)
HEADERS = [
    r"steps?\s+to\s+reproduce", r"actual\s+results?", r"expected\s+results?", r"more\s+information",
    r"steps?\s+to\s+reproduce\s*\(?str\)?", r"found\s+in", r"affected\s+(versions?|platforms?)",
    r"unaffected\s+platforms?", r"tested\s+platforms?", r"preconditions?", r"expected\s+behou?r",
    r"actual\s+behou?r", r"additional\s+notes?", r"regression\s+range", r"str", r"build\s+id",
]
HEADER_LINE = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*|__)?\s*(?:%s)\s*:?\s*(?:\*\*|__)?\s*:?\s*$" % "|".join(HEADERS), re.I)
DROP_LINE = re.compile(r"^\s*(?:User Agent:|Build ID:|Created attachment \d+)", re.I)


def normalize(body):
    out = []
    for line in body.splitlines():
        if HEADER_LINE.match(line) or DROP_LINE.match(line):
            continue
        out.append(line.rstrip())
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return text


def jl(name):
    return [json.loads(l) for l in open(os.path.join(D, name), encoding="utf-8")]


def main():
    rng = random.Random(SEED)
    defects = jl("bugzilla_eval_all.jsonl")
    pool = jl("bugzilla_intent_pool.jsonl")
    by_type = {"defect": defects, "enhancement": [r for r in pool if r["type"] == "enhancement"],
               "task": [r for r in pool if r["type"] == "task"]}
    print({k: len(v) for k, v in by_type.items()})
    n = min(N_PER_CLASS, *(len(v) for v in by_type.values()))
    items, labels = [], []
    for typ in ["defect", "enhancement", "task"]:
        rows = by_type[typ][:]
        rng.shuffle(rows)
        for r in rows[:n]:
            body = normalize(r["body"])
            if len(body) < 100:
                continue
            items.append({"id": r["id"], "url": r["url"], "type": typ, "product": r.get("product"),
                          "component": r.get("component"), "op_sys": r.get("op_sys"), "platform": r.get("platform"),
                          "keywords": r.get("keywords", []), "creation_time": r.get("creation_time"),
                          "summary": r["summary"], "body": body})
    rng.shuffle(items)  # 클래스별로 몰려 있지 않게 섞는다
    # 내용과 type이 어긋나 보이는 건(검수 대상)은 맨 뒤로 보내 표시한다. 평가 선정·정확도 계산에서는 제외된다.
    sys.path.insert(0, HERE)
    from intent_suspects import SUSPECTS
    present = {r["id"] for r in items}
    missing = [b for b in SUSPECTS if b not in present]
    assert not missing, f"평가셋에 없는 의심 id: {missing}"
    items = [r for r in items if r["id"] not in SUSPECTS] + [r for r in items if r["id"] in SUSPECTS]
    for i, r in enumerate(items):
        m = {"idx": i, "id": r["id"], "unresolved": False, "cls_labels": [KO[r["type"]]], "type": r["type"],
             "quarantine": r["id"] in SUSPECTS}
        if m["quarantine"]:
            m["suspect_label"], m["suspect_confidence"], m["suspect_reason"] = SUSPECTS[r["id"]]
        labels.append(m)
    with open(os.path.join(D, "bugzilla_intent.jsonl"), "w", encoding="utf-8") as f:
        for r in items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(D, "labels_intent.jsonl"), "w", encoding="utf-8") as f:
        for m in labels:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    print(len(items), "건", Counter(m["type"] for m in labels))
    tpl = {"steps": r"steps? to reproduce", "actual": r"actual results?", "ua": r"user agent:", "attach": r"created attachment"}
    for typ in KO:
        sub = [r for r in items if r["type"] == typ]
        print(typ, {k: round(sum(bool(re.search(v, r["body"], re.I)) for r in sub) / len(sub), 2) for k, v in tpl.items()})


if __name__ == "__main__":
    sys.exit(main())
