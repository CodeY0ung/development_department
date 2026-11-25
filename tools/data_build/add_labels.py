"""라벨링 결과를 vscode/data/labels_g1.jsonl에 누적한다(같은 idx는 덮어쓴다).
항목: idx, bits(env steps expected timing error asset 6자리), os, symptom, note
기준은 docs/LABELING_GUIDE.md. 정답 클래스(cls)는 골든셋의 라벨 파생 값을 그대로 쓴다.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "vscode")
OUT = os.path.join(DATA, "labels_g1.jsonl")


def add(batch):
    cur = {}
    if os.path.exists(OUT):
        cur = {json.loads(l)["idx"]: json.loads(l) for l in open(OUT, encoding="utf-8")}
    gold = {json.loads(l)["idx"]: json.loads(l) for l in open(os.path.join(DATA, "golden_g1.jsonl"), encoding="utf-8")}
    for idx, bits, os_, sym, note in batch:
        assert len(bits) == 6 and bits[5] == "0", (idx, bits)
        g = gold[idx]
        cur[idx] = {"idx": idx, "id": g["id"], "url": g["url"], "cls": g["cls"], "bits": bits, "os": os_, "symptom": sym, "note": note}
    with open(OUT, "w", encoding="utf-8") as f:
        for k in sorted(cur):
            f.write(json.dumps(cur[k], ensure_ascii=False) + "\n")
    print("누적", len(cur), "건")


if __name__ == "__main__":
    pass
