"""점수 지침 v5에 따른 기능 요청 정답 재판정. 모델 호출 없음.

실행: python tools/data_build/v2/relabel_feature_v5.py check    (일치 현황만, 파일을 만들지 않는다)
      python tools/data_build/v2/relabel_feature_v5.py apply    (새 정답 파일을 만든다)
읽는 것: results/vscode/design/score_v5_relabel/ 의 mapping.json, rater_a.jsonl, rater_b.jsonl
판정자는 Claude Sonnet 두 명이고 지침 v5만 보았다(기존 정답, 출처, 모델 답 없음).
규칙: 두 판정자가 같은 새 값을 낸 항목만 바꾼다. 갈린 항목은 기존 정답을 둔다.
소유자 판정 12건은 보정 확인용이다. 소유자 정답은 판정자의 값으로 바꾸지 않고,
소유자가 고른 A안에 따라 F026의 예시·방식만 있음 -> 없음으로 바꾼다.
원본 파일은 고치지 않는다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from service import triage_rules as T  # noqa: E402

DATA = ROOT / "data" / "vscode" / "v2"
DIR = ROOT / "results" / "vscode" / "design" / "score_v5_relabel"
NAMES = list(T.ITEM_NAMES["score_feature"].values())
OWNER = "boundary_feature_owner_v1"
OWNER_DECISION = {"F026": {"예시·방식": False}}  # A안을 고른 결과 (owner, 2026-11-27)
TARGETS = {"validation_v5": "validation_v6", "boundary_v2": "boundary_v3", "boundary_feature_v1": "boundary_feature_v2",
           OWNER: "boundary_feature_owner_v2"}


def rows_of(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def load():
    mapping = {k: tuple(v) for k, v in json.loads((DIR / "mapping.json").read_text(encoding="utf-8")).items()}
    ratings = {}
    for name in ("a", "b"):
        r = {x["id"]: x["items"] for x in rows_of(DIR / f"rater_{name}.jsonl")}
        assert set(r) == set(mapping) and all(set(v) == set(NAMES) for v in r.values()), name
        ratings[name] = {mapping[k]: v for k, v in r.items()}
    gold = {(src, r["id"]): r for src in TARGETS for r in rows_of(DATA / f"{src}.jsonl")}
    assert set(mapping.values()) == {k for k, r in gold.items() if r["labels"]["type"] == "기능 요청"}
    return mapping, ratings, gold


def new_items(key, gold, a, b):
    """이 글의 새 정답. 소유자 글은 소유자 판정(A안 반영), 나머지는 두 판정자가 일치한 값."""
    old = gold[key]["labels"]["items"]
    if key[0] == OWNER:
        return {**old, **OWNER_DECISION.get(key[1], {})}
    return {n: a[key][n] if a[key][n] == b[key][n] else old[n] for n in NAMES}


def check(mapping, ratings, gold):
    a, b = ratings["a"], ratings["b"]
    keys = list(mapping.values())
    owner = [k for k in keys if k[0] == OWNER]
    truth = {k: new_items(k, gold, a, b) for k in owner}
    out = {"raters_agree": {n: sum(a[k][n] == b[k][n] for k in keys) for n in NAMES}, "posts": len(keys), "owner_posts": len(owner),
           "calibration": {}}
    for label, r in (("a", a), ("b", b)):
        out["calibration"][label] = {n: sum(r[k][n] == truth[k][n] for k in owner) for n in NAMES}
        out["calibration"][label]["글 전체"] = sum(r[k] == truth[k] for k in owner)
    out["calibration"]["둘이 일치한 항목 중 소유자와 같은 것"] = {
        n: f"{sum(a[k][n] == b[k][n] == truth[k][n] for k in owner)}/{sum(a[k][n] == b[k][n] for k in owner)}" for n in NAMES}
    out["owner_mismatch"] = [{"id": k[1], "item": n, "owner": truth[k][n], "a": a[k][n], "b": b[k][n]}
                             for k in owner for n in NAMES if a[k][n] != truth[k][n] or b[k][n] != truth[k][n]]
    changes, split = [], []
    for k in keys:
        if k[0] == OWNER:
            continue
        old = gold[k]["labels"]["items"]
        for n in NAMES:
            if a[k][n] == b[k][n] != old[n]:
                changes.append({"set": k[0], "id": k[1], "item": n, "old": old[n], "new": a[k][n]})
            elif a[k][n] != b[k][n]:
                split.append({"set": k[0], "id": k[1], "item": n, "kept": old[n]})
    out["changes"], out["split_kept_old"] = changes, split
    return out


def apply(mapping, ratings, gold):
    for source, target in TARGETS.items():
        rows = rows_of(DATA / f"{source}.jsonl")
        for r in rows:
            r["guides"] = "classification_v5, symptom_v5, score_v5"
            if r["labels"]["type"] == "기능 요청":
                items = new_items((source, r["id"]), gold, ratings["a"], ratings["b"])
                r["labels"] = {**r["labels"], "items": items}
                r["score"] = T.compute_score("기능 요청", items)
        path = DATA / f"{target}.jsonl"
        assert not path.exists(), f"{path}가 이미 있다"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print("wrote", path.name, len(rows))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("check", "apply"):
        sys.exit("사용법: relabel_feature_v5.py check | apply")
    data = load()
    summary = check(*data)
    (DIR / "check.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    if mode == "check":
        print("판정자끼리 일치 (글 %d):" % summary["posts"], summary["raters_agree"])
        print("보정(소유자 12건):", json.dumps(summary["calibration"], ensure_ascii=False))
        for m in summary["owner_mismatch"]:
            print("  어긋남", m["id"], m["item"], "소유자", int(m["owner"]), "A", int(m["a"]), "B", int(m["b"]))
        from collections import Counter
        print("바뀌는 항목:", len(summary["changes"]), dict(Counter((c["set"], c["item"], c["old"], c["new"]) for c in summary["changes"])))
        print("갈려서 기존 유지:", len(summary["split_kept_old"]))
    else:
        apply(*data)
