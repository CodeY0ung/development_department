"""사람 라벨과 에이전트 두 명의 라벨을 비교한다. 사용법: python compare.py"""
import collections, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
load = lambda p: {r["id"]: r for r in (json.loads(l) for l in open(p, encoding="utf-8-sig") if l.strip())}
items = [json.loads(l) for l in open(HERE / "human_items.jsonl", encoding="utf-8")]
H, A, B = load(HERE / "human_labels.jsonl"), load(HERE / "agents/agent_A.jsonl"), load(HERE / "agents/agent_B.jsonl")
sys.stdout.reconfigure(encoding="utf-8")
assert set(H) == set(A) == set(B) == {r["id"] for r in items}


def pair(x, y):
    a = [x[r["id"]]["symptom"] for r in items]
    b = [y[r["id"]]["symptom"] for r in items]
    n = len(a)
    po = sum(i == j for i, j in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / n**2
    return f"{sum(i == j for i, j in zip(a, b))}/{n} = {po:.3f}, kappa {(po - pe) / (1 - pe):.3f}"


print("A-B     ", pair(A, B))
print("사람-A  ", pair(H, A))
print("사람-B  ", pair(H, B))
groups = collections.Counter()
for n, r in enumerate(items, 1):
    h, a, b = H[r["id"]]["symptom"], A[r["id"]]["symptom"], B[r["id"]]["symptom"]
    kind = "all" if h == a == b else "human_vs_both" if a == b else "human_with_one" if h in (a, b) else "three_way"
    groups[kind] += 1
    if kind != "all":
        print(f"\n[{kind}] 문제 {n} #{r['id']} {r['title'][:110]}")
        print(f"  사람={h} A={a} B={b}")
        print(f"  A: {A[r['id']].get('why', '')} (고민: {A[r['id']].get('also_considered', '')})")
        print(f"  B: {B[r['id']].get('why', '')} (고민: {B[r['id']].get('also_considered', '')})")
print("\n", dict(groups))
print("count 사람/A/B", {k: (sum(v['symptom'] == k for v in H.values()), sum(v['symptom'] == k for v in A.values()), sum(v['symptom'] == k for v in B.values())) for k in sorted({v['symptom'] for d in (H, A, B) for v in d.values()})})
