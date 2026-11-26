"""통합 확인 10건: 사람과 에이전트 두 명을 과제별로 비교한다. 점수는 점수 지침의 규칙으로 코드가 계산한다."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PERF = ("비정상종료", "멈춤", "성능저하")


def load(path):
    return {r["id"]: r for r in (json.loads(line) for line in open(path, encoding="utf-8-sig") if line.strip())}


def score(row):
    """결함: 2 = 재현 있고 3개 이상, 1 = 2개 이상, 0 = 그 외. 기능 요청(임시): 3개 2점, 2개 1점. 다른 유형: None."""
    items = row.get("items") or {}
    n = sum(bool(v) for v in items.values())
    if row["type"] == "결함":
        return 2 if items.get("재현 절차") and n >= 3 else 1 if n >= 2 else 0
    if row["type"] == "기능 요청":
        return 2 if n == 3 else 1 if n == 2 else 0
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    items = [json.loads(line) for line in open(HERE / "human_items.jsonl", encoding="utf-8")]
    who = {"사람": load(HERE / "human_labels.jsonl"), "A": load(HERE / "agents/agent_A.jsonl"), "B": load(HERE / "agents/agent_B.jsonl")}
    assert all(set(v) == {r["id"] for r in items} for v in who.values())
    fields = {"유형": lambda r: r["type"], "태그": lambda r: tuple(sorted(r.get("tags") or [])),
              "증상": lambda r: r["symptom"], "점수": score}
    for x, y in (("A", "B"), ("사람", "A"), ("사람", "B")):
        parts = [f"{k} {sum(f(who[x][r['id']]) == f(who[y][r['id']]) for r in items)}/10" for k, f in fields.items()]
        same = total = 0  # 유형이 같은 글에서의 항목별 일치
        for r in items:
            a, b = who[x][r["id"]], who[y][r["id"]]
            if a["type"] == b["type"]:
                for key, val in (a.get("items") or {}).items():
                    total += 1
                    same += bool(val) == bool((b.get("items") or {}).get(key))
        print(f"{x}-{y}: " + ", ".join(parts) + f", 항목(유형이 같은 글) {same}/{total}")
    for n, r in enumerate(items, 1):
        rows = {k: v[r["id"]] for k, v in who.items()}
        diffs = []
        for name, f in fields.items():
            vals = {k: f(v) for k, v in rows.items()}
            if len(set(vals.values())) > 1:
                diffs.append(f"  {name}: " + "  ".join(f"{k}={v}" for k, v in vals.items()))
        keys = sorted({key for v in rows.values() for key in (v.get("items") or {})})
        for key in keys:
            vals = {k: (v.get("items") or {}).get(key) for k, v in rows.items()}
            if len({x for x in vals.values() if x is not None}) > 1:
                diffs.append(f"    항목 {key}: " + "  ".join(f"{k}={'-' if v is None else 'O' if v else 'X'}" for k, v in vals.items()))
        print(f"\n[{n}] #{r['id']} ({r.get('bucket')}; GitHub: {','.join(r.get('labels', []))}) {r['title'][:90]}")
        print("\n".join(diffs) if diffs else "  셋이 모두 같음")
        for k in ("A", "B"):
            if diffs and rows[k].get("why"):
                print(f"    {k} 이유: {rows[k]['why']}")


if __name__ == "__main__":
    main()
