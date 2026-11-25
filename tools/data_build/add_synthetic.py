"""합성 보안 문항(synthetic_security.py)을 골든셋에 덧붙이고 라벨링 대상을 전체로 넓힌다. 여러 번 실행해도 같은 결과(멱등)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "vscode")
sys.path.insert(0, HERE)
from synthetic_security import ITEMS  # noqa: E402

G = os.path.join(DATA, "golden_g1.jsonl")
rows = [json.loads(l) for l in open(G, encoding="utf-8")]
real = [r for r in rows if not r.get("synthetic")]
out = list(real)
for k, (title, body) in enumerate(ITEMS):
    idx = len(real) + k
    out.append({"id": 9000001 + k, "url": "", "cls": "보안", "labels": ["security"], "summary": title, "body": body.strip(),
                "state": "synthetic", "created": "2026-11-25", "body_raw": body.strip(), "idx": idx, "synthetic": True})
with open(G, "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
json.dump([r["idx"] for r in out], open(os.path.join(DATA, "label_targets.json"), "w"))
from collections import Counter
print(len(out), dict(Counter(r["cls"] for r in out)), "합성", sum(1 for r in out if r.get("synthetic")))
